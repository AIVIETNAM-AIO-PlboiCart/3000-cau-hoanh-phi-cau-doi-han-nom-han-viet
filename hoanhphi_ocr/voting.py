"""Lọc phiếu từng model, voting medoid theo crop, gom theo item (một item có thể nối trang)."""
from __future__ import annotations

import re

from rapidfuzz.distance import Levenshtein

from .layout import resolve_styles
from .pipeline import ALL_MODELS
from .storage import read_json, write_json, write_jsonl
from .text import CJK, clean_lines, fold, norm

AGREEMENT_FLAG = 0.90
KIND = {"han": "han", "nom": "han", "phien_am": "viet", "viet": "viet", "quoc_ngu_pending": "viet", "unknown": "viet"}
MODELS = {"han": ["paddle_han", "senocr_zh", "qwen"], "viet": ["qwen", "senocr_vi", "vietocr"]}
HEAVY = {"foreign_script", "hallucination", "empty"}
RE_CODE = re.compile(r"\b[a-z]+[A-Z]\w+|[_{}<>\\]|\(\)|```")
BOILER = ["自动生成", "生成", "here is", "sure", "the text", "图片", "image"]
HAN_REGIONS = ("han", "nom")


def models_for(region):
    if region == "unknown":
        return list(dict.fromkeys(MODELS["han"] + MODELS["viet"]))
    return MODELS[KIND[region]]


def crop_no(crop):
    m = re.search(r"_r(\d+)_", crop["crop_id"])
    return int(m.group(1)) if m else 0


def _check_output(text, kind):
    if not text.strip():
        return ["empty"]
    flags = []
    if kind == "viet" and re.search(CJK, text):
        flags.append("foreign_script")
    if kind == "han" and re.search(r"[A-Za-zÀ-ỹ]{3,}", text):
        flags.append("foreign_script")
    f = fold(text)
    if RE_CODE.search(text) or any(b in f for b in BOILER):
        flags.append("hallucination")
    return flags


def _content_kind(lines):
    """Unknown: CJK chiếm đa số trong các chữ cái -> han, ngược lại viet."""
    text = "".join(lines)
    cjk = len(re.findall(CJK, text))
    letters = len(re.findall(r"[^\W\d_]", text)) - cjk
    return "han" if cjk > letters else "viet"


def vote_crop(project, crop) -> dict:
    region = crop["region"]
    kind = KIND[region]
    models = models_for(region)
    hyps, info, kinds = {}, {}, {}
    for m in models:
        p = project.raw_path(m, crop["crop_id"])
        if not p.exists():
            info[m] = {"text": "", "flags": ["missing"]}
            continue
        o = read_json(p, {}) or {}
        if o.get("status") == "failed":
            info[m] = {"text": "", "flags": ["failed"]}
            continue
        lines = clean_lines(o.get("text", ""))
        k = _content_kind(lines) if region == "unknown" else kind
        joiner = "" if k == "han" else ("\n" if region == "quoc_ngu_pending" else " ")
        raw = joiner.join(lines)
        fl = _check_output(raw, None if region == "unknown" else kind)
        if kind == "han" and region != "unknown" and re.search(r"[0-9０-９]", raw):
            fl.append("digit_in_han")
        if o.get("finish_reason") == "length":
            fl.append("truncated_by_max_tokens")
        if o.get("status", "done") != "done":
            fl.append("needs_review_raw")
        info[m] = {"text": raw, "flags": fl}
        if not HEAVY & set(fl):
            kinds[m] = k
            if region == "quoc_ngu_pending":
                hyps[m] = "\n".join(norm(l, kind) for l in raw.split("\n"))
            else:
                hyps[m] = norm(raw, k)
    out = {"crop_id": crop["crop_id"], "region": region, "voted": "", "agreement": None,
           "source": None, "runner_up": None, "flags": [], "hyps": info}
    if not hyps:
        out["flags"] = ["no_valid_vote"]
    else:
        names = list(hyps)
        flags = out["flags"]
        if len(names) == 1:
            best = names[0]
            flags.append("single_vote")
        else:
            dist = {a: sum(Levenshtein.normalized_distance(hyps[a], hyps[b]) for b in names if b != a) for a in names}
            order = sorted(names, key=lambda m: (round(dist[m], 6), models.index(m)))
            best = order[0]
            out["runner_up"] = hyps[order[1]]
            pair = [Levenshtein.normalized_distance(hyps[a], hyps[b])
                    for i, a in enumerate(names) for b in names[i + 1:]]
            out["agreement"] = round(1 - sum(pair) / len(pair), 3)
            if out["agreement"] < AGREEMENT_FLAG:
                flags.append("low_agreement")
            L = max(len(hyps[best]), 1)
            for m in names:
                r = len(hyps[m]) / L
                if r < 0.6:
                    info[m]["flags"].append("truncated")
                if r > 1.4:
                    info[m]["flags"].append("too_long")
            if all(kinds[m] == "viet" for m in names):
                nums = {m: sorted(re.findall(r"\d+", hyps[m])) for m in names}
                if len({tuple(v) for v in nums.values()}) > 1:
                    flags.append("number_mismatch")
        out["voted"], out["source"] = hyps[best], best
        flags += [f for f in ("truncated_by_max_tokens", "needs_review_raw", "digit_in_han")
                  if f in info[best]["flags"]]
    for m, i in info.items():
        if HEAVY & set(i["flags"]):
            out["flags"].append(f"{m}_rejected")
    return out


def _slot(region, profile):
    if region in HAN_REGIONS:
        return "han"
    if region == "phien_am" or (region == "viet" and profile == "nom"):
        return "phien_am"
    return "viet" if region == "viet" else "pending"


def _unknown_targets(crops, profile, votes):
    """Quyết định từng crop unknown điền vào vùng nào (theo thứ tự y), hoặc None nếu là vùng thừa."""
    key = lambda c: (c["page"], c["box"][1])
    known = sorted((c for c in crops if c["region"] != "unknown"), key=key)
    have = {_slot(c["region"], profile) for c in known}
    if "pending" in have:
        have |= {"phien_am", "viet"}
    out = {}
    for u in sorted((c for c in crops if c["region"] == "unknown"), key=key):
        before = [c for c in known if key(c) < key(u)]
        after = [c for c in known if key(c) > key(u)]
        prev = _slot(before[-1]["region"], profile) if before else None
        nxt = _slot(after[0]["region"], profile) if after else None
        target = None
        if not votes[u["crop_id"]]["voted"]:
            out[u["crop_id"]] = None
            continue
        if prev == "han" and nxt == "viet" and "phien_am" not in have and profile != "nom":
            target = "phien_am"
        elif not before and "han" not in have:
            target = "han"
        if target:
            have.add(target)
        out[u["crop_id"]] = target
    return out


def _vote_item(project, item_id, crops):
    crops = sorted(crops, key=lambda c: (c["page"], crop_no(c)))
    profile = crops[0].get("profile") or project.section["profile"]
    votes = {c["crop_id"]: vote_crop(project, c) for c in crops}
    targets = _unknown_targets(crops, profile, votes)
    pieces = {"han": [], "phien_am": [], "viet": []}
    names = {"han": "HÁN", "phien_am": "PHIÊN ÂM"}
    can_xem, flags, by_region, slot_of = [], [], {}, {}
    for c in crops:
        v = votes[c["crop_id"]]
        by_region.setdefault(c["region"], []).append(c["crop_id"])
        for f in v["flags"]:
            if f not in flags:
                flags.append(f)
        text, region = v["voted"], c["region"]
        slot_of[c["crop_id"]] = (targets[c["crop_id"]] if region == "unknown"
                                 else "pending" if region == "quoc_ngu_pending" else _slot(region, profile))
        if region == "unknown":
            t = targets[c["crop_id"]]
            if t:
                pieces[t].append(text)
                can_xem.append(f"Vùng chưa rõ loại đã được đoán là {names[t]} → kiểm tra lại ảnh")
            elif text:
                can_xem.append(f'Có vùng thừa "{text[:20]}" (có thể là số trang/rác) → không cần làm gì nếu là rác')
        elif region == "quoc_ngu_pending":
            lines = text.split("\n") if text else []
            styles = [t.get("style", "uncertain") for t in c.get("typography") or []]
            resolved = resolve_styles(styles) if len(styles) == c.get("n_lines") else None
            if resolved and len(lines) == len(resolved):
                pieces["phien_am"].append(" ".join(l for l, s in zip(lines, resolved) if s == "italic"))
                pieces["viet"].append(" ".join(l for l, s in zip(lines, resolved) if s != "italic"))
                can_xem.append("Phiên âm và dịch bị gộp, đã tách theo dòng → kiểm tra chỗ tách")
            else:
                pieces["viet"].append(text)
                can_xem.append("Phiên âm và dịch bị gộp, chưa tách được → tách tay")
        else:
            pieces[_slot(region, profile)].append(text)
    join = lambda k: "\n".join(t for t in pieces[k] if t)
    han_crops = [c for c in crops if c["region"] in HAN_REGIONS]
    ru = [votes[c["crop_id"]]["runner_up"] for c in han_crops]
    return {"item_id": item_id, "section_id": project.section_id, "profile": profile,
            "pages": sorted({c["page"] for c in crops}),
            "crops": by_region,
            "han_voted": join("han"), "phien_am_voted": join("phien_am"), "viet_voted": join("viet"),
            "han_fallback": "\n".join(ru) if han_crops and all(ru) else "",
            "slot_of": slot_of, "flags": flags, "can_xem": can_xem, "votes": votes}


def vote_section(project) -> list[dict]:
    items = {}
    for c in project.crops():
        items.setdefault(c["item_id"], []).append(c)
    first = lambda cs: min((c["page"], crop_no(c)) for c in cs)
    rows = [_vote_item(project, i, cs) for i, cs in sorted(items.items(), key=lambda kv: first(kv[1]))]
    write_jsonl(project.out / "05_voted/voted.jsonl", rows)
    return rows


def _ranges(nums):
    out = []
    for n in sorted(nums):
        if out and n == out[-1][1] + 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return ",".join(str(a) if a == b else f"{a}-{b}" for a, b in out)


def coverage(project) -> dict:
    crops = project.crops()
    a, b = project.section["pages"]
    excluded = {int(k) for k in project.config.get("excluded_pages", {})}
    want = [p for p in range(a, b + 1) if p not in excluded]
    done = [p for p in want if project.layout_path(p).exists()]
    missing_pages = [p for p in want if p not in set(done)]
    missing_votes = {}
    for m, regions in ALL_MODELS.items():
        miss = []
        for c in crops:
            if c["region"] in regions:
                o = read_json(project.raw_path(m, c["crop_id"]), None)
                if not (isinstance(o, dict) and o.get("status") in ("done", "needs_review")):
                    miss.append(c["crop_id"])
        if miss:
            missing_votes[m] = miss
    known = {c["crop_id"] for c in crops}
    orphans = []
    raw = project.out / "04_ocr_raw"
    for d in sorted(raw.iterdir()) if raw.exists() else []:
        if d.is_dir() and not d.name.startswith("_"):
            orphans += [f"{d.name}/{f.name}" for f in sorted(d.glob("*.json")) if f.stem not in known]
    cov = {"section_id": project.section_id, "pages_total": len(want), "pages_done": len(done),
           "missing_pages": _ranges(missing_pages), "complete_layout": not missing_pages,
           "n_crops": len(crops), "missing_votes": missing_votes, "orphan_files": orphans}
    write_json(project.out / "05_voted/coverage_report.json", cov)
    return cov


def print_coverage(cov: dict) -> None:
    print(f"{cov['section_id']}: đã layout {cov['pages_done']}/{cov['pages_total']} trang, {cov['n_crops']} crop")
    if cov["missing_pages"]:
        print(f"  trang chưa chạy NB1: {cov['missing_pages']}")
    if cov["missing_votes"]:
        for m, items in cov["missing_votes"].items():
            print(f"  thiếu phiếu {m:10}: {len(items)} crop, ví dụ {items[:3]}")
    else:
        print("  đủ phiếu của cả 5 model")
    if cov["orphan_files"]:
        print(f"  CẢNH BÁO: {len(cov['orphan_files'])} file OCR không khớp crop nào, "
              f"không dùng cho voting. Ví dụ: {cov['orphan_files'][:3]}")
