"""Fixture chung: project tạm với book_config.json giả và helper add_crop."""
import json
import sys
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from hoanhphi_ocr import Project  # noqa: E402
from hoanhphi_ocr.layout import LAYOUT_VERSION, crop_id_for  # noqa: E402
from hoanhphi_ocr.pipeline import ALL_MODELS, RAW_VERSION  # noqa: E402
from hoanhphi_ocr.storage import file_hash, read_json, write_json  # noqa: E402

DEFAULT_SECTIONS = {
    "hoanh_phi": {"pages": [37, 58], "profile": "hoanh_phi"},
    "cau_doi_nom": {"pages": [61, 110], "profile": "nom"},
}


@pytest.fixture
def tmp_root(tmp_path):
    return tmp_path


def write_config(root, sections=None, **extra):
    root = Path(root)
    (root / "book").mkdir(parents=True, exist_ok=True)
    (root / "book/book.pdf").write_bytes(b"%PDF-fake")
    config = {"schema_version": "1.0", "book_id": "hp_test", "book_name": "Sach_test",
              "pdf": "book/book.pdf", "output_root": "outputs/hp",
              "sections": sections or DEFAULT_SECTIONS, "excluded_pages": {},
              "render_dpi": 100, "detection_max_side": 1000, "crop_padding": 2,
              "han_rec_model": "PP-OCRv5_mobile_rec", "latin_role_policy": "typography"}
    config.update(extra)
    write_json(root / "book_config.json", config)
    return config


def make_project(tmp_path, sections=None, section_id=None, **extra):
    write_config(tmp_path, sections, **extra)
    section_id = section_id or next(iter(sections or DEFAULT_SECTIONS))
    return Project(tmp_path, section_id)


def add_crop(project, page, item_id, n, region, text_by_model=None, n_lines=1,
             box=(0, 0, 40, 20), typography=None):
    """Ghi layout trang + PNG crop + raw JSON mỗi model (status=done)."""
    crop_id = crop_id_for(item_id, page, n, region)
    rel = Path("03_crops") / (crop_id + ".png")
    (project.out / rel).parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (40, 20), "white").save(project.out / rel)
    crop_sha = file_hash(project.out / rel)
    crop = {"item_id": item_id, "region": region, "n_lines": n_lines, "crop_id": crop_id,
            "segment_id": crop_id, "book_id": project.config["book_id"],
            "section_id": project.section_id, "profile": project.section["profile"],
            "page": page, "box": list(box), "source_box": list(box), "crop_path": rel.as_posix(),
            "crop_sha256": crop_sha, "source_sha256": project.source_hash, "flags": [],
            "provisional": False}
    if typography is not None: crop["typography"] = typography
    path = project.layout_path(page)
    record = read_json(path, None) or {
        "schema_version": "1.0", "version": LAYOUT_VERSION, "page": page,
        "section_id": project.section_id, "profile": project.section["profile"],
        "detector": "paddle", "fingerprint": "fx", "spec": {"previous": {}, "override": {}},
        "image_meta": {"source_sha256": project.source_hash}, "lines": [], "dropped_lines": [],
        "crops": [], "flags": [], "state": {}}
    record["crops"] = [c for c in record["crops"] if c["crop_id"] != crop_id] + [crop]
    write_json(path, record)
    for model, text in (text_by_model or {}).items():
        lines = [{"text": t} for t in text.split("\n")] if model in ("paddle_han", "vietocr") else []
        write_json(project.raw_path(model, crop_id), {
            "schema_version": "1.0", "book_id": project.config["book_id"],
            "source_sha256": project.source_hash, "crop_id": crop_id, "segment_id": crop_id,
            "item_id": item_id, "page": page, "region": region, "crop_path": rel.as_posix(),
            "crop_sha256": crop_sha, "box": list(box), "model": model, "status": "done",
            "raw_version": RAW_VERSION, "flags": [], "text_raw": text, "text": text, "lines": lines})
    return crop
