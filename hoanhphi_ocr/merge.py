"""Nhóm trưởng gộp các <section_id>_submit.zip thành thư mục nộp <book_name>/."""
from __future__ import annotations

import json
import shutil
import time
import zipfile
from pathlib import Path

from openpyxl import Workbook

from .export import HEADER, check_tsv_xlsx, first_page
from .ppocrlabel import ALL_DIRS, FINAL_DIR
from .submit import SCHEMA
from .storage import ensure_writable, read_json, save_wb, write_json

OCR_MODELS = {"PaddleOCRV5": "PP-OCRv5 (Hán, chạy local)",
              "SenOCR-Zh": "VietAlphaLabs/SenOCR-Zh (Hán, Kaggle)",
              "SenOCR-Vi": "VietAlphaLabs/SenOCR-Vi (Việt, Kaggle)",
              "VietOCR": "VietOCR vgg_transformer (Việt, local)",
              "Qwen2.5-VL-7B": "Qwen/Qwen2.5-VL-7B-Instruct (Hán + Việt, Kaggle)"}
STATS_HEADER = ["phần", "trang", "số dòng", "tình trạng"]


def _text(zf, name):
    try:
        return zf.read(name).decode("utf-8")
    except KeyError:
        return None


def _write(path: Path, text: str):
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    tmp.replace(path)


PAGE_SOURCES = ("tsv", "keys")


def _read_rows(zf, page_source):
    """Các dòng (Hán, Phiên âm, Dịch nghĩa, Trang) của một gói, hoặc (None, lý do).
    page_source='tsv'  (NB6 chuẩn): TSV phải có 4 cột (gói do NB5 mới sinh) → đọc thẳng cột Trang.
    page_source='keys' (tương thích nội bộ): lấy 3 cột đầu của TSV, tính lại Trang từ 07_dong_hang/pairs_with_keys.jsonl
                                  (trang đầu tiên của mục) → dùng được cho cả gói cũ 3 cột lẫn gói mới 4 cột."""
    names = zf.namelist()
    tsv_name = next((n for n in names if n.startswith("07_dong_hang/") and n.endswith("_parallel.tsv")), None)
    if tsv_name is None:
        return None, "không có file *_parallel.tsv trong 07_dong_hang/"
    rows = [l.split("\t") for l in _text(zf, tsv_name).split("\n") if l != ""]
    if page_source == "tsv":
        if any(len(r) != 4 for r in rows):
            return None, ("TSV không có cột Trang (gói do NB5 cũ sinh ra, 3 cột) → yêu cầu thành viên "
                          "cập nhật hoanhphi_ocr/ rồi chạy lại NB5 để tạo ZIP 4 cột")
        bad = [i + 1 for i, r in enumerate(rows) if not (r[3].isdigit() and int(r[3]) > 0)]
        if bad:
            return None, f"cột Trang không phải số ở dòng {bad[:5]}"
        return [tuple(r) for r in rows], None
    if any(len(r) not in (3, 4) for r in rows):
        return None, "TSV có dòng không đủ 3 cột"
    keys_txt = _text(zf, "07_dong_hang/pairs_with_keys.jsonl")
    if keys_txt is None:
        return None, "không có 07_dong_hang/pairs_with_keys.jsonl → không tính được Trang"
    keys = [json.loads(l) for l in keys_txt.splitlines() if l.strip()]
    if len(keys) != len(rows):
        return None, f"pairs_with_keys.jsonl có {len(keys)} dòng nhưng TSV có {len(rows)} dòng"
    out = []
    for i, (r, k) in enumerate(zip(rows, keys), start=1):
        if tuple(r[:3]) != (k.get("han", ""), k.get("phien_am", ""), k.get("viet", "")):
            return None, f"dòng {i} của TSV không khớp pairs_with_keys.jsonl"
        p = first_page(k.get("pages"))
        if p is None or p <= 0:
            return None, f"dòng {i} ({k.get('item_id')}) không có trang trong pairs_with_keys.jsonl"
        out.append((*r[:3], str(p)))
    return out, None


def merge_submissions(root, inbox, dest, copy_images="all", n_members=4, min_rows_per_member=None,
                      page_source="tsv", row_unit=None) -> dict:
    """copy_images: 'all' (ảnh vào mọi thư mục model + 03_ocr_Final) | 'final' | 'none'.
    page_source: 'tsv' (NB6 chuẩn, gói NB5 mới 4 cột) | 'keys' (tương thích nội bộ, gói cũ 3 cột) — xem _read_rows.
    Dù nguồn nào, TSV + XLSX gộp luôn có 4 cột Hán | Phiên âm | Dịch nghĩa | Trang.
    ``min_rows_per_member`` là ngưỡng tùy chọn do người chạy đặt; ``None`` nghĩa
    là không áp chỉ tiêu số dòng. ``row_unit='pair'`` là chế độ tùy chọn: chỉ
    nhận ZIP NB5 đã xuất một dòng cho một mục/cặp."""
    assert copy_images in ("all", "final", "none")
    assert page_source in PAGE_SOURCES, f"page_source phải là một trong {PAGE_SOURCES}"
    if min_rows_per_member is not None:
        assert isinstance(min_rows_per_member, int) and min_rows_per_member > 0, \
            "min_rows_per_member phải là số nguyên dương hoặc None"
    root, inbox, dest = Path(root), Path(inbox), Path(dest)
    cfg = read_json(root / "book_config.json")
    book_name = cfg["book_name"]
    order = list(cfg["sections"])
    sections = {s: {"status": "chưa nộp"} for s in order}
    invalid, chosen, rejected, zip_rows = [], {}, {}, {}

    for zp in sorted(inbox.glob("*_submit*.zip")):
        try:
            with zipfile.ZipFile(zp) as zf:
                man = json.loads(zf.read("manifest.json"))
                zip_rows[zp] = _read_rows(zf, page_source)
        except Exception as e:
            invalid.append((zp.name, f"không đọc được: {e!r}"))
            continue
        sid = man.get("section_id")
        if sid not in order:
            invalid.append((zp.name, f"phần '{sid}' không có trong book_config.json"))
            continue
        if man.get("schema_version") != SCHEMA:
            invalid.append((zp.name, f"schema_version '{man.get('schema_version')}' khác '{SCHEMA}'"))
            continue
        if man.get("book_name") != book_name:
            invalid.append((zp.name, f"gói của sách '{man.get('book_name')}', không phải '{book_name}'"))
            continue
        if row_unit is not None and man.get("row_unit") != row_unit:
            rejected.setdefault(sid, []).append((zp.name, man.get("created", "")))
            invalid.append((zp.name, f"row_unit '{man.get('row_unit')}' khác '{row_unit}' (cần chạy lại NB5 mới)"))
            continue
        if not man.get("validation_ok"):
            rejected.setdefault(sid, []).append((zp.name, man.get("created", "")))
            invalid.append((zp.name, "validation_ok không đạt (kiểm tra lại bước dóng hàng ở NB4)"))
            continue
        if zip_rows[zp][1]:
            rejected.setdefault(sid, []).append((zp.name, man.get("created", "")))
            invalid.append((zp.name, zip_rows[zp][1]))
            continue
        if sid in chosen:
            old = chosen[sid]
            newer = (zp, man) if man.get("created", "") > old[1].get("created", "") else old
            print(f"CẢNH BÁO: phần {sid} có 2 gói ({old[0].name}, {zp.name}) → dùng {newer[0].name} (mới hơn)")
            chosen[sid] = newer
        else:
            chosen[sid] = (zp, man)

    for sid, lst in rejected.items():
        if sid in chosen:
            for name, created in lst:
                if created > chosen[sid][1].get("created", ""):
                    print(f"CẢNH BÁO: gói {name} (mới hơn) bị loại (xem KHÔNG DÙNG bên dưới) → đang dùng "
                          f"{chosen[sid][0].name} (cũ hơn) cho phần {sid}")
    ensure_writable(dest / "04_dong_hang" / f"{book_name}_parallel.xlsx")
    for sub in ("01_nguon", "02_ocr_tho", "03_ocr_Final", "04_dong_hang", "05_bao_cao"):
        shutil.rmtree(dest / sub, ignore_errors=True)
    (dest / "01_nguon").mkdir(parents=True, exist_ok=True)
    pdf = root / cfg["pdf"]
    if pdf.exists():
        shutil.copy(pdf, dest / "01_nguon" / pdf.name)
    else:
        print(f"CẢNH BÁO: không thấy PDF nguồn {pdf} — hãy chép tay vào 01_nguon/.")

    def dir_of(d):
        return dest / FINAL_DIR if d == FINAL_DIR else dest / "02_ocr_tho" / d
    img_dirs = ALL_DIRS if copy_images == "all" else [FINAL_DIR] if copy_images == "final" else []
    for d in ALL_DIRS:
        dir_of(d).mkdir(parents=True, exist_ok=True)

    rows, stat_rows = [], []
    label = {d: {} for d in ALL_DIRS}      # tên ảnh -> (dòng Label, phần)
    fstate = {d: {} for d in ALL_DIRS}
    for sid in order:
        if sid not in chosen:
            continue
        zp, man = chosen[sid]
        with zipfile.ZipFile(zp) as zf:
            names = zf.namelist()
            sec_rows = zip_rows[zp][0]
            rows += sec_rows
            if man.get("n_rows") is not None and man["n_rows"] != len(sec_rows):
                print(f"CẢNH BÁO: phần {sid}: manifest ghi {man['n_rows']} dòng nhưng TSV có {len(sec_rows)} dòng")
            for d in ALL_DIRS:
                for store, fname in ((label, "Label.txt"), (fstate, "fileState.txt")):
                    for l in (_text(zf, f"08_ppocrlabel/{d}/{fname}") or "").splitlines():
                        if not l.strip():
                            continue
                        key = l.split("\t", 1)[0]
                        if key in store[d] and store[d][key][1] != sid and store is label:
                            print(f"CẢNH BÁO: {key} có ở cả {store[d][key][1]} và {sid} → lấy {sid} (phần sau)")
                        store[d].pop(key, None)
                        store[d][key] = (l, sid)
            imgs = []
            for n in names:
                if not (n.startswith("images/") and n.endswith(".jpg")):
                    continue
                if n.count("/") != 1 or Path(n).name != n[len("images/"):] or "\\" in n:
                    print(f"CẢNH BÁO: bỏ qua file ảnh có tên không an toàn trong {zp.name}: {n!r}")
                    continue
                imgs.append(n)
            for n in imgs:
                blob = zf.read(n)
                for d in img_dirs:
                    (dir_of(d) / n.split("/", 1)[1]).write_bytes(blob)
        tinh_trang = "đủ" if man.get("complete") else f"thiếu: {man.get('missing_pages') or 'phiếu OCR'}"
        sections[sid] = {"status": "ok" if man.get("complete") else "thiếu", "file": zp.name,
                         "pages_done": man.get("pages_done"),
                         "pages_total": man.get("pages_total"), "missing_pages": man.get("missing_pages"),
                         "n_rows": len(sec_rows), "n_images": len(imgs)}
        trang = f"{man.get('pages_done')}/{man.get('pages_total')}"
        stat_rows.append([sid, trang, len(sec_rows), tinh_trang])

    for d in ALL_DIRS:
        _write(dir_of(d) / "Label.txt", "".join(v[0] + "\n" for v in label[d].values()))
        _write(dir_of(d) / "fileState.txt", "".join(v[0] + "\n" for v in fstate[d].values()))

    target = n_members * min_rows_per_member if min_rows_per_member is not None else None
    d_dh = dest / "04_dong_hang"
    d_dh.mkdir(parents=True, exist_ok=True)
    tsv, xlsx = d_dh / f"{book_name}_parallel.tsv", d_dh / f"{book_name}_parallel.xlsx"
    ensure_writable(xlsx)
    _write(tsv, "".join("\t".join(r) + "\n" for r in rows))
    wb = Workbook()
    w1 = wb.active
    w1.title = "DONG_HANG"
    w1.append(HEADER)
    for r in rows:
        w1.append([*r[:3], int(r[3])])
    w2 = wb.create_sheet("THONG_KE")
    w2.append(STATS_HEADER)
    for r in stat_rows:
        w2.append(r)
    w2.append(["TỔNG", "", len(rows), ""])
    if target is None:
        w2.append(["chỉ tiêu", "", "", "không đặt"])
    else:
        w2.append([f"chỉ tiêu {n_members} người x {min_rows_per_member}", "", target,
                   "đạt" if len(rows) >= target else f"thiếu {target - len(rows)}"])
    save_wb(wb, xlsx)
    checks = check_tsv_xlsx(tsv, xlsx)

    d_bc = dest / "05_bao_cao"
    d_bc.mkdir(parents=True, exist_ok=True)
    for key, i in (("han", 0), ("phien_am", 1), ("dich_nghia", 2)):
        txt = "".join(r[i] + "\n" for r in rows if len(r) > i and r[i].strip())
        _write(d_bc / f"{book_name}_{key}_clean.txt", txt)
    report = {"book": book_name, "pdf": cfg["pdf"], "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
              **checks, "sections": sections, "invalid_zips": invalid, "target_rows": target,
              "ocr_models": OCR_MODELS, "copy_images": copy_images, "page_source": page_source,
              "row_unit": row_unit or "mixed/legacy",
              "ghi_chu": "File dich_nghia_clean.txt bỏ các dòng dịch nghĩa rỗng (vd. câu đối Nôm); "
                         "han_clean/phien_am_clean mỗi dòng một vế."}
    write_json(d_bc / "thong_ke.json", report)

    return report


def print_merge(report: dict) -> None:
    print(f"{'phần':26} {'trạng thái':10} {'trang':>8} {'dòng':>7}  ghi chú")
    for sid, s in report["sections"].items():
        pages = f"{s.get('pages_done')}/{s.get('pages_total')}" if "pages_done" in s else ""
        note = f"thiếu trang {s['missing_pages']}" if s.get("missing_pages") else ""
        print(f"{sid:26} {s['status']:10} {pages:>8} {s.get('n_rows', ''):>7}  {note}")
    for name, why in report["invalid_zips"]:
        print(f"KHÔNG DÙNG {name}: {why}")
    target = report.get("target_rows")
    target_text = target if target is not None else "không đặt"
    print(f"\nTỔNG {report['n_rows']} dòng ({report.get('row_unit', 'unknown')}) / chỉ tiêu {target_text} | ok={report['ok']} | "
          f"4 cột/dòng={report['every_line_4_cols']} | Trang hợp lệ={report['page_ok']} | "
          f"TSV=XLSX={report['tsv_equals_xlsx']} | trùng={report['duplicates']} | Trang lấy từ: "
          f"{'cột Trang của TSV' if report.get('page_source') == 'tsv' else 'pairs_with_keys.jsonl'}")
    if report["page_ok"] and not report["page_non_decreasing"]:
        print("CẢNH BÁO: cột Trang có chỗ giảm (thứ tự dòng không theo trang) — kiểm tra lại thứ tự phần/mục.")
