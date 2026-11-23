from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path


def read_json(path, default=None):
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def write_json(path, obj):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, p)


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def file_hash(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for part in iter(lambda: f.read(1024 * 1024), b""):
            h.update(part)
    return h.hexdigest()


def write_jsonl(path, rows):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    os.replace(tmp, p)


def read_jsonl(path):
    p = Path(path)
    if not p.exists():
        return []
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def ensure_writable(path):
    """Báo lỗi rõ ràng nếu file đang bị Excel khóa (gọi TRƯỚC khi làm gì khác với file)."""
    p = Path(path)
    if not p.exists():
        return
    try:
        with p.open("r+b"):
            pass
    except PermissionError:
        raise RuntimeError(f"Không ghi được {p} vì file đang mở trong Excel. "
                           f"Hãy đóng file rồi chạy lại cell này.") from None


def save_wb(wb, path):
    try:
        wb.save(path)
    except PermissionError:
        raise RuntimeError(f"Không ghi được {path} vì file đang mở trong Excel. "
                           f"Hãy đóng file rồi chạy lại cell này.") from None
