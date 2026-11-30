"""Gói nộp của thành viên: <section_id>_submit.zip gửi nhóm trưởng."""
from __future__ import annotations

import io
import json
import time
import zipfile
from pathlib import Path

from PIL import Image

from .ppocrlabel import ALL_DIRS, image_name
from .storage import read_json

SCHEMA = "hoanhphi-submit-v1"


def build_submit_zip(project, report: dict, cov: dict, jpg_quality: int = 85) -> Path:
    pages = sorted({c["page"] for c in project.crops()})
    ket_qua = read_json(project.out / "09_dich_am/ket_qua.json", None) or {}
    con_loi = sum(1 for v in ket_qua.values() if v.get("tinh_trang") == "con_loi")
    complete = bool(cov["complete_layout"]) and not cov["missing_votes"]
    manifest = {"schema_version": SCHEMA, "section_id": project.section_id, "book_name": project.book_name,
                "pages_range": list(project.section["pages"]),
                "pages_total": cov["pages_total"], "pages_done": cov["pages_done"],
                "missing_pages": cov["missing_pages"], "complete": complete,
                "n_rows": report["n_rows"], "validation_ok": bool(report["ok"]),
                "row_unit": report.get("row_unit", "verse"),
                "n_pairs": report.get("n_pairs"),
                "n_dich_am_con_loi": con_loi, "created": time.strftime("%Y-%m-%dT%H:%M:%S")}
    zpath = project.out / f"{project.section_id}_submit.zip"
    tmp = zpath.with_name(zpath.name + ".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=1))
        for f in sorted((project.out / "07_dong_hang").glob("*")):
            if f.is_file():
                z.write(f, f"07_dong_hang/{f.name}")
        for d in ALL_DIRS:
            for name in ("Label.txt", "fileState.txt"):
                f = project.out / "08_ppocrlabel" / d / name
                if f.exists():
                    z.write(f, f"08_ppocrlabel/{d}/{name}")
        review = project.out / "06_review/review.xlsx"
        if review.exists():
            z.write(review, "review.xlsx")
        for p in pages:
            src = project.page_path(p)
            if not src.exists():
                continue
            buf = io.BytesIO()
            with Image.open(src) as im:
                im.convert("RGB").save(buf, "JPEG", quality=jpg_quality)
            z.writestr(f"images/{image_name(project.book_name, p)}", buf.getvalue())
    tmp.replace(zpath)
    print(f"Gói nộp: {zpath} ({zpath.stat().st_size / 1e6:.1f} MB)")
    print(f"  {manifest['pages_done']}/{manifest['pages_total']} trang, {manifest['n_rows']} dòng dóng hàng, "
          f"complete={complete}, validation_ok={manifest['validation_ok']}")
    if not complete:
        print("  LƯU Ý: phần chưa đủ (còn trang chưa chạy hoặc thiếu phiếu OCR) — vẫn gửi được để nhóm trưởng gộp thử.")
    print("→ Gửi file này cho nhóm trưởng.")
    return zpath
