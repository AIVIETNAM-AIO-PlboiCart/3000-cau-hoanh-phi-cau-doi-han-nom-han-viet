from __future__ import annotations

from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw


def extract_page(pdf_path, page_no, target, dpi=300):
    """Ưu tiên single full-page image. Composite/rotated pages render để giữ bố cục."""
    import pymupdf
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    with pymupdf.open(pdf_path) as doc:
        if not 1 <= page_no <= len(doc):
            raise ValueError(f"Trang {page_no} nằm ngoài PDF ({len(doc)} trang)")
        page = doc[page_no - 1]
        images = page.get_images(full=True)
        method = "render"
        if len(images) == 1 and page.rotation == 0 and not page.get_text().strip():
            xref = images[0][0]
            rects = page.get_image_rects(xref, transform=True)
            if len(rects) == 1:
                rect, matrix = rects[0]
                coverage = (rect & page.rect).get_area() / max(page.rect.get_area(), 1)
                if coverage > .95 and matrix.a > 0 and matrix.d > 0 and abs(matrix.b) < .001 and abs(matrix.c) < .001:
                    pix = pymupdf.Pixmap(doc, xref)
                    if pix.colorspace is None or pix.colorspace.n != 3 or pix.alpha:
                        pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
                    Image.frombytes("RGB", (pix.width, pix.height), pix.samples).save(target)
                    method = "native_image"
        if method == "render":
            page.get_pixmap(dpi=dpi, alpha=False, colorspace=pymupdf.csRGB).save(target)
    with Image.open(target) as im:
        size = list(im.size)
    return {"method": method, "size": size, "render_dpi": dpi if method == "render" else None}


def runs(mask):
    padded = np.r_[False, np.asarray(mask, dtype=bool), False].astype(np.int8)
    changes = np.diff(padded)
    return list(zip(np.flatnonzero(changes == 1).tolist(), np.flatnonzero(changes == -1).tolist()))


def projection_lines(image):
    """Preview geometry only: không phân loại ngôn ngữ, không thay detector Paddle."""
    im = image.copy()
    scale = min(1., 1600 / max(im.size))
    if scale < 1:
        im = im.resize((round(im.width * scale), round(im.height * scale)))
    ink = np.asarray(im.convert("L")) < 155
    # Các khoảng hàng trắng nhỏ trong thân chữ không được tách thành nhiều dòng.
    active = ink.sum(axis=1) > max(3, im.width * .002)
    for a, b in runs(~active):
        if 0 < a and b < len(active) and b-a <= 2:
            active[a:b] = True
    result = []
    for a, b in runs(active):
        xs = np.flatnonzero(ink[a:b].sum(axis=0))
        if not len(xs) or b-a < 3 or xs[-1]-xs[0] < 6:
            continue
        result.append({"box": [int(xs[0]/scale), int(a/scale), int((xs[-1]+1)/scale), int(b/scale)],
                       "script": "unknown", "text": "", "score": None, "flags": ["geometry_only"]})
    return result


def footnote_rule(image):
    """Gợi ý đường kẻ chú thích cuối trang; chỉ gắn cờ, không xóa chữ."""
    gray=np.asarray(image.convert("L"))
    height,width=gray.shape
    for y in range(int(.65*height),int(.96*height)):
        row=gray[y]<100
        if row.sum()<.22*width: continue
        spans=runs(row)
        longest=max((b-a for a,b in spans),default=0)
        if longest>=.22*width and longest/max(int(row.sum()),1)>.8:
            return y
    return None


COLORS = {"han": "#157f3b", "nom": "#157f3b", "phien_am": "#a126b5", "viet": "#d76e00",
          "quoc_ngu_pending": "#dc7b00", "unknown": "#c72525"}


def draw_debug(image, lines, regions, dropped, target):
    im = image.copy().convert("RGB")
    scale = min(1., 1500 / im.width)
    im = im.resize((round(im.width*scale), round(im.height*scale)))
    draw = ImageDraw.Draw(im)
    def box(b): return tuple(round(v*scale) for v in b)
    for line in lines:
        draw.rectangle(box(line["box"]), outline="#aaaaaa", width=1)
    for line in dropped:
        draw.rectangle(box(line["box"]), outline="#777777", width=2)
    for r in regions:
        b = box(r["box"])
        color = COLORS.get(r["region"], "#c72525")
        draw.rectangle(b, outline=color, width=3)
        label = r["crop_id"]
        draw.rectangle((b[0], max(0,b[1]-13), min(im.width,b[0]+len(label)*7), b[1]), fill="white")
        draw.text((b[0]+2, max(0,b[1]-13)), label, fill=color)
    Path(target).parent.mkdir(parents=True, exist_ok=True)
    im.save(target)
