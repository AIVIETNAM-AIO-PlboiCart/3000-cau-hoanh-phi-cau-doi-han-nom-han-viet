"""Ước lượng độ nghiêng nét chữ từ bitmap; không cần metadata font PDF."""
from __future__ import annotations

import numpy as np
from PIL import Image

STYLE_VERSION = "stroke-slant-v1"


def classify_slant(slope,gain):
    """Làm tròn slope trước khi so để tránh lỗi số thực ở biên (-0.07500000000000001)."""
    slope=round(float(slope),3)
    if slope>=.10 and gain>=.035: return "italic"
    if abs(slope)<=.075: return "upright"
    return "uncertain"


def measure_slant(image):
    gray=image.convert("L")
    if gray.height<10 or gray.width<25:
        return {"style":"uncertain","reason":"too_small"}
    scale=min(48/gray.height,1600/gray.width)
    gray=gray.resize((max(1,round(gray.width*scale)),max(1,round(gray.height*scale))),Image.Resampling.LANCZOS)
    ink=np.asarray(gray)<150
    # Thân chữ: giảm ảnh hưởng dấu thanh, serif và đuôi chữ.
    a,b=round(.20*ink.shape[0]),round(.82*ink.shape[0])
    body=ink[a:b]
    if body.sum()<35 or body.shape[0]<8:
        return {"style":"uncertain","reason":"too_little_ink"}
    pad=round(body.shape[0]*.5)+2
    slopes=np.linspace(-.35,.35,29)
    scores=[]
    for slope in slopes:
        counts=np.zeros(body.shape[1]+2*pad,dtype=np.float64)
        for y,row in enumerate(body):
            shift=round(slope*(y-(body.shape[0]-1)/2))
            counts[pad+shift:pad+shift+len(row)]+=row
        scores.append(float(np.square(counts).sum()))
    best=int(np.argmax(scores)); slope=float(slopes[best])
    zero=scores[len(slopes)//2]
    gain=scores[best]/max(zero,1)-1
    style=classify_slant(slope,gain)
    return {"style":style,"slant":round(slope,3),"gain":round(gain,4),"version":STYLE_VERSION}


def annotate_styles(image,raw):
    for line in raw:
        if line.get("script")=="latin" and "footnote_candidate" not in line.get("flags",[]):
            line["typography"]=measure_slant(image.crop(tuple(line["box"])))
    return raw
