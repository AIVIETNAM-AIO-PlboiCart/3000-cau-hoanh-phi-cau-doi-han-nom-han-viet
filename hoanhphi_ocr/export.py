"""Tách vế theo item + TSV/XLSX 3 cột (Hán | Phiên âm | Dịch nghĩa) + kiểm tra định dạng."""
from __future__ import annotations

import re
from pathlib import Path

from openpyxl import Workbook, load_workbook

from .storage import read_jsonl, save_wb, write_json, write_jsonl, ensure_writable
from .text import clean_cell, clean_lines

HEADER = ["Hán", "Phiên âm", "Dịch nghĩa"]


def _by_semicolon(text) -> list[str]:
    parts = re.findall(r"[^;；]*[;；]|[^;；]+$", str(text or ""))
    return [p.strip() for p in parts if p.strip()]


def _split_col(text, n):
    """Trả (các phần, bị_lệch). Cột trống → n ô trống."""
    text = str(text or "").strip()
    if not text:
        return [""] * n, False
    if n == 1:
        return [" ".join(text.split())], False
    for parts in (_by_semicolon(text), clean_lines(text)):
        if len(parts) == n:
            return parts, False
    return [" ".join(text.split())], True


def split_item(row: dict):
    han = clean_lines(row.get("han_final"))
    n = len(han)
    if n == 0:
        return [], []
    pa, bad_pa = _split_col(row.get("phien_am_final"), n)
    vi, bad_vi = _split_col(row.get("viet_final"), n)
    flags = []
    if bad_pa or bad_vi:
        flags.append("split_mismatch")
        han = ["".join(han)]
        n = 1
    out = [{"item_id": row.get("item_id"), "ve": i + 1,
            "han": clean_cell(h, "han"), "phien_am": clean_cell(pa[i], "viet"),
            "viet": clean_cell(vi[i], "viet")} for i, h in enumerate(han)]
    out = [o for o in out if o["han"]]
    return out, flags


def build_rows(project, review_rows):
    rows, problems = [], []
    for r in review_rows:
        if str(r.get("drop") or "").strip():
            continue
        ves, flags = split_item(r)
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


def write_parallel(project, rows, problems) -> dict:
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
    report = {"section_id": project.section_id, **check_tsv_xlsx(tsv, xlsx), "n_items": n_items,
              "problems": problems,
              "split_mismatch_items": sorted({r["item_id"] for r in rows if "split_mismatch" in r.get("flags", [])}),
              "flagged_items": [v["item_id"] for v in voted if v.get("flags") or v.get("can_xem")]}
    write_json(d / "validation_report.json", report)
    return report
