import json
import zipfile

from openpyxl import Workbook
from PIL import Image

from conftest import add_crop, make_project
from hoanhphi_ocr.ppocrlabel import FINAL_DIR, build_labels
from hoanhphi_ocr.storage import save_wb, write_json, write_jsonl
from hoanhphi_ocr.submit import build_submit_zip

IMG = "Sach_test.0037.jpg"


def _voted(project, item, crops, slot_of):
    return {"item_id": item, "section_id": project.section_id, "profile": project.section["profile"],
            "pages": sorted({c["page"] for c in crops}), "crops": {}, "slot_of": slot_of,
            "han_voted": "", "phien_am_voted": "", "viet_voted": "", "han_fallback": "",
            "flags": [], "can_xem": [], "votes": {}}


def _entries(project, d):
    line = (project.out / "08_ppocrlabel" / d / "Label.txt").read_text(encoding="utf-8").splitlines()[0]
    name, js = line.split("\t")
    return name, json.loads(js)


def _setup(project, review):
    h = add_crop(project, 37, "p0037_i001", 1, "han", {"paddle_han": "昔樹今花"}, box=(745, 472, 1128, 575))
    write_json(project.raw_path("paddle_han", h["crop_id"]), {
        "status": "done", "text": "昔樹今花", "lines": [{"box": [19, 17, 370, 87], "text": "昔樹今花"}]})
    v = add_crop(project, 37, "p0037_i001", 2, "viet", {"vietocr": "Cây xưa"}, box=(745, 600, 1128, 700))
    write_jsonl(project.out / "05_voted/voted.jsonl", [_voted(project, "p0037_i001", [h, v], {
        h["crop_id"]: "han", v["crop_id"]: "viet"})])
    (project.out / "06_review").mkdir(parents=True, exist_ok=True)
    return h, v


def test_label_line_boxes_offset_by_crop(tmp_path):
    p = make_project(tmp_path)
    h, v = _setup(p, None)
    counts = build_labels(p, [{"item_id": "p0037_i001", "han_final": "昔樹今花", "viet_final": "Cây xưa"}])
    name, ents = _entries(p, "PaddleOCRV5")
    assert name == f"PaddleOCRV5/{IMG}"
    assert ents[0]["points"][0] == [764, 489] and ents[0]["transcription"] == "昔樹今花"
    assert ents[0]["difficult"] is False
    assert counts["PaddleOCRV5"] == 1 and counts[FINAL_DIR] == 2
    assert (p.out / "08_ppocrlabel/PaddleOCRV5/fileState.txt").read_text(encoding="utf-8") == f"PaddleOCRV5/{IMG}\t1\n"
    _, fin = _entries(p, FINAL_DIR)
    assert fin[0]["points"] == [[745, 472], [1128, 472], [1128, 575], [745, 575]]


def test_final_split_across_crops(tmp_path, capsys):
    p = make_project(tmp_path)
    a = add_crop(p, 37, "p0037_i002", 1, "han", {}, n_lines=2, box=(10, 10, 50, 90))
    b = add_crop(p, 38, "p0037_i002", 2, "han", {}, n_lines=1, box=(10, 10, 50, 50))
    u = add_crop(p, 38, "p0037_i002", 3, "unknown", {}, n_lines=1, box=(60, 10, 90, 50))
    write_jsonl(p.out / "05_voted/voted.jsonl", [_voted(p, "p0037_i002", [a, b, u], {
        a["crop_id"]: "han", b["crop_id"]: "han", u["crop_id"]: None})])
    build_labels(p, [{"item_id": "p0037_i002", "han_final": "甲乙\n丙丁\n戊己"}])
    _, e37 = _entries(p, FINAL_DIR)
    assert [e["transcription"] for e in e37] == ["甲乙丙丁"]
    lab = (p.out / "08_ppocrlabel" / FINAL_DIR / "Label.txt").read_text(encoding="utf-8").splitlines()
    assert json.loads(lab[1].split("\t")[1])[0]["transcription"] == "戊己"   # unknown không có khung
    assert len(json.loads(lab[1].split("\t")[1])) == 1
    # tổng không khớp → cả vào crop đầu + cảnh báo
    build_labels(p, [{"item_id": "p0037_i002", "han_final": "甲乙\n丙丁"}])
    assert "CẢNH BÁO" in capsys.readouterr().out
    lab = (p.out / "08_ppocrlabel" / FINAL_DIR / "Label.txt").read_text(encoding="utf-8").splitlines()
    assert json.loads(lab[0].split("\t")[1])[0]["transcription"] == "甲乙丙丁"
    assert json.loads(lab[1].split("\t")[1]) == []


def test_dropped_item_has_no_final(tmp_path):
    p = make_project(tmp_path)
    _setup(p, None)
    counts = build_labels(p, [])
    assert counts[FINAL_DIR] == 0 and counts["PaddleOCRV5"] == 1


def test_zip_contents(tmp_path):
    p = make_project(tmp_path, book_name="Sach_3000_cau_hoanh_phi_cau_doi_Han_Nom")
    _setup(p, None)
    Image.new("RGB", (60, 80), "white").save(p.page_path(37))
    review = [{"item_id": "p0037_i001", "pages": "37", "han_final": "昔樹今花", "phien_am_final": "",
               "viet_final": "Cây xưa"}]
    wb = Workbook()
    wb.active.title = "REVIEW"
    save_wb(wb, p.out / "06_review/review.xlsx")
    build_labels(p, review)
    (p.out / "07_dong_hang").mkdir(exist_ok=True)
    (p.out / "07_dong_hang/a.tsv").write_text("x\ty\tz\n", encoding="utf-8")
    (p.out / "09_dich_am").mkdir(exist_ok=True)
    (p.out / "09_dich_am/ket_qua.json").write_text("{}", encoding="utf-8")
    zp = build_submit_zip(p, "Nguyen A", {"n_rows": 1, "ok": True},
                          {"pages_done": 1, "pages_total": 22, "missing_pages": "38-58", "complete_layout": False,
                           "missing_votes": {}})
    assert zp.name == "hoanh_phi_submit.zip"
    z = zipfile.ZipFile(zp)
    names = set(z.namelist())
    assert {"manifest.json", "review.xlsx", "08_ppocrlabel/PaddleOCRV5/Label.txt",
            "08_ppocrlabel/03_ocr_Final/fileState.txt",
            "images/Sach_3000_cau_hoanh_phi_cau_doi_Han_Nom.0037.jpg", "07_dong_hang/a.tsv"} <= names
    assert not any(n.startswith("09_dich_am") for n in names)
    m = json.loads(z.read("manifest.json"))
    assert m["schema_version"] == "hoanhphi-submit-v1" and m["owner"] == "Nguyen A"
    assert m["complete"] is False and m["n_rows"] == 1 and m["validation_ok"] is True
    assert m["pages_range"] == [37, 58] and m["n_dich_am_con_loi"] == 0


def test_nom_profile_final_mapping(tmp_path):
    secs = {"cau_doi_nom": {"pages": [61, 110], "profile": "nom"}}
    p = make_project(tmp_path, sections=secs)
    h = add_crop(p, 61, "p0061_i001", 1, "nom", {}, box=(10, 10, 50, 90))
    v = add_crop(p, 61, "p0061_i001", 2, "viet", {}, box=(60, 10, 100, 90))
    write_jsonl(p.out / "05_voted/voted.jsonl", [_voted(p, "p0061_i001", [h, v], {
        h["crop_id"]: "han", v["crop_id"]: "phien_am"})])
    build_labels(p, [{"item_id": "p0061_i001", "han_final": "甲乙", "phien_am_final": "Giáp ất",
                      "viet_final": "KHONG DUNG"}])
    ents = {e["points"][0][0]: e["transcription"]
            for e in json.loads((p.out / "08_ppocrlabel" / FINAL_DIR / "Label.txt").read_text(
                encoding="utf-8").splitlines()[0].split("\t")[1])}
    assert ents == {10: "甲乙", 60: "Giáp ất"}


def test_stale_voted_in_labels_raises(tmp_path):
    p = make_project(tmp_path)
    h, v = _setup(p, None)
    vt = {k: x for k, x in _voted(p, "p0037_i001", [h, v], {}).items() if k != "slot_of"}
    write_jsonl(p.out / "05_voted/voted.jsonl", [vt])
    import pytest
    with pytest.raises(RuntimeError, match="slot_of"):
        build_labels(p, [{"item_id": "p0037_i001", "han_final": "x"}])
