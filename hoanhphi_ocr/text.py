"""Chuẩn hóa chữ cho voting, ô review và đầu vào tool dóng hàng."""
from __future__ import annotations

import re
import unicodedata

CJK = r"[㐀-䶿一-鿿豈-﫿\U00020000-\U0002FA1F]"
FW = str.maketrans({":": "：", ",": "，", ";": "；", "?": "？", "!": "！", "(": "（", ")": "）"})
_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_MASK = "[MASK]"
_RE_CJK = re.compile(CJK)


def fold(s) -> str:
    """Bỏ dấu + lowercase để regex chịu được lỗi rơi dấu của OCR."""
    s = unicodedata.normalize("NFD", s or "")
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return s.replace("đ", "d").replace("Đ", "D").lower().strip()


def clean_lines(text) -> list[str]:
    """Bỏ dòng trống và dòng lặp liên tiếp."""
    out = []
    for ln in (text or "").splitlines():
        ln = ln.strip()
        if ln and (not out or out[-1] != ln):
            out.append(ln)
    return out


def norm(text, kind) -> str:
    """Chuẩn hóa để so phiếu khi voting; kind là 'han' hoặc 'viet'."""
    t = unicodedata.normalize("NFC", text or "")
    if kind == "han":
        return re.sub(r"\s+", "", t).translate(FW)
    return re.sub(r"\s+", " ", t).strip()


def clean_cell(s, kind) -> str:
    """Chuẩn hóa 1 ô trước khi ghi TSV/XLSX: bỏ chỉ mục chú thích, tab/xuống dòng, ký tự điều khiển."""
    s = unicodedata.normalize("NFC", str(s or ""))
    s = _CTRL.sub("", s)
    s = re.sub(r"\[\d+\]|\(\d+\)|（\d+）", "", s)
    if kind == "han":
        s = re.sub(r"\s+", "", s).translate(FW)
    else:
        s = re.sub(r"\s+", " ", s).strip()
    return s


def strip_punct_han(s) -> str:
    """Giữ chữ CJK và [MASK]; □ thành [MASK]."""
    s = unicodedata.normalize("NFC", str(s or "")).replace("□", _MASK)
    parts = s.split(_MASK)
    return _MASK.join("".join(_RE_CJK.findall(p)) for p in parts)


def strip_punct_qn(s) -> str:
    """Bỏ dấu câu, gộp khoảng trắng; □ thành [MASK]."""
    s = unicodedata.normalize("NFC", str(s or "")).replace("□", _MASK)
    parts = [re.sub(r"[^\w\s]|_", " ", p) for p in s.split(_MASK)]
    return re.sub(r"\s+", " ", _MASK.join(parts)).strip()
