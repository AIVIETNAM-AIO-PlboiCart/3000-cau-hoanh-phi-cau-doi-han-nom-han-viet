"""Tách vế theo item + TSV/XLSX 3 cột (Hán | Phiên âm | Dịch nghĩa) + kiểm tra định dạng."""
from __future__ import annotations

import re
from pathlib import Path

from openpyxl import Workbook, load_workbook

from .storage import read_jsonl, save_wb, write_json, write_jsonl, ensure_writable
from .text import clean_cell

HEADER = ["Hán", "Phiên âm", "Dịch nghĩa"]


def _by_semicolon(text) -> list[str]:
    parts = re.findall(r"[^;；]*[;；]|[^;；]+$", str(text or ""))
    return [p.strip() for p in parts if p.strip()]


def _lines(text) -> list[str]:
    out = []
    for ln in str(text or "").split("\n"):
        ln = ln.strip()
        if ln and (not out or out[-1] != ln):
            out.append(ln)
    return out


def _split_col(text, n):
    """Trả các phần (đúng n) hoặc None nếu lệch. Cột trống → n ô trống."""
    text = str(text or "").strip()
    if not text:
        return [""] * n
    for parts in (_by_semicolon(text), _lines(text)):
        if len(parts) == n:
            return parts
    return None


def split_item(row: dict, profile: str = "hoanh_phi"):
    han = [clean_cell(h, "han") for h in _lines(row.get("han_final"))]
    if not han:
        return [], []
    n = len(han)
    pa_t, vi_t = row.get("phien_am_final"), row.get("viet_final")
    mismatch = any(not h for h in han)
    if n == 1:
        if profile != "hoanh_phi":
            mismatch = mismatch or len(_by_semicolon(pa_t)) >= 2 or len(_by_semicolon(vi_t)) >= 2
        pa, vi = [" ".join(str(pa_t or "").split())], [" ".join(str(vi_t or "").split())]
    else:
        pa, vi = _split_col(pa_t, n), _split_col(vi_t, n)
        if pa is None or vi is None:
            mismatch = True
        if mismatch:
            han = ["".join(han)]
            pa, vi = [" ".join(str(pa_t or "").split())], [" ".join(str(vi_t or "").split())]
    if not han[0]:
        return [], []
    out = [{"item_id": row.get("item_id"), "ve": i + 1, "han": h,
            "phien_am": clean_cell(pa[i], "viet"), "viet": clean_cell(vi[i], "viet")}
           for i, h in enumerate(han)]
    return out, (["split_mismatch"] if mismatch else [])


def build_rows(project, review_rows):
    rows, problems = [], []
    for r in review_rows:
        if str(r.get("drop") or "").strip():
            continue
        ves, flags = split_item(r, project.section.get("profile", "hoanh_phi"))
        if not ves:
            problems.append({"item_id": r.get("item_id"), "pages": r.get("pages"), "issue": "MISSING_HAN"})
            continue
        for v in ves:
            v["pages"] = r.get("pages")
            if flags:
                v["flags"] = flags
        rows.extend(ves)
    return rows, problems


def check_tsv_xlsx(tsv, xlsx) -> dict:
    lines = Path(tsv).read_text(encoding="utf-8").splitlines()
    sheet = load_workbook(xlsx)["DONG_HANG"]
    xl = [tuple("" if c is None else str(c) for c in r) for r in sheet.iter_rows(min_row=2, values_only=True)]
    hdr = [c.value for c in sheet[1]]
    two_tabs = all(l.count("\t") == 2 for l in lines)
    res = {
        "n_rows": len(lines),
        "header_ok": hdr == HEADER,
        "every_line_two_tabs": two_tabs,
        "no_empty_han": two_tabs and all(l.split("\t")[0].strip() for l in lines),
        "tsv_equals_xlsx": two_tabs and [tuple(l.split("\t")) for l in lines] == xl,
        "duplicates": len(lines) - len(set(lines)),
    }
    res["ok"] = all(res[k] for k in ("header_ok", "every_line_two_tabs", "no_empty_han", "tsv_equals_xlsx"))
    return res


def write_parallel(project, rows, problems, dropped=None) -> dict:
    d = project.out / "07_dong_hang"
    d.mkdir(parents=True, exist_ok=True)
    name = f"{project.book_name}_{project.section_id}_parallel"
    tsv, xlsx = d / f"{name}.tsv", d / f"{name}.xlsx"
    ensure_writable(xlsx)
    tmp = tsv.with_suffix(".tsv.tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write("".join(f"{r['han']}\t{r['phien_am']}\t{r['viet']}\n" for r in rows))
    tmp.replace(tsv)
    n_items = len({r["item_id"] for r in rows})
    pages = sorted({int(p) for r in rows for p in re.findall(r"\d+", str(r.get("pages") or ""))})
    wb = Workbook()
    w1 = wb.active
    w1.title = "DONG_HANG"
    w1.append(HEADER)
    for r in rows:
        w1.append([r["han"], r["phien_am"], r["viet"]])
    w2 = wb.create_sheet("THONG_KE")
    for kv in [("phan", project.section_id), ("trang", ",".join(map(str, pages))), ("so_dong", len(rows)),
               ("so_muc", n_items), ("muc_thieu", len(problems))]:
        w2.append(list(kv))
    save_wb(wb, xlsx)
    write_jsonl(d / "pairs_with_keys.jsonl", [{"section_id": project.section_id, **r} for r in rows])
    voted = read_jsonl(project.out / "05_voted/voted.jsonl")
    if dropped is None:
        from .review import read_review
        keep = {r["item_id"] for r in read_review(project)}
        dropped = [v["item_id"] for v in voted if keep and v["item_id"] not in keep]
    dropped = set(dropped)
    report = {"section_id": project.section_id, **check_tsv_xlsx(tsv, xlsx), "n_items": n_items,
              "problems": problems,
              "split_mismatch_items": sorted({r["item_id"] for r in rows if "split_mismatch" in r.get("flags", [])}),
              "flagged_items": [v["item_id"] for v in voted
                              if (v.get("flags") or v.get("can_xem")) and v["item_id"] not in dropped]}
    write_json(d / "validation_report.json", report)
    return report
