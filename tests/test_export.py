from openpyxl import load_workbook

from conftest import make_project
from hoanhphi_ocr.export import build_rows, check_tsv_xlsx, split_item, write_parallel


def R(item, han, pa="", vi="", **kw):
    return {"item_id": item, "pages": "62", "han_final": han, "phien_am_final": pa, "viet_final": vi, **kw}


def test_couplet_splits_two_ve():
    rows, flags = split_item(R("a", "和順一門添百福\n平安二字值千金",
                               "Hoà thuận nhất môn thiêm bách phúc;\nBình an nhị tự trị thiên kim.",
                               "Một nhà hoà thuận thêm trăm phúc;\nHai chữ bình an đáng ngàn vàng."))
    assert flags == [] and len(rows) == 2
    assert rows[0]["han"] == "和順一門添百福" and rows[0]["phien_am"].endswith("phúc;")
    assert rows[1]["viet"].startswith("Hai chữ")


def test_wrapped_translation_split_by_semicolon():
    vi = "Nhà hoà thuận thì\nthêm trăm phúc;\nHai chữ bình an\nđáng giá nghìn vàng."
    rows, flags = split_item(R("a", "和順一門添百福\n平安二字值千金", "A;\nB.", vi))
    assert flags == [] and len(rows) == 2
    assert rows[0]["viet"] == "Nhà hoà thuận thì thêm trăm phúc;"
    assert rows[1]["viet"] == "Hai chữ bình an đáng giá nghìn vàng."


def test_split_mismatch_keeps_single_row():
    rows, flags = split_item(R("a", "甲乙\n丙丁", "a, b c", "x y z"))
    assert flags == ["split_mismatch"] and len(rows) == 1
    assert rows[0]["han"] == "甲乙丙丁" and rows[0]["phien_am"] == "a, b c"


def test_hoanh_phi_single_row():
    rows, flags = split_item(R("a", "福 祿", "Phúc lộc", "Phúc và lộc; hết"))
    assert flags == [] and len(rows) == 1
    assert rows[0]["han"] == "福祿" and rows[0]["viet"] == "Phúc và lộc; hết"


def test_nom_row_has_empty_dich_nghia():
    rows, _ = split_item(R("a", "𠀧𠀨\n𠀩𠀪", "ba bốn;\nnăm sáu.", ""))
    assert len(rows) == 2 and all(r["viet"] == "" for r in rows)


def test_tsv_has_two_tabs_and_equals_xlsx(tmp_path):
    p = make_project(tmp_path)
    review = [R("a", "甲\n乙", "a;\nb.", ""), R("b", "丙", "c", "d"), R("c", "", "x", "y"),
              R("d", "丁", drop="x")]
    rows, problems = build_rows(p, review)
    assert len(rows) == 3 and [q["issue"] for q in problems] == ["MISSING_HAN"]
    rep = write_parallel(p, rows, problems)
    d = p.out / "07_dong_hang"
    tsv = d / "Sach_test_hoanh_phi_parallel.tsv"
    assert all(l.count("\t") == 2 for l in tsv.read_text(encoding="utf-8").splitlines())
    assert b"\r" not in tsv.read_bytes()
    assert rep["ok"] and rep["n_rows"] == 3 and rep["n_items"] == 2
    assert check_tsv_xlsx(tsv, d / "Sach_test_hoanh_phi_parallel.xlsx")["ok"]
    assert "THONG_KE" in load_workbook(d / "Sach_test_hoanh_phi_parallel.xlsx").sheetnames


def test_partial_mismatch_keeps_all_text():
    rows, flags = split_item(R("a", "甲乙\n丙丁", "a, b c", "x;\ny."))
    assert flags == ["split_mismatch"] and len(rows) == 1
    assert rows[0]["viet"] == "x; y."


def test_couplet_han_on_one_line_flagged():
    rows, flags = split_item(R("a", "甲乙丙丁", "a;\nb.", "x"), "couplet")
    assert flags == ["split_mismatch"] and len(rows) == 1
    assert split_item(R("a", "甲乙丙丁", "a; b.", "x"), "hoanh_phi")[1] == []


def test_empty_ve_after_clean_is_mismatch():
    rows, flags = split_item(R("a", "甲乙\n[1]", "a;\nb.", "x;\ny."))
    assert flags == ["split_mismatch"] and len(rows) == 1 and rows[0]["han"] == "甲乙"


def test_flagged_items_exclude_dropped(tmp_path):
    from hoanhphi_ocr.export import write_parallel
    from hoanhphi_ocr.storage import write_jsonl
    p = make_project(tmp_path)
    write_jsonl(p.out / "05_voted/voted.jsonl", [
        {"item_id": "a", "flags": ["x"], "can_xem": []}, {"item_id": "b", "flags": ["x"], "can_xem": []}])
    (p.out / "06_review").mkdir(parents=True, exist_ok=True)
    rep = write_parallel(p, [{"item_id": "a", "ve": 1, "han": "甲", "phien_am": "", "viet": "", "pages": "37"}], [],
                         dropped=["b"])
    assert rep["flagged_items"] == ["a"]
