"""Nhóm trưởng gộp các <section_id>_submit.zip thành thư mục nộp <book_name>/."""
from __future__ import annotations

import json
import shutil
import time
import zipfile
from pathlib import Path

from openpyxl import Workbook

from .export import HEADER, check_tsv_xlsx
from .ppocrlabel import ALL_DIRS, FINAL_DIR
from .submit import SCHEMA
from .storage import ensure_writable, read_json, save_wb, write_json

OCR_MODELS = {"PaddleOCRV5": "PP-OCRv5 (Hán, chạy local)",
              "SenOCR-Zh": "VietAlphaLabs/SenOCR-Zh (Hán, Kaggle)",
              "SenOCR-Vi": "VietAlphaLabs/SenOCR-Vi (Việt, Kaggle)",
              "VietOCR": "VietOCR vgg_transformer (Việt, local)",
              "Qwen2.5-VL-7B": "Qwen/Qwen2.5-VL-7B-Instruct (Hán + Việt, Kaggle)"}
STATS_HEADER = ["phần", "trang", "số dòng", "tình trạng"]
PHAN_CONG_HEADER = ["phần", "người làm", "file zip", "trang", "số dòng", "tình trạng"]
PHAN_CONG_FILE = "phan_cong.xlsx"   # chỉ cho nhóm trưởng, ghi trong INBOX (ngoài thư mục nộp)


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


def merge_submissions(root, inbox, dest, copy_images="all", n_members=4, min_rows_per_member=2000) -> dict:
    """copy_images: 'all' (ảnh vào mọi thư mục model + 03_ocr_Final) | 'final' | 'none'."""
    assert copy_images in ("all", "final", "none")
    root, inbox, dest = Path(root), Path(inbox), Path(dest)
    cfg = read_json(root / "book_config.json")
    book_name = cfg["book_name"]
    order = list(cfg["sections"])
    sections = {s: {"status": "chưa nộp"} for s in order}
    invalid, chosen, rejected = [], {}, {}

    for zp in sorted(inbox.glob("*_submit*.zip")):
        try:
            with zipfile.ZipFile(zp) as zf:
                man = json.loads(zf.read("manifest.json"))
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
        if not man.get("validation_ok"):
            rejected.setdefault(sid, []).append((zp.name, man.get("created", "")))
            invalid.append((zp.name, "validation_ok không đạt (kiểm tra lại bước dóng hàng ở NB4)"))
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
                    print(f"CẢNH BÁO: gói {name} (mới hơn) bị loại vì validation_ok không đạt → đang dùng "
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

    rows, stat_rows, phan_cong = [], [], []
    label = {d: {} for d in ALL_DIRS}      # tên ảnh -> (dòng Label, phần)
    fstate = {d: {} for d in ALL_DIRS}
    for sid in order:
        if sid not in chosen:
            continue
        zp, man = chosen[sid]
        with zipfile.ZipFile(zp) as zf:
            names = zf.namelist()
            tsv_name = next((n for n in names if n.startswith("07_dong_hang/") and n.endswith("_parallel.tsv")), None)
            if tsv_name is None:
                print(f"CẢNH BÁO: gói {zp.name} không có file *_parallel.tsv trong 07_dong_hang/")
            sec_rows = [tuple(l.split("\t")) for l in (_text(zf, tsv_name) if tsv_name else "").split("\n") if l != ""]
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
        phan_cong.append([sid, (man.get("owner") or "").strip() or "(chưa ghi tên)", zp.name,
                          trang, len(sec_rows), tinh_trang])

    for d in ALL_DIRS:
        _write(dir_of(d) / "Label.txt", "".join(v[0] + "\n" for v in label[d].values()))
        _write(dir_of(d) / "fileState.txt", "".join(v[0] + "\n" for v in fstate[d].values()))

    target = n_members * min_rows_per_member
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
        w1.append(list(r))
    w2 = wb.create_sheet("THONG_KE")
    w2.append(STATS_HEADER)
    for r in stat_rows:
        w2.append(r)
    w2.append(["TỔNG", "", len(rows), ""])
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
              "ocr_models": OCR_MODELS, "copy_images": copy_images,
              "ghi_chu": "File dich_nghia_clean.txt bỏ các dòng dịch nghĩa rỗng (vd. câu đối Nôm); "
                         "han_clean/phien_am_clean mỗi dòng một vế."}
    write_json(d_bc / "thong_ke.json", report)

    pc_path = inbox / PHAN_CONG_FILE
    ensure_writable(pc_path)
    wb_pc = Workbook()
    ws_pc = wb_pc.active
    ws_pc.title = "PHAN_CONG"
    ws_pc.append(PHAN_CONG_HEADER)
    for r in phan_cong:
        ws_pc.append(r)
    save_wb(wb_pc, pc_path)
    report["phan_cong"] = str(pc_path)
    return report


def print_merge(report: dict) -> None:
    print(f"{'phần':26} {'trạng thái':10} {'trang':>8} {'dòng':>7}  ghi chú")
    for sid, s in report["sections"].items():
        pages = f"{s.get('pages_done')}/{s.get('pages_total')}" if "pages_done" in s else ""
        note = f"thiếu trang {s['missing_pages']}" if s.get("missing_pages") else ""
        print(f"{sid:26} {s['status']:10} {pages:>8} {s.get('n_rows', ''):>7}  {note}")
    for name, why in report["invalid_zips"]:
        print(f"KHÔNG DÙNG {name}: {why}")
    print(f"\nTỔNG {report['n_rows']} dòng / chỉ tiêu {report['target_rows']} | ok={report['ok']} | "
          f"2 tab/dòng={report['every_line_two_tabs']} | TSV=XLSX={report['tsv_equals_xlsx']} | "
          f"trùng={report['duplicates']}")
