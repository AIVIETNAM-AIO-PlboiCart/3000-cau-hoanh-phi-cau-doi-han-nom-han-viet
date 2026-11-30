"""06_review/review.xlsx: một dòng/mục. Chỉ *_final và drop là ô người dùng; file luôn được tạo lại
(openpyxl làm mất ảnh khi nạp) nên ô sửa tay được mang sang qua _autofill.json + backup 3 bản."""
from __future__ import annotations

import re
import shutil
import tempfile
import time
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Font, PatternFill
from PIL import Image

from .export import split_han_by_phien_am
from .storage import ensure_writable, read_json, save_wb, write_json

COLS = ["item_id", "pages", "img_han", "img_phien_am", "img_viet",
        "han_paddle", "han_senocr", "han_qwen", "han_voted", "han_final",
        "pa_qwen", "pa_senocr", "pa_vietocr", "phien_am_voted", "phien_am_final",
        "viet_qwen", "viet_senocr", "viet_vietocr", "viet_voted", "viet_final",
        "can_xem", "flags", "tinh_trang_dich_am", "loi_dich_am", "goi_y_tool", "drop"]
NOTE_SHEET = "GHI_CHU_BAN_DICH"
NOTE_COLS = ["Tên tác phẩm", "Câu Hán", "Câu Việt", "Lỗi", "Đề xuất chỉnh sửa"]
TOOL_COLS = ["tinh_trang_dich_am", "loi_dich_am", "goi_y_tool"]
# NB4 (có kết quả tool): ẩn cột tham khảo của bước OCR; chạy lại NB3 thì hiện lại. Ẩn, không xóa:
# is_edit() vẫn cần giá trị các cột model/*_voted để nhận ra ô sửa tay.
HIDE_AFTER_TOOL = ["han_paddle", "han_senocr", "han_qwen", "han_voted",
                   "pa_qwen", "pa_senocr", "pa_vietocr", "phien_am_voted",
                   "viet_qwen", "viet_senocr", "viet_vietocr", "viet_voted", "can_xem", "flags"]
WIDTHS = {"item_id": 16, "pages": 7, "img_han": 60, "img_phien_am": 60, "img_viet": 60, "can_xem": 36,
          "flags": 28, "tinh_trang_dich_am": 16, "loi_dich_am": 30, "goi_y_tool": 30, "drop": 6}
BACKUP_KEEP = 3
SIDES = ("han", "phien_am", "viet")
HAN_MODELS = ("paddle_han", "senocr_zh", "qwen")
LAT_MODELS = ("qwen", "senocr_vi", "vietocr")
_ws = lambda s: re.sub(r"\s+", "", str(s or ""))  # noqa: E731


def _path(project):
    return project.out / "06_review/review.xlsx"


def _load_rows(path, sheet="REVIEW"):
    wb = load_workbook(path)
    if sheet not in wb.sheetnames:
        return [], []
    ws = wb[sheet]
    hdr = [c.value for c in ws[1]]
    rows = [list(r) for r in ws.iter_rows(min_row=2, values_only=True) if any(v not in (None, "") for v in r)]
    return hdr, rows


def read_review(project, include_dropped=False) -> list:
    path = _path(project)
    if not path.exists():
        return []
    hdr, rows = _load_rows(path)
    rows = [dict(zip(hdr, r)) for r in rows if r and r[0]]
    if not include_dropped:
        rows = [r for r in rows if not str(r.get("drop") or "").strip()]
    return rows


def _stack(paths, dst, w=420):
    ims = []
    for p in paths:
        im = Image.open(p).convert("RGB")
        im.thumbnail((w, 2000))
        ims.append(im)
    out = Image.new("RGB", (max(i.width for i in ims), sum(i.height for i in ims)), "white")
    y = 0
    for im in ims:
        out.paste(im, (0, y))
        y += im.height
    out.save(dst)
    return out.size


def _slots(v):
    """crop_id theo khe han/phien_am/viet, đọc từ v["slot_of"] (voting ghi). pending → cả phiên âm và dịch;
    unknown thừa (None) → không khe nào."""
    out = {"han": [], "phien_am": [], "viet": []}
    if v.get("slot_of") is None:
        raise RuntimeError("voted.jsonl cũ (thiếu slot_of) — hãy chạy lại NB3 (vote_section) rồi chạy tiếp.")
    for cid, t in v["slot_of"].items():
        for s in ("phien_am", "viet") if t == "pending" else (t,) if t else ():
            out[s].append(cid)
    return out


def _join(v, ids, model):
    return "\n".join(t for t in (v["votes"][c]["hyps"].get(model, {}).get("text") for c in ids) if t)


def write_review(project, voted: list, tool: dict | None = None) -> dict:
    review = _path(project)
    autofill = project.out / "06_review/_autofill.json"
    ensure_writable(review)                        # Excel đang mở → báo ngay, trước khi backup
    review.parent.mkdir(parents=True, exist_ok=True)
    crops = {c["crop_id"]: c for c in project.crops()}

    kept, notes = {}, []
    if review.exists():
        for r in read_review(project, include_dropped=True):
            kept[r["item_id"]] = r
        _, notes = _load_rows(review, NOTE_SHEET)
    auto_prev = read_json(autofill, {}) if review.exists() else {}

    def is_edit(k, side):
        old = k.get(f"{side}_final")
        key = f"{k.get('item_id')}.{side}"
        if old is None or old == "":
            return bool(auto_prev.get(key))        # người dùng xóa trắng ô → vẫn là sửa tay (thành "")
        if key in auto_prev:
            return old != auto_prev[key]
        pre = {"han": ["han_paddle", "han_senocr", "han_qwen"], "phien_am": ["pa_qwen", "pa_senocr", "pa_vietocr"],
               "viet": ["viet_qwen", "viet_senocr", "viet_vietocr"]}[side]
        return _ws(old) not in {_ws(k.get(c)) for c in pre + [f"{side}_voted"] if k.get(c)}

    old_edits = [f"{i}.{s}" for i, k in kept.items() for s in SIDES if is_edit(k, s)]
    old_drops = [i for i, k in kept.items() if str(k.get("drop") or "").strip()]
    cur = {v["item_id"] for v in voted}
    lost = sorted(i for i in {x.rsplit(".", 1)[0] for x in old_edits} | set(old_drops) if i not in cur)
    backup = None
    if old_edits or old_drops:
        backup = review.parent / f"review.backup_{time.strftime('%Y-%m-%d_%H%M%S')}.xlsx"
        shutil.copy(review, backup)
        if not lost:
            for old in sorted(review.parent.glob("review.backup_*.xlsx"), key=lambda p: p.stat().st_mtime)[:-BACKUP_KEEP]:
                old.unlink()
    if lost:
        print(f"CẢNH BÁO: {len(lost)} mục đã sửa tay/drop không còn trong kết quả "
              f"(layout trang đó đã đổi?) → chỉ còn trong backup {backup.name if backup else ''}: {lost[:5]}")
        print("Các backup cũ được giữ nguyên (không xóa) vì có ô sửa tay bị mất.")

    wb = Workbook()
    ws = wb.active
    ws.title = "REVIEW"
    ws.append(COLS)
    yellow, red, orange = (PatternFill("solid", fgColor=c) for c in ("FFF2CC", "F4CCCC", "FCE5CD"))
    idx = {c: n + 1 for n, c in enumerate(COLS)}
    letter = lambda c: ws.cell(1, idx[c]).column_letter  # noqa: E731
    edited, auto_now, n_xem, n_split = [], {}, 0, 0
    tmpdir = tempfile.TemporaryDirectory(prefix="review_thumbs_")
    try:
        thumbs = Path(tmpdir.name)
        for i, v in enumerate(voted, start=2):
            k = kept.get(v["item_id"], {})
            sl = _slots(v)
            flags = list(v["flags"])
            for vote in v["votes"].values():
                flags += [f"{m}:{f}" for m, x in vote["hyps"].items() for f in x.get("flags", [])]
            flags = sorted(set(flags))
            finals = {}
            for side in SIDES:
                key = f"{v['item_id']}.{side}"
                if is_edit(k, side):
                    edited.append(key)
                    auto_now[key] = auto_prev.get(key, v[f"{side}_voted"])  # mốc cũ → nhận sửa tay ổn định
                    finals[side] = k[f"{side}_final"] or ""
                else:
                    auto_now[key] = v[f"{side}_voted"]
                    finals[side] = v[f"{side}_voted"]
            # Câu đối: Hán 1 dòng → xuống dòng giữa 2 vế theo số âm phiên âm. Ô chưa sửa tay: lưu bản
            # đã tách làm mốc tự điền (không bị tính là sửa tay); ô sửa tay: chỉ chèn xuống dòng.
            if (v.get("profile") or project.section.get("profile")) != "hoanh_phi":
                split = split_han_by_phien_am(finals["han"], finals["phien_am"])
                if split:
                    finals["han"] = split
                    n_split += 1
                    key = f"{v['item_id']}.han"
                    if key not in edited:
                        auto_now[key] = split
            if tool is None:
                tv = [k.get(c) for c in TOOL_COLS]
            else:
                t = tool.get(v["item_id"]) or {}
                tv = [t.get("tinh_trang"), t.get("loi"), t.get("goi_y")]
            row = [v["item_id"], ", ".join(str(p) for p in v["pages"]), "", "", "",
                   *(_join(v, sl["han"], m) for m in HAN_MODELS), v["han_voted"], finals["han"],
                   *(_join(v, sl["phien_am"], m) for m in LAT_MODELS), v["phien_am_voted"], finals["phien_am"],
                   *(_join(v, sl["viet"], m) for m in LAT_MODELS), v["viet_voted"], finals["viet"],
                   "\n".join(v["can_xem"]), ", ".join(flags), *tv, k.get("drop")]
            ws.append(row)
            hmax = 0
            for col, slot in (("img_han", "han"), ("img_phien_am", "phien_am"), ("img_viet", "viet")):
                paths = [project.out / crops[c]["crop_path"] for c in sl[slot] if c in crops]
                paths = [p for p in paths if p.exists()]
                if paths:
                    dst = thumbs / f"{v['item_id']}_{slot}.png"
                    hmax = max(hmax, _stack(paths, dst)[1])
                    ws.add_image(XLImage(str(dst)), f"{letter(col)}{i}")
            ws.row_dimensions[i].height = min(409, max(30, hmax * 0.75))
            for c in ws[i]:
                c.alignment = Alignment(wrap_text=True, vertical="top")
            for side in SIDES:
                ws.cell(i, idx[f"{side}_final"]).fill = yellow
            if v["can_xem"]:
                ws.cell(i, idx["can_xem"]).fill = orange
                n_xem += 1
            if flags:
                ws.cell(i, idx["flags"]).fill = red
            if str(tv[0] or "") == "con_loi":
                for c in ("tinh_trang_dich_am", "loi_dich_am", "han_final", "phien_am_final"):
                    ws.cell(i, idx[c]).fill = red
        for c in COLS:
            ws.column_dimensions[letter(c)].width = WIDTHS.get(c, 24)
            ws.column_dimensions[letter(c)].hidden = tool is not None and c in HIDE_AFTER_TOOL
        for c in ws[1]:
            c.font = Font(bold=True)
        ws.freeze_panes = "B2"
        wn = wb.create_sheet(NOTE_SHEET)
        wn.append(NOTE_COLS)
        for r in notes:
            wn.append(r)
        for c in wn[1]:
            c.font = Font(bold=True)
        for col in "ABCDE":
            wn.column_dimensions[col].width = 30
        save_wb(wb, review)
    finally:
        tmpdir.cleanup()
    write_json(autofill, auto_now)
    n_drop = sum(1 for v in voted if str(kept.get(v["item_id"], {}).get("drop") or "").strip())
    print(f"Đã ghi {review}: {len(voted)} dòng | giữ {len(edited)} ô sửa tay | {n_drop} dòng drop | "
          f"{n_xem} mục cần xem | tách 2 vế Hán: {n_split} ô")
    return {"n_rows": len(voted), "kept_edits": edited, "n_drop": n_drop, "n_can_xem": n_xem,
            "n_han_split": n_split,
            "lost": lost, "backup": backup}
