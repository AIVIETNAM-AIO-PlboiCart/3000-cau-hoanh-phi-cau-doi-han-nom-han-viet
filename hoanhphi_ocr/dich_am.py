"""Chạy tool dóng hàng của thầy như bước KIỂM TRA phiên âm, ghi kết quả về review.xlsx."""
from __future__ import annotations

import csv
import functools
import importlib.util
import re
import subprocess
import sys
from pathlib import Path

from .storage import read_json, read_jsonl, write_json
from .text import CJK, strip_punct_han, strip_punct_qn

REPO_ROOT = Path(__file__).resolve().parent.parent
TOOL_REL = "tools/SN-QN-alignment"
TOOL_DIR = REPO_ROOT / TOOL_REL
TRANS_DICT, SIM_DICT = "dict/QuocNgu_SinoNom_TongHop3.csv", "dict/SinoNom_Similar_Dic_v2.csv"
_TOKEN = re.compile(r"\[MASK\]|□|" + CJK)


def _tool_dir(root) -> Path:
    return Path(root) / TOOL_REL


def check_tool(root) -> list[str]:
    d, miss = _tool_dir(root), []
    for rel, name in (("align_texts.py", "align_texts.py"), (TRANS_DICT, "từ điển QuocNgu_SinoNom_TongHop3.csv"),
                      (SIM_DICT, "từ điển SinoNom_Similar_Dic_v2.csv")):
        if not (d / rel).exists():
            miss.append(f"Thiếu {name} trong {d}")
    for mod, pkg in (("pandas", "pandas"), ("yaml", "PyYAML"), ("xlsxwriter", "XlsxWriter"), ("numpy", "numpy")):
        if importlib.util.find_spec(mod) is None:
            miss.append(f"Thiếu thư viện {pkg} (pip install {pkg})")
    return miss


def _tokens(s) -> list[str]:
    return _TOKEN.findall(strip_punct_han(s))


def _fallback_parts(fb, n) -> list[str] | None:
    lines = [l.strip() for l in str(fb or "").split("\n") if l.strip()]
    if len(lines) == n:
        return lines
    return ["".join(lines)] if n == 1 and lines else None


def _voted_map(voted) -> dict:
    return voted if isinstance(voted, dict) else {v["item_id"]: v for v in voted}


def _bboxes(project, v, n_ve, crops=None) -> list:
    """Khung (tọa độ trang) của từng vế: theo dòng Paddle nếu số dòng = số vế, không thì khung crop."""
    if crops is None:
        crops = {c["crop_id"]: c for c in project.crops()}
    ids = [c for c in (v.get("crops") or {}).get("han", []) if c in crops]
    lines, boxes = [], []
    for cid in ids:
        ox, oy = crops[cid]["box"][:2]
        boxes.append(crops[cid]["box"])
        raw = read_json(project.raw_path("paddle_han", cid), {}) or {}
        for ln in raw.get("lines") or []:
            if ln.get("box"):
                x1, y1, x2, y2 = ln["box"]
                lines.append([x1 + ox, y1 + oy, x2 + ox, y2 + oy])
    if boxes and len(lines) == n_ve:
        return lines
    whole = ([min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)]
             if boxes else "")
    return [whole] * n_ve


def _pair_bbox(project, v, crops=None):
    """Một bbox bao toàn bộ chữ Hán của một cặp, dùng cho tool pair-level."""
    if crops is None:
        crops = {c["crop_id"]: c for c in project.crops()}
    boxes = [crops[cid]["box"] for cid in (v.get("crops") or {}).get("han", []) if cid in crops]
    return ([min(b[0] for b in boxes), min(b[1] for b in boxes),
             max(b[2] for b in boxes), max(b[3] for b in boxes)] if boxes else "")


def tool_rows(rows, voted_by_item, project=None) -> list[dict]:
    voted = _voted_map(voted_by_item)
    n_ve = {}
    for r in rows:
        n_ve[r["item_id"]] = n_ve.get(r["item_id"], 0) + 1
    out, cache = [], {}
    crops = {c["crop_id"]: c for c in project.crops()} if project is not None else None
    for r in rows:
        han, qn = strip_punct_han(r.get("han")), strip_punct_qn(r.get("phien_am"))
        if not han or not qn:
            continue
        iid = r["item_id"]
        v = voted.get(iid) or {}
        if r.get("row_unit") == "pair":
            fb = strip_punct_han(v.get("han_fallback"))
            if len(_tokens(fb)) != len(_tokens(han)):
                fb = ""
            bbox = _pair_bbox(project, v, crops) if project is not None and v else ""
            out.append({"ID": iid, "HanNom": han, "DichAm": qn, "Fallback": fb, "Bbox": bbox})
            continue
        ve = int(r.get("ve") or 1)
        parts = _fallback_parts(v.get("han_fallback"), n_ve[iid])
        fb = strip_punct_han(parts[ve - 1]) if parts and ve - 1 < len(parts) else ""
        if len(_tokens(fb)) != len(_tokens(han)):
            fb = ""
        bbox = ""
        if project is not None and v:
            if iid not in cache:
                cache[iid] = _bboxes(project, v, n_ve[iid], crops)
            bbox = cache[iid][ve - 1] if ve - 1 < len(cache[iid]) else ""
        out.append({"ID": f"{iid}#{ve}", "HanNom": han, "DichAm": qn, "Fallback": fb, "Bbox": bbox})
    return out


def _voted_of(project, voted):
    return _voted_map(voted if voted is not None else read_jsonl(project.out / "05_voted/voted.jsonl"))


def run_tool(project, rows, voted=None, data=None) -> Path:
    d = project.out / "09_dich_am"
    d.mkdir(parents=True, exist_ok=True)
    if data is None:
        data = tool_rows(rows, _voted_of(project, voted), project)
    with open(d / "input.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, ["ID", "HanNom", "DichAm", "Fallback", "Bbox"], lineterminator="\n")
        w.writeheader()
        w.writerows(data)
    tool = _tool_dir(project.root)

    def P(p):
        return Path(p).resolve().as_posix()

    cfg = f"""dataset:
  name: dich_am_{project.section_id}
  input_file: "{P(d / 'input.csv')}"
  columns:
    encoding: utf-8-sig
    sinonom_column: HanNom
    quocngu_column: DichAm
    fallback_column: Fallback
    id_column: ID
dictionary:
  translation_dict: "{P(tool / TRANS_DICT)}"
  similarity_dict: "{P(tool / SIM_DICT)}"
  encoding: utf-8-sig
alignment:
  damaged_tokens:
    - "[MASK]"
  costs: {{match: 0, mismatch: 1, insertion: 1, deletion: 1}}
output:
  directory: "{P(d)}"
  filename: _align.tsv
  statistics_filename: statistic.json
processing:
  verbose: false
  show_progress: false
quick_test: false
"""
    (d / "config.yaml").write_text(cfg, encoding="utf-8", newline="\n")
    res = subprocess.run([sys.executable, "align_texts.py", str(d / "config.yaml")], cwd=tool,
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        print(res.stderr or res.stdout)
        raise RuntimeError("Tool dóng hàng của thầy báo lỗi (xem nội dung ở trên).")
    return d


@functools.lru_cache(maxsize=2)
def _resources(tool_dir: Path):
    spec = importlib.util.spec_from_file_location("align_texts_thay", tool_dir / "align_texts.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod, mod.load_translation_dict(tool_dir / TRANS_DICT), mod.load_similarity_dict(tool_dir / SIM_DICT)


def annotate(project, rows, review_rows=None, voted=None, data=None) -> dict:
    from .review import read_review
    tool, trans, similar = _resources(_tool_dir(project.root))
    voted = _voted_of(project, voted)
    if review_rows is None:
        review_rows = read_review(project)
    finals = {r["item_id"]: str(r.get("han_final") or "") for r in review_rows}

    by_item = {}
    for r in rows:
        by_item.setdefault(r["item_id"], []).append(r)
    inputs = {x["ID"]: x for x in (data if data is not None else tool_rows(rows, voted, project))}
    res = {}
    for iid, item_rows in by_item.items():
        orig = finals.get(iid) or "".join(r["han"] for r in item_rows)
        spans = [m.span() for m in _TOKEN.finditer(orig)]
        errors, repl, ran, offset = [], {}, False, 0
        if any(r.get("row_unit") == "pair" for r in item_rows):
            x = inputs.get(iid)
            if x is not None:
                ran = True
                a_han, a_qn, info = tool.levenshtein_align(
                    x["HanNom"], x["DichAm"], trans, None, x["Fallback"] or None, similar,
                    damaged_tokens=["[MASK]"])
                k = 0
                for ch, w, flag in zip(a_han, a_qn, info):
                    if ch == "_" and flag is False:
                        errors.append(f'thiếu chữ cho "{w}"')
                        continue
                    k += 1
                    if w == "_" and flag is False:
                        errors.append(f'thừa chữ "{ch}"')
                    elif flag is False:
                        errors.append(f"chữ {k}: {ch}≠{w}")
                    elif flag in ("ocr_fallback", "similarity") and k - 1 < len(spans):
                        repl[k - 1] = ch
            goi_y = ""
            if repl:
                out, last = [], 0
                for i, (s, e) in enumerate(spans):
                    if i in repl:
                        out += [orig[last:s], repl[i]]
                        last = e
                goi_y = "".join(out) + orig[last:]
                if goi_y == orig:
                    goi_y = ""
            res[iid] = {"tinh_trang": "bo_qua" if not ran else ("con_loi" if errors else "khop"),
                        "loi": "; ".join(errors), "goi_y": goi_y}
            continue
        for r in sorted(item_rows, key=lambda x: int(x.get("ve") or 1)):
            ve = int(r.get("ve") or 1)
            x = inputs.get(f"{iid}#{ve}")
            if x is not None:
                ran = True
                a_han, a_qn, info = tool.levenshtein_align(
                    x["HanNom"], x["DichAm"], trans, None, x["Fallback"] or None, similar, damaged_tokens=["[MASK]"])
                k = 0
                for ch, w, flag in zip(a_han, a_qn, info):
                    if ch == "_" and flag is False:
                        errors.append(f'vế {ve}: thiếu chữ cho "{w}"')
                        continue
                    k += 1
                    if w == "_" and flag is False:
                        errors.append(f'vế {ve}: thừa chữ "{ch}"')
                    elif flag is False:
                        errors.append(f"vế {ve}, chữ {k}: {ch}≠{w}")
                    elif flag in ("ocr_fallback", "similarity") and offset + k - 1 < len(spans):
                        repl[offset + k - 1] = ch
            offset += len(_tokens(r["han"]))
        goi_y = ""
        if repl:
            out, last = [], 0
            for i, (s, e) in enumerate(spans):
                if i in repl:
                    out += [orig[last:s], repl[i]]
                    last = e
            goi_y = "".join(out) + orig[last:]
            if goi_y == orig:
                goi_y = ""
        res[iid] = {"tinh_trang": "bo_qua" if not ran else ("con_loi" if errors else "khop"),
                    "loi": "; ".join(errors), "goi_y": goi_y}
    d = project.out / "09_dich_am"
    d.mkdir(parents=True, exist_ok=True)
    old = read_json(d / "ket_qua.json", None)
    write_json(d / "ket_qua.json", res)
    if old is not None:
        before = sum(1 for v in old.values() if v.get("tinh_trang") == "con_loi")
        now = sum(1 for v in res.values() if v["tinh_trang"] == "con_loi")
        print(f"Lần trước {before} mục còn lệch, lần này {now}.")
    return res
