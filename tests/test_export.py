import pytest
from openpyxl import load_workbook

from conftest import make_project
from hoanhphi_ocr.export import build_pair_rows, build_rows, check_tsv_xlsx, split_han_by_phien_am, split_item, write_parallel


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


def test_tsv_has_page_column_and_equals_xlsx(tmp_path):
    p = make_project(tmp_path)
    review = [R("a", "甲\n乙", "a;\nb.", ""), R("b", "丙", "c", "d", pages="63, 64"), R("c", "", "x", "y"),
              R("d", "丁", drop="x")]
    rows, problems = build_rows(p, review)
    assert len(rows) == 3 and [q["issue"] for q in problems] == ["MISSING_HAN"]
    rep = write_parallel(p, rows, problems)
    d = p.out / "07_dong_hang"
    tsv = d / "Sach_test_hoanh_phi_parallel.tsv"
    lines = tsv.read_text(encoding="utf-8").splitlines()
    assert all(l.count("\t") == 3 for l in lines)
    assert [l.split("\t")[3] for l in lines] == ["62", "62", "63"]        # 2 vế cùng trang; "63, 64" → 63
    sheet = load_workbook(d / "Sach_test_hoanh_phi_parallel.xlsx")["DONG_HANG"]
    assert [c.value for c in sheet[1]] == ["Hán", "Phiên âm", "Dịch nghĩa", "Trang"]
    assert [r[3] for r in sheet.iter_rows(min_row=2, values_only=True)] == [62, 62, 63]
    assert rep["page_ok"] and rep["page_non_decreasing"]
    assert b"\r" not in tsv.read_bytes()
    assert rep["ok"] and rep["n_rows"] == 3 and rep["n_items"] == 2
    assert check_tsv_xlsx(tsv, d / "Sach_test_hoanh_phi_parallel.xlsx")["ok"]
    assert "THONG_KE" in load_workbook(d / "Sach_test_hoanh_phi_parallel.xlsx").sheetnames


def test_pair_export_keeps_one_row_per_review_item(tmp_path):
    p = make_project(tmp_path)
    review = [R("a", "甲乙\n丙丁", "a b; c d", "x; y"), R("b", "戊", "e", "f")]
    rows, problems = build_pair_rows(p, review)
    assert not problems and len(rows) == 2
    assert all(r["row_unit"] == "pair" for r in rows)
    rep = write_parallel(p, rows, problems)
    assert rep["row_unit"] == "pair" and rep["n_pairs"] == 2 and rep["n_rows"] == 2


def test_partial_mismatch_keeps_all_text():
    rows, flags = split_item(R("a", "甲乙\n丙丁", "a, b c", "x;\ny."))
    assert flags == ["split_mismatch"] and len(rows) == 1
    assert rows[0]["viet"] == "x; y."


def test_couplet_han_on_one_line_flagged():
    rows, flags = split_item(R("a", "甲乙丙丁", "a;\nb.", "x"), "couplet")
    assert flags == ["split_mismatch"] and len(rows) == 1
    assert split_item(R("a", "甲乙丙丁", "a; b.", "x"), "hoanh_phi")[1] == []


def test_content_contract_does_not_turn_extra_han_lines_into_extra_verses():
    rows, flags = split_item(R("a", "\u7532\n\u4e59\n\u4e19", "a\nb\nc", "x\ny\nz"), "couplet")
    assert flags == ["split_mismatch"] and len(rows) == 1
    assert rows[0]["han"] == "\u7532\u4e59\u4e19"


@pytest.mark.parametrize("han,pa,expected", [
    ("福照人間財大有神遍宇宙利同人", "Phúc chiếu nhân gian tài đại hữu; Thần biến vũ trụ lợi đồng nhân.",
     "福照人間財大有\n神遍宇宙利同人"),
    ("義秉中天萬古綱常昭武烈·德輝南極千秋翰墨煥文光",
     "Nghĩa bình trung thiên vạn cổ cương thường chiêu vũ liệt; Đức huy Nam cực thiên thu hàn mặc hoán văn quang.",
     "義秉中天萬古綱常昭武烈·\n德輝南極千秋翰墨煥文光"),            # dấu ngăn giữ ở cuối vế 1
    ("詩篇樂處風雲動 筆力停時造化閒", "Thi thiên lạc xứ phong vân động. Bút lực đình thời tạo hoá nhàn.",
     "詩篇樂處風雲動\n筆力停時造化閒"),                               # ngăn bằng dấu chấm
    ("寧為玉醉不作瓦全", "Ninh vi ngọc toái Bất tác ngoã toàn.", "寧為玉醉\n不作瓦全"),  # không dấu ngăn → chia đôi
    ("土豊恒大有人神澤益家人", "Thổ phong hằng đại hữu; Thần trạch ích gia nhân.", None),  # thừa chữ
    ("甲乙丙", "a b c", None),                                         # lẻ, không ngăn vế
    ("甲乙\n丙丁", "a; b", None),                                      # đã 2 dòng
    ("甲乙丙丁", "", None),
])
def test_split_han_by_phien_am(han, pa, expected):
    assert split_han_by_phien_am(han, pa) == expected
    if expected:
        assert expected.replace("\n", "") == han.replace(" ", "")


def test_one_line_han_split_in_export():
    rows, flags = split_item(R("a", "福照人間財大有神遍宇宙利同人",
                               "Phúc chiếu nhân gian tài đại hữu; Thần biến vũ trụ lợi đồng nhân.",
                               "Phúc chiếu nhân gian, tiền của càng lắm; Thần khắp vũ trụ, lợi ích mọi người."), "couplet")
    assert flags == [] and [r["han"] for r in rows] == ["福照人間財大有", "神遍宇宙利同人"]
    assert rows[1]["viet"].startswith("Thần khắp")
    # hoành phi không bị tách
    assert len(split_item(R("a", "甲乙丙丁", "a b; c d", "x"), "hoanh_phi")[0]) == 1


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


@pytest.mark.parametrize("pages,expected", [("431", 431), ("431, 432", 431), (62, 62), ("", None), (None, None)])
def test_first_page(pages, expected):
    from hoanhphi_ocr.export import first_page
    assert first_page(pages) == expected


def test_missing_page_fails_validation(tmp_path):
    p = make_project(tmp_path)
    rows, problems = build_rows(p, [R("a", "甲", "a", "x", pages="")])
    assert not write_parallel(p, rows, problems)["page_ok"]
