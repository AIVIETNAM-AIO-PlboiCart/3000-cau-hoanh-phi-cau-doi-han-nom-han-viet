"""Tách vế theo item + TSV/XLSX 4 cột (Hán | Phiên âm | Dịch nghĩa | Trang) + kiểm tra định dạng.

Cột "Trang" (yêu cầu bổ sung của thầy): trang PDF ĐẦU TIÊN của mục (pages "431, 432" → 431);
hai vế câu đối cùng một mục nên cùng trang."""
from __future__ import annotations

import re
from pathlib import Path

from openpyxl import Workbook, load_workbook

from .storage import read_jsonl, save_wb, write_json, write_jsonl, ensure_writable
from .text import CJK, clean_cell, strip_punct_qn

HEADER = ["Hán", "Phiên âm", "Dịch nghĩa", "Trang"]
N_COLS = len(HEADER)
_HAN_TOKEN = re.compile(r"\[MASK\]|□|" + CJK)
_HAN_SEP = re.compile(r"[\s·・‧•，,、。．.；;：:]*")


def _by_semicolon(text) -> list[str]:
    parts = re.findall(r"[^;；]*[;；]|[^;；]+$", str(text or ""))
    return [p.strip() for p in parts if p.strip()]


def _by_period(text) -> list[str]:
    parts = re.findall(r"[^.。]*[.。]|[^.。]+$", " ".join(str(text or "").split()))
    return [p.strip() for p in parts if re.search(r"\w", p)]


def first_page(pages) -> int | None:
    """Trang đầu tiên của mục từ cột pages của review ('431, 432' → 431; 62 → 62; rỗng → None)."""
    nums = [int(x) for x in re.findall(r"\d+", "" if pages is None else str(pages))]
    return min(nums) if nums else None


def expected_verses(profile: str) -> int:
    """Số vế nội dung của một item; không phải số dòng vật lý trên ảnh.

    Hoành phi là một đơn vị. Các profile còn lại của sách này là câu đối/
    Nôm đối, gồm hai vế. Dòng phiên âm hoặc dịch bị xuống hàng vẫn thuộc cùng
    một vế và phải được gộp ở bước tách cột.
    """
    return 1 if profile == "hoanh_phi" else 2


def _syllables(text) -> int:
    return len(strip_punct_qn(text).split())


def split_han_by_phien_am(han, phien_am) -> str | None:
    """Câu đối: Hán 1 dòng → "vế 1\\nvế 2", cắt theo số âm tiết vế 1 của phiên âm (1 chữ = 1 âm).
    Phiên âm không chia được 2 vế → chia đôi (2 vế câu đối bằng số chữ) nếu số chữ chẵn.
    Chỉ chèn xuống dòng, không đổi chữ; trả None khi đã nhiều dòng hoặc số chữ ≠ số âm."""
    han = str(han or "").strip()
    if not han or "\n" in han:
        return None
    pa = _split_col(phien_am, 2)
    if pa and all(pa):
        n1, total = _syllables(pa[0]), _syllables(pa[0]) + _syllables(pa[1])
    else:
        total = _syllables(phien_am)
        if total % 2:
            return None
        n1 = total // 2
    spans = [m.span() for m in _HAN_TOKEN.finditer(han)]
    if not n1 or len(spans) != total:
        return None
    cut = spans[n1 - 1][1]
    sep = _HAN_SEP.match(han, cut).end()            # dấu ngăn (·，…) giữ ở cuối vế 1
    left, right = (han[:cut] + han[cut:sep]).rstrip(), han[sep:]
    return f"{left}\n{right}" if right else None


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
    for parts in (_by_semicolon(text), _lines(text), _by_period(text)):
        if len(parts) == n:
            return parts
    return None


def split_item(row: dict, profile: str = "hoanh_phi"):
    han_t = row.get("han_final")
    if profile != "hoanh_phi":
        han_t = split_han_by_phien_am(han_t, row.get("phien_am_final")) or han_t
    han = [clean_cell(h, "han") for h in _lines(han_t)]
    if not han:
        return [], []
    n = len(han)
    pa_t, vi_t = row.get("phien_am_final"), row.get("viet_final")
    mismatch = any(not h for h in han)
    expected = expected_verses(profile)
    if profile in {"couplet", "nom"} and n > expected:
        # Không biến số dòng Hán bất thường thành số vế mới. Đây là lỗi
        # phân tách nội dung cần gắn cờ; giữ toàn bộ text để không làm mất dữ liệu.
        mismatch = True
        han = ["".join(han)]
        pa, vi = [" ".join(str(pa_t or "").split())], [" ".join(str(vi_t or "").split())]
    elif n == 1:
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


def build_pair_rows(project, review_rows):
    """Tạo một dòng dóng hàng cho mỗi item/cặp trong review.xlsx.

    review.xlsx vốn đã có một dòng cho mỗi item. Hàm này giữ nguyên toàn bộ
    hai vế trong cùng một dòng, thay vì biến item thành hai dòng ``ve``.
    ``row_unit`` được ghi rõ để manifest/NB6 không nhầm với gói cũ theo vế.
    """
    rows, problems = [], []
    for r in review_rows:
        if str(r.get("drop") or "").strip():
            continue
        han = clean_cell(r.get("han_final"), "han")
        if not han:
            problems.append({"item_id": r.get("item_id"), "pages": r.get("pages"),
                             "issue": "MISSING_HAN"})
            continue
        rows.append({
            "item_id": r.get("item_id"),
            "row_unit": "pair",
            "han": han,
            "phien_am": clean_cell(r.get("phien_am_final"), "viet"),
            "viet": clean_cell(r.get("viet_final"), "viet"),
            "pages": r.get("pages"),
        })
    return rows, problems


def check_tsv_xlsx(tsv, xlsx) -> dict:
    lines = Path(tsv).read_text(encoding="utf-8").splitlines()
    sheet = load_workbook(xlsx)["DONG_HANG"]
    xl = [tuple("" if c is None else str(c) for c in r) for r in sheet.iter_rows(min_row=2, values_only=True)]
    hdr = [c.value for c in sheet[1]]
    cols_ok = all(l.count("\t") == N_COLS - 1 for l in lines)
    rows = [l.split("\t") for l in lines] if cols_ok else []
    pages = [int(r[3]) if r[3].isdigit() else None for r in rows]
    res = {
        "n_rows": len(lines),
        "header_ok": hdr == HEADER,
        "every_line_4_cols": cols_ok,
        "no_empty_han": cols_ok and all(r[0].strip() for r in rows),
        "page_ok": cols_ok and all(p is not None and p > 0 for p in pages),
        # chỉ để cảnh báo (không chặn ok): sách xếp theo trang nên số trang thường không giảm
        "page_non_decreasing": cols_ok and None not in pages and all(a <= b for a, b in zip(pages, pages[1:])),
        "tsv_equals_xlsx": cols_ok and [tuple(r) for r in rows] == xl,
        "duplicates": len(lines) - len({tuple(r[:3]) for r in rows}) if cols_ok else 0,  # theo Hán+PA+Dịch
    }
    res["ok"] = all(res[k] for k in ("header_ok", "every_line_4_cols", "no_empty_han", "page_ok", "tsv_equals_xlsx"))
    return res


def _page(r) -> str:
    p = first_page(r.get("pages"))
    return "" if p is None else str(p)


def write_parallel(project, rows, problems, dropped=None) -> dict:
    d = project.out / "07_dong_hang"
    d.mkdir(parents=True, exist_ok=True)
    name = f"{project.book_name}_{project.section_id}_parallel"
    tsv, xlsx = d / f"{name}.tsv", d / f"{name}.xlsx"
    ensure_writable(xlsx)
    tmp = tsv.with_suffix(".tsv.tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write("".join(f"{r['han']}\t{r['phien_am']}\t{r['viet']}\t{_page(r)}\n" for r in rows))
    tmp.replace(tsv)
    n_items = len({r["item_id"] for r in rows})
    units = {str(r.get("row_unit") or "verse") for r in rows}
    row_unit = "pair" if units <= {"pair"} else "verse"
    pages = sorted({int(p) for r in rows for p in re.findall(r"\d+", str(r.get("pages") or ""))})
    wb = Workbook()
    w1 = wb.active
    w1.title = "DONG_HANG"
    w1.append(HEADER)
    for r in rows:
        w1.append([r["han"], r["phien_am"], r["viet"], first_page(r.get("pages"))])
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
              "row_unit": row_unit,
              "n_pairs": n_items if row_unit == "pair" else None,
              "problems": problems,
              "split_mismatch_items": sorted({r["item_id"] for r in rows if "split_mismatch" in r.get("flags", [])}),
              "flagged_items": [v["item_id"] for v in voted
                              if (v.get("flags") or v.get("can_xem")) and v["item_id"] not in dropped]}
    write_json(d / "validation_report.json", report)
    return report
