"""Xuất Label.txt / fileState.txt theo định dạng PPOCRLabel cho từng model + bản cuối (03_ocr_Final).

- Tọa độ trên TRANG GỐC (01_images): khung dòng = box crop + box dòng trong crop.
- paddle_han, vietocr có khung từng dòng; các model VLM và bản cuối: một khung bằng cả crop.
- Tên thư mục con = tên thư mục trong bài nộp, nên gói nộp chỉ cần nối file.
"""
from __future__ import annotations

import json
import re

from .pipeline import ALL_MODELS
from .storage import read_json, read_jsonl
from .text import clean_cell, clean_lines
from .voting import crop_no

MODEL_DIRS = {"paddle_han": "PaddleOCRV5", "vietocr": "VietOCR", "qwen": "Qwen2.5-VL-7B",
              "senocr_zh": "SenOCR-Zh", "senocr_vi": "SenOCR-Vi"}
FINAL_DIR = "03_ocr_Final"
ALL_DIRS = list(MODEL_DIRS.values()) + [FINAL_DIR]
COL = {"han": "han_final", "phien_am": "phien_am_final", "viet": "viet_final"}


def image_name(book_name: str, page: int) -> str:
    return f"{book_name}.{page:04d}.jpg"


def _rect(x1, y1, x2, y2):
    return [[int(x1), int(y1)], [int(x2), int(y1)], [int(x2), int(y2)], [int(x1), int(y2)]]


def _entry(text, points):
    return {"transcription": text, "points": points, "difficult": False}


def _split_for_crops(text, need: int) -> list[str] | None:
    """Tách text theo số dòng crop khi review chỉ lưu một dòng dài.

    Ưu tiên các dòng thật. Nếu OCR/review đã nối các dòng bằng dấu ``;`` hoặc
    ``.`` thì dùng dấu câu đó để khôi phục các phần. Trả ``None`` khi không có
    cách tách chắc chắn; khi đó caller vẫn giữ cảnh báo thay vì tự đoán vị trí.
    """
    lines = clean_lines(text)
    if len(lines) == need:
        return lines
    flat = " ".join(str(text or "").split())
    candidates = []
    for sep in (";", "；"):
        candidates.append([p.strip() for p in flat.split(sep) if p.strip()])
    for sep in (".", "。"):
        candidates.append([p.strip() for p in re.split(rf"(?<=[{re.escape(sep)}])\s*", flat) if p.strip()])
    for parts in candidates:
        if len(parts) == need:
            return parts
    return None


def _model_boxes(project, model, crop):
    o = read_json(project.raw_path(model, crop["crop_id"]), None)
    if not isinstance(o, dict) or o.get("status") not in ("done", "needs_review"):
        return []
    x0, y0, x1, y1 = crop["box"]
    lines = [l for l in o.get("lines") or [] if l.get("box") and l.get("text")]
    if lines:
        return [_entry(l["text"], _rect(x0 + l["box"][0], y0 + l["box"][1], x0 + l["box"][2], y0 + l["box"][3]))
                for l in lines]
    text = " ".join(clean_lines(o.get("text", "")))
    return [_entry(text, _rect(x0, y0, x1, y1))] if text else []


def _final_texts(crops, slot_of, row) -> dict:
    """crop_id → text Final của một item (đã bỏ drop). Crop không có slot → không có khung."""
    out = {}
    by_slot = {}
    for c in sorted(crops, key=lambda c: (c["page"], crop_no(c))):
        s = slot_of.get(c["crop_id"])
        if s:
            by_slot.setdefault(s, []).append(c)
    for slot, cs in by_slot.items():
        if slot == "pending":                      # gộp phiên âm + dịch chưa tách: lấy cột chưa có vùng riêng
            cols = [k for k in ("phien_am", "viet") if k not in by_slot]
            raw_text = "\n".join(str(row.get(COL[k]) or "") for k in cols)
        else:
            raw_text = row.get(COL[slot])
        kind = "han" if slot == "han" else "viet"
        joiner = "" if kind == "han" else " "
        if len(cs) == 1:
            parts = [clean_lines(raw_text)]
        else:
            need = sum(int(c.get("n_lines") or 1) for c in cs)
            lines = _split_for_crops(raw_text, need)
            if lines is not None:
                parts, i = [], 0
                for c in cs:
                    n = int(c.get("n_lines") or 1)
                    parts.append(lines[i:i + n])
                    i += n
            else:
                actual = len(clean_lines(raw_text))
                print(f"CẢNH BÁO: mục {cs[0]['item_id']} ({slot}) có {actual} dòng/phần nhưng các crop cần {need} "
                      f"→ gom cả vào crop đầu, kiểm tra lại bằng PPOCRLabel")
                parts = [clean_lines(raw_text)] + [[] for _ in cs[1:]]
        for c, ls in zip(cs, parts):
            out[c["crop_id"]] = clean_cell(joiner.join(ls), kind)
    return out


def build_labels(project, review_rows: list) -> dict:
    """review_rows = read_review(project). Trả {thư mục: số khung}."""
    crops = project.crops()
    pages = sorted({c["page"] for c in crops})
    by_crop = {c["crop_id"]: c for c in crops}
    entries = {d: {p: [] for p in pages} for d in ALL_DIRS}
    rows = {r["item_id"]: r for r in review_rows if not str(r.get("drop") or "").strip()}
    final = {}
    for v in read_jsonl(project.out / "05_voted/voted.jsonl"):
        row = rows.get(v["item_id"])
        if row is not None:
            if v.get("slot_of") is None:
                raise RuntimeError("voted.jsonl cũ (thiếu slot_of) — hãy chạy lại NB3 (vote_section) rồi chạy tiếp.")
            slot_of = v["slot_of"]
            final.update(_final_texts([by_crop[i] for i in slot_of if i in by_crop], slot_of, row))
    for c in sorted(crops, key=lambda c: (c["page"], c["box"][1], c["box"][0])):
        for m, regions in ALL_MODELS.items():
            if c["region"] in regions:
                entries[MODEL_DIRS[m]][c["page"]] += _model_boxes(project, m, c)
        text = final.get(c["crop_id"])
        if text:
            x0, y0, x1, y1 = c["box"]
            entries[FINAL_DIR][c["page"]].append(_entry(text, _rect(x0, y0, x1, y1)))

    counts = {}
    for d in ALL_DIRS:
        out = project.out / "08_ppocrlabel" / d
        out.mkdir(parents=True, exist_ok=True)
        label = [f"{d}/{image_name(project.book_name, p)}\t{json.dumps(entries[d][p], ensure_ascii=False)}"
                 for p in pages]
        state = [f"{d}/{image_name(project.book_name, p)}\t1" for p in pages]
        for name, lines in (("Label.txt", label), ("fileState.txt", state)):
            tmp = out / (name + ".tmp")
            tmp.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8", newline="\n")
            tmp.replace(out / name)
        counts[d] = sum(len(v) for v in entries[d].values())
    print(f"PPOCRLabel: {len(pages)} trang → {project.out / '08_ppocrlabel'}")
    for d, n in counts.items():
        print(f"  {d:15} {n} khung")
    return counts
