"""Chuyển output phẳng cũ (một thư mục chung) sang thư mục theo phần."""
from __future__ import annotations

import shutil
from pathlib import Path

from .storage import read_json


def migrate_flat_output(root, config_file="book_config.json"):
    root=Path(root).resolve()
    config=read_json(root/config_file)
    if config is None: raise FileNotFoundError(root/config_file)
    flat=(root/config["output_root"]).resolve()
    if not flat.is_relative_to(root): raise ValueError("output_root phải nằm trong project")
    regions=flat/"02_layout/regions"
    if not regions.is_dir(): return {"section_id":None,"moved":[]}
    found={}
    for f in sorted(regions.glob("page_*.json")):
        found.setdefault(read_json(f,{}).get("section_id"),[]).append(f.name)
    if len(found)!=1:
        raise ValueError("Output phẳng chứa nhiều phần, không tự chuyển được: "
                         +"; ".join(f"{k}: {len(v)} trang" for k,v in found.items()))
    section_id=next(iter(found))
    if section_id not in config["sections"]: raise ValueError(f"Phần '{section_id}' không có trong {config_file}")
    target=flat/section_id
    skip=set(config["sections"])
    items=[p for p in sorted(flat.iterdir()) if p.name not in skip]
    for p in items:
        if (target/p.name).exists(): raise ValueError(f"Đã có {target/p.name}; không ghi đè")
    target.mkdir(exist_ok=True)
    moved=[]
    for p in items:
        shutil.move(str(p),str(target/p.name)); moved.append(p.name)
    return {"section_id":section_id,"moved":moved}
