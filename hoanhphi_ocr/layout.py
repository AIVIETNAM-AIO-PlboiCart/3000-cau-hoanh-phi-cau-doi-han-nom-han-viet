from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher
import numpy as np
from .engines import merge_rows

LAYOUT_VERSION = "interleaved-raw-v1.6-annotation-candidates"
REGIONS = {"han", "nom", "phien_am", "viet", "quoc_ngu_pending", "unknown"}
ANNOTATION_FLAGS = {"footnote_candidate", "annotation_candidate"}
TITLES = {"PHẦN I", "PHẦN II", "PHẦN III", "HOÀNH PHI", "CÂU ĐỐI NÔM", "CÂU ĐỐI CHỮ HÁN",
          "CÂU ĐỐI TẾT", "PHONG CẢNH", "HỌC TẬP TU DƯỠNG", "CHÚC MỪNG VIẾNG THĂM"}


def validate_item_id(item_id):
    if not isinstance(item_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", item_id):
        raise ValueError(f"item_id chỉ được chứa chữ ASCII, số, dấu _ và -: {item_id!r}")
    return item_id


def crop_id_for(item_id, page, number, region):
    return f"{validate_item_id(item_id)}__p{page:04d}_r{number:03d}_{region}"


def _open_state(item_id=None, stage=None):
    return {"open_item_id": item_id, "stage": stage}


def union_box(lines):
    return [min(x["box"][0] for x in lines), min(x["box"][1] for x in lines),
            max(x["box"][2] for x in lines), max(x["box"][3] for x in lines)]


def row_lines(raw):
    lines=[]
    for i,parts in enumerate(merge_rows(raw),1):
        scripts={p.get("script","unknown") for p in parts}
        script=next(iter(scripts)) if len(scripts)==1 else "unknown"
        styles={p.get("typography",{}).get("style","uncertain") for p in parts}
        typography={"style":next(iter(styles)) if len(styles)==1 else "uncertain",
                    "parts":[p["typography"] for p in parts if "typography" in p]}
        lines.append({"line_id":f"l{i:03d}","box":union_box(parts),"script":script,
                      "text":" ".join(p.get("text","") for p in parts),"parts":parts,
                      "typography":typography,
                      "flags":sorted({flag for p in parts for flag in p.get("flags",[])})})
    return lines


def _annotation_marker(text):
    """Return whether text has a conservative annotation/footnote marker."""
    return bool(re.search(r"[:：]|(?:^|\s)\d+[.)、:：]", str(text or "")))


def _mark_annotation_candidates(lines, size):
    """Mark lower-page prose that follows a verse block as auxiliary text.

    Some source pages have no horizontal rule before their explanatory notes.
    The old layout pass therefore kept those lines in the main item.  This
    heuristic deliberately only marks a line after CJK plus Latin content has
    already appeared, and requires either an annotation marker or a wide line
    after a substantial vertical gap.  Once opened, the contiguous lower text
    is kept together as one auxiliary block until the next CJK line.
    """
    if not lines:
        return lines
    _, height = size
    heights = [max(1, l["box"][3] - l["box"][1]) for l in lines]
    median_h = max(1.0, float(np.median(heights)))
    latin_widths = [
        max(1, l["box"][2] - l["box"][0])
        for l in lines
        if l.get("script") in {"latin", "unknown"}
    ]
    median_w = max(1.0, float(np.median(latin_widths or [1])))

    since_cjk = False
    latin_after_cjk = False
    annotation_open = False
    previous = None
    for line in lines:
        flags = line.setdefault("flags", [])
        script = line.get("script", "unknown")
        if script == "cjk":
            since_cjk = True
            latin_after_cjk = False
            annotation_open = False
            previous = line
            continue

        if "footnote_candidate" in flags or "annotation_candidate" in flags:
            annotation_open = True
            previous = line
            continue

        if annotation_open:
            flags.append("annotation_candidate")
            previous = line
            continue

        if script == "latin" and since_cjk:
            latin_after_cjk = True
        if not (since_cjk and latin_after_cjk and previous):
            previous = line
            continue

        box = line["box"]
        lower_page = box[1] >= 0.68 * height
        gap = max(0, box[1] - previous["box"][3])
        large_gap = gap >= 1.35 * median_h
        moderate_gap = gap >= 0.75 * median_h
        wide_line = (box[2] - box[0]) >= 1.45 * median_w
        marked = _annotation_marker(line.get("text", ""))
        if lower_page and ((marked and moderate_gap) or (wide_line and large_gap)):
            flags.append("annotation_candidate")
            annotation_open = True
        previous = line
    return lines


def make_regions(raw, size, profile, page, previous=None, overrides=None, role_policy="conservative"):
    """Gom theo chu kỳ cjk -> latin; nhãn P/V chỉ là dự kiến nếu bật heuristic.

    Overrides có thể thay toàn bộ regions hoặc sửa script/ignore từng line_id.
    Phần nối trang kế thừa item_id; vẫn OCR từng crop, không ghép text raw.
    overrides.continuation: False để mở mục mới, hoặc item_id để nối thủ công.
    """
    overrides=overrides or {}
    if role_policy not in {"conservative","heuristic","typography"}:
        raise ValueError("latin_role_policy phải là typography, conservative hoặc heuristic")
    lines=row_lines(raw)
    width,height=size
    ignored=set(overrides.get("ignore_lines",[]))
    edits=overrides.get("line_scripts",{})
    dropped=[]; kept=[]
    median_h=float(np.median([l['box'][3]-l['box'][1] for l in lines])) if lines else 1
    def title_key(s):
        s=unicodedata.normalize("NFD",s.lower().replace("đ","d").replace("Đ","d"))
        return "".join(c for c in s if c.isascii() and c.isalpha())
    for l in lines:
        if l["line_id"] in edits:
            if edits[l["line_id"]] not in {"cjk","latin","unknown"}: raise ValueError("line_scripts: nhãn không hợp lệ")
            l["script"]=edits[l["line_id"]]; l["flags"].append("manual_script")
        text=l["text"].strip().rstrip(".．")
        b=l["box"]
        fuzzy_title=(b[1]<.25*height and b[3]-b[1]>1.3*median_h and text.isupper()
                     and max((SequenceMatcher(None,title_key(text),title_key(t)).ratio() for t in TITLES),default=0)>.72)
        reason = ("manual_ignore" if l["line_id"] in ignored else
                  "page_number" if b[1] > .88*height and re.fullmatch(r"\d{1,4}",text) else
                  "section_title" if text.upper() in TITLES or fuzzy_title else None)
        if reason:
            dropped.append({**l,"reason":reason})
        else: kept.append(l)
    if overrides.get("skip"):
        return kept,[],dropped,{"open_item_id":None,"stage":None},["manual_page_skip"]

    manual=overrides.get("regions")
    if manual is not None:
        regions=[]
        for i,r in enumerate(manual,1):
            if r.get("region") not in REGIONS: raise ValueError(f"Region không hợp lệ: {r}")
            b=list(map(int,r["box"]))
            if not (0<=b[0]<b[2]<=width and 0<=b[1]<b[3]<=height): raise ValueError(f"Box vượt ảnh: {b}")
            item_id=validate_item_id(r.get("item_id",f"p{page:04d}_i{i:03d}"))
            regions.append({**r,"box":b,"item_id":item_id,
                            "line_ids":r.get("line_ids",[]),"flags":["manual_region"],
                            "role_status":"manual","n_lines":r.get("n_lines",sum(b[1]<=(l['box'][1]+l['box'][3])/2<=b[3] for l in kept))})
        # Các dòng chưa được phủ vẫn được giữ thành crop unknown.
        uncovered=[l for l in kept if not any(_covered(l["box"],r["box"]) for r in regions)]
        for i,l in enumerate(uncovered,1):
            regions.append(_region([l],"unknown",f"p{page:04d}_uncovered{i:03d}",["manual_uncovered_line"]))
        # Khung thủ công vẫn truyền mã mục cuối cho trang kế tiếp.
        main=[r for r in regions if "manual_uncovered_line" not in r["flags"]
              and r.get("scope")!="auxiliary_candidate"]
        last=max(main,key=lambda r:(r["box"][3],r["box"][1])) if main else None
        stage=("cjk" if last["region"] in {"han","nom"} else
               "unknown" if last["region"]=="unknown" else "latin") if last else None
        state=_open_state(last["item_id"] if last else None,stage)
        return kept,regions,dropped,state,["manual_regions"]

    items=[]; current=[]; seen_latin=False
    hmedian=float(np.median([l["box"][3]-l["box"][1] for l in kept])) if kept else 1
    _mark_annotation_candidates(kept, size)
    auxiliary=[l for l in kept if ANNOTATION_FLAGS.intersection(l["flags"])]
    main=[l for l in kept if not ANNOTATION_FLAGS.intersection(l["flags"])]
    for line in main:
        # Sau vùng Quốc ngữ, một khối Hán mới mở mục mới.
        new_cjk = line["script"]=="cjk" and seen_latin
        # Unknown không bị đoán thành phiên âm; gom bằng khoảng cách chỉ để crop vừa phải.
        unknown_gap=(current and line["script"]=="unknown" and current[-1]["script"]=="unknown"
                     and line["box"][1]-current[-1]["box"][3] > 1.5*hmedian)
        if current and (new_cjk or unknown_gap):
            items.append(current); current=[]; seen_latin=False
        current.append(line)
        if line["script"]=="latin": seen_latin=True
    if current: items.append(current)

    regions=[]; flags=[]; last_id=None; last_stage=None
    continuation=overrides.get("continuation")
    if continuation is not None and continuation is not False:
        validate_item_id(continuation)
    for number,item in enumerate(items,1):
        page_item_id=f"p{page:04d}_i{number:03d}"
        item_id=page_item_id
        item_flags=[]
        starts_latin=item[0]["script"]=="latin"
        continuation_of=None; continuation_status=None
        if number==1:
            if isinstance(continuation,str):
                continuation_of=continuation; continuation_status="manual"
                item_flags.append("continuation_manual")
            elif continuation is not False and previous and previous.get("open_item_id") and (
                    starts_latin or (previous.get("stage")=="cjk" and item[0]["script"]=="cjk")):
                continuation_of=validate_item_id(previous["open_item_id"])
                continuation_status="inferred"
                item_flags.extend(["continuation_inferred","continuation_needs_review"])
            if continuation_of:
                item_id=continuation_of
        if number==1 and starts_latin and continuation_of is None:
            item_flags.append("leading_latin_without_context")
        if number==len(items): item_flags.append("page_boundary_review")
        chunks=[]
        for l in item:
            if chunks and chunks[-1][0]==l["script"]: chunks[-1][1].append(l)
            else: chunks.append((l["script"],[l]))
        for script,chunk in chunks:
            if script=="cjk":
                regions.append(_region(chunk,"nom" if profile=="nom" else "han",item_id,item_flags))
            elif script=="unknown":
                regions.append(_region(chunk,"unknown",item_id,item_flags+["script_uncertain"]))
            elif profile=="nom":
                r=_region(chunk,"viet",item_id,item_flags+["nom_reading_quoc_ngu"])
                r["role_status"]="nom_reading"; regions.append(r)
            else:
                parts=_split_latin(chunk,profile,role_policy)
                for label,group,why in parts:
                    regions.append(_region(group,label,item_id,item_flags+why))
        for r in regions:
            if r["item_id"]==item_id:
                r["page_item_id"]=page_item_id
                if continuation_of:
                    r["continuation_of"]=continuation_of
                    r["continuation_status"]=continuation_status
        last_id=item_id; last_stage=item[-1]["script"]
    if auxiliary:
        # Giữ raw riêng, không cho chú thích làm đổi trạng thái mục chính nối trang.
        label="quoc_ngu_pending" if any(l["script"]=="latin" for l in auxiliary) else "unknown"
        r=_region(auxiliary,label,f"p{page:04d}_auxiliary",
                  ["footnote_candidate","annotation_candidate","non_main_needs_review"])
        r["scope"]="auxiliary_candidate"; regions.append(r)
    return kept,regions,dropped,_open_state(last_id,last_stage),flags


def _covered(line,box):
    a,b,c,d=line; x,y,z,t=box
    return max(0,min(c,z)-max(a,x))*max(0,min(d,t)-max(b,y))/max(1,(c-a)*(d-b)) >= .8


def _region(lines,label,item_id,flags):
    return {"box":union_box(lines),"region":label,"item_id":item_id,
            "line_ids":[l["line_id"] for l in lines],"n_lines":len(lines),
            "flags":sorted(set(flags)),
            "typography":[{"line_id":l["line_id"],**l.get("typography",{})} for l in lines],
            "role_status":"unresolved" if label in {"unknown","quoc_ngu_pending"} else
                          "typography_candidate" if "role_from_typography" in flags else "heuristic"}


def resolve_styles(styles):
    """Suy dòng uncertain từ dòng kề (phiên âm nghiêng trước, dịch đứng sau); không suy được -> None."""
    out=list(styles)
    for i,s in enumerate(styles):
        if s!="uncertain": continue
        before=[x for x in out[:i] if x!="uncertain"]
        if before and before[-1]=="upright": out[i]="upright"
        elif not before and "italic" in styles[i:]: out[i]="italic"
        else: return None
    if "upright" in out and "italic" in out[out.index("upright"):]: return None
    return out


def _split_latin(lines,profile,policy):
    if policy=="typography":
        styles=[l.get("typography",{}).get("style","uncertain") for l in lines]
        # Cần thứ tự hợp lệ: nghiêng -> đứng; không dùng số dòng cố định.
        if "uncertain" in styles:
            resolved=resolve_styles(styles)
            if resolved is None:
                return [("quoc_ngu_pending",lines,["typography_uncertain"])]
            styles=resolved
        elif "upright" in styles and "italic" in styles[styles.index("upright"):]:
            return [("quoc_ngu_pending",lines,["typography_order_conflict"])]
        chunks=[]
        for line,style in zip(lines,styles):
            label="phien_am" if style=="italic" else "viet"
            if chunks and chunks[-1][0]==label: chunks[-1][1].append(line)
            else: chunks.append((label,[line],["role_from_typography","role_needs_review"]))
        return chunks
    # Khoảng trắng chỉ gợi ý ranh giới, không chứng minh P/V; mặc định không ép tách.
    expected=1 if profile=="hoanh_phi" else 2
    gaps=[max(0,b["box"][1]-a["box"][3]) for a,b in zip(lines,lines[1:])]
    if len(lines) < 2 or len(lines) < 2*expected:
        return [("quoc_ngu_pending",lines,["latin_role_uncertain"])]
    split=int(np.argmax(gaps))+1 if gaps else expected
    if len(lines)==2*expected: split=expected
    if policy=="heuristic":
        return [("phien_am",lines[:split],["role_needs_review"]),
                ("viet",lines[split:],["role_needs_review"])]
    return [("quoc_ngu_pending",lines,["latin_role_uncertain",f"suggested_latin_split_after:{split}"])]
