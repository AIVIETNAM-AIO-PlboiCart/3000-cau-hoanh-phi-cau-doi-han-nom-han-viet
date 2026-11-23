import pytest

from conftest import add_crop, make_project, write_config
from hoanhphi_ocr import Project, make_kaggle_zip, prepare
from hoanhphi_ocr.migrate import migrate_flat_output
from hoanhphi_ocr.storage import write_json


def test_project_out_is_section_dir(tmp_path):
    p = make_project(tmp_path)
    assert p.section_id == "hoanh_phi" and p.section["pages"] == [37, 58]
    assert p.out == (tmp_path / "outputs/hp/hoanh_phi").resolve()
    assert p.book_name == "Sach_test"
    assert (p.out / "03_crops").is_dir()


def test_unknown_section_rejected(tmp_path):
    write_config(tmp_path)
    with pytest.raises(ValueError):
        Project(tmp_path, "khong_co")


def test_prepare_rejects_page_outside_section(tmp_path):
    p = make_project(tmp_path)
    with pytest.raises(ValueError):
        prepare(p, [61], detector="geometry")


def test_kaggle_zip_named_by_section(tmp_path):
    p = make_project(tmp_path)
    add_crop(p, 37, "p0037_i001", 1, "han", {})
    zip_path = make_kaggle_zip(p)
    assert zip_path.name.startswith("crops_hoanh_phi_p")
    assert zip_path.parent == p.out / "kaggle_upload"
    import json, zipfile
    with zipfile.ZipFile(zip_path) as z:
        assert json.loads(z.read("manifest.json"))["section_id"] == "hoanh_phi"


def _flat(root, *section_ids):
    flat = root / "outputs/hp"
    for i, s in enumerate(section_ids):
        write_json(flat / f"02_layout/regions/page_{37+i:04d}.json", {"section_id": s, "crops": []})
    (flat / "03_crops").mkdir(parents=True, exist_ok=True)
    (flat / "03_crops/a.png").write_bytes(b"x")
    (flat / "reports").mkdir(exist_ok=True)
    return flat


def test_migrate_moves_single_section(tmp_path):
    write_config(tmp_path)
    flat = _flat(tmp_path, "hoanh_phi", "hoanh_phi")
    r = migrate_flat_output(tmp_path)
    assert r["section_id"] == "hoanh_phi" and r["moved"]
    assert (flat / "hoanh_phi/03_crops/a.png").is_file()
    assert (flat / "hoanh_phi/02_layout/regions/page_0037.json").is_file()
    assert not (flat / "03_crops").exists()
    assert migrate_flat_output(tmp_path)["moved"] == []


def test_migrate_refuses_mixed_sections(tmp_path):
    write_config(tmp_path)
    flat = _flat(tmp_path, "hoanh_phi", "cau_doi_nom")
    with pytest.raises(ValueError):
        migrate_flat_output(tmp_path)
    assert (flat / "03_crops/a.png").is_file()
