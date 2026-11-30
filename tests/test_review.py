import pytest
from openpyxl import load_workbook

from conftest import add_crop, make_project
from hoanhphi_ocr import review
from hoanhphi_ocr.review import COLS, read_review, write_review
from hoanhphi_ocr.voting import vote_section

H = {"paddle_han": "昔樹今花", "senocr_zh": "昔樹今花", "qwen": "昔樹今化"}
V = {"qwen": "Tích thụ", "senocr_vi": "Tích thụ", "vietocr": "Tích thụ"}


def setup(tmp_path):
    p = make_project(tmp_path)
    add_crop(p, 37, "p0037_i001", 1, "han", H)
    add_crop(p, 37, "p0037_i001", 2, "phien_am", V)
    add_crop(p, 37, "p0037_i002", 1, "han", H)
    return p, vote_section(p)


def edit(p, cells):
    path = p.out / "06_review/review.xlsx"
    wb = load_workbook(path)
    ws = wb["REVIEW"]
    col = {c.value: c.column for c in ws[1]}
    for (row, name), val in cells.items():
        ws.cell(row, col[name]).value = val
    wb.save(path)


def row_of(p, item):
    return next(r for r in read_review(p, include_dropped=True) if r["item_id"] == item)


def test_first_write_has_columns_and_images(tmp_path):
    p, voted = setup(tmp_path)
    res = write_review(p, voted)
    ws = load_workbook(p.out / "06_review/review.xlsx")["REVIEW"]
    assert [c.value for c in ws[1]] == COLS
    assert res["n_rows"] == 2
    r = row_of(p, "p0037_i001")
    assert r["han_voted"] == "昔樹今花" and r["han_final"] == "昔樹今花" and r["pa_vietocr"] == "Tích thụ"
    # openpyxl không nạp lại ảnh khi đọc; kiểm tra file zip
    import zipfile
    assert any(n.startswith("xl/media/") for n in zipfile.ZipFile(p.out / "06_review/review.xlsx").namelist())


def test_rewrite_keeps_manual_edits(tmp_path):
    p, voted = setup(tmp_path)
    write_review(p, voted)
    edit(p, {(2, "han_final"): "改過", (3, "drop"): "x"})
    res = write_review(p, voted)
    assert row_of(p, "p0037_i001")["han_final"] == "改過"
    assert row_of(p, "p0037_i002")["drop"] == "x"
    assert len(res["kept_edits"]) == 1 and res["n_drop"] == 1
    assert [r["item_id"] for r in read_review(p)] == ["p0037_i001"]


def test_rewrite_keeps_manual_edits_with_tool_columns(tmp_path):
    p, voted = setup(tmp_path)
    write_review(p, voted)
    edit(p, {(2, "han_final"): "改過", (2, "phien_am_final"): "sửa"})
    tool = {"p0037_i001": {"tinh_trang": "con_loi", "loi": "sai", "goi_y": "gợi ý"}}
    write_review(p, voted, tool=tool)
    r = row_of(p, "p0037_i001")
    assert r["han_final"] == "改過" and r["phien_am_final"] == "sửa"
    assert (r["tinh_trang_dich_am"], r["loi_dich_am"], r["goi_y_tool"]) == ("con_loi", "sai", "gợi ý")
    ws = load_workbook(p.out / "06_review/review.xlsx")["REVIEW"]
    col = {c.value: c.column for c in ws[1]}
    assert ws.cell(2, col["tinh_trang_dich_am"]).fill.fgColor.rgb.endswith("F4CCCC")


def _sheet(p):
    ws = load_workbook(p.out / "06_review/review.xlsx")["REVIEW"]
    return ws, {c.value: c.column_letter for c in ws[1]}


def test_nb3_flags_red_and_all_columns_visible(tmp_path):
    p, voted = setup(tmp_path)
    voted[0]["flags"] = ["low_agreement"]
    voted[1]["flags"] = []
    for v in voted[1]["votes"].values():
        for h in v["hyps"].values():
            h["flags"] = []
    write_review(p, voted)
    ws, L = _sheet(p)
    assert ws[f"{L['flags']}2"].fill.fgColor.rgb.endswith("F4CCCC")
    assert ws[f"{L['flags']}3"].fill.fill_type is None
    assert not any(ws.column_dimensions[L[c]].hidden for c in COLS)


def test_nb4_hides_reference_columns_and_reds_finals(tmp_path):
    p, voted = setup(tmp_path)
    write_review(p, voted)
    write_review(p, voted, tool={"p0037_i001": {"tinh_trang": "con_loi", "loi": "sai", "goi_y": ""},
                                 "p0037_i002": {"tinh_trang": "khop", "loi": "", "goi_y": ""}})
    ws, L = _sheet(p)
    hidden = {c for c in COLS if ws.column_dimensions[L[c]].hidden}
    assert hidden == set(review.HIDE_AFTER_TOOL)
    assert {"pages", "han_final", "phien_am_final", "viet_final", "img_han", "goi_y_tool", "drop"}.isdisjoint(hidden)
    for c in ("han_final", "phien_am_final", "tinh_trang_dich_am", "loi_dich_am"):
        assert ws[f"{L[c]}2"].fill.fgColor.rgb.endswith("F4CCCC"), c
    assert ws[f"{L['han_final']}3"].fill.fgColor.rgb.endswith("FFF2CC")
    # chạy lại NB3 sau NB4 → hiện lại đủ cột
    write_review(p, voted)
    ws, L = _sheet(p)
    assert not any(ws.column_dimensions[L[c]].hidden for c in COLS)


def test_tool_columns_kept_when_tool_none(tmp_path):
    p, voted = setup(tmp_path)
    write_review(p, voted, tool={"p0037_i001": {"tinh_trang": "con_loi", "loi": "sai", "goi_y": "g"}})
    write_review(p, voted)
    r = row_of(p, "p0037_i001")
    assert (r["tinh_trang_dich_am"], r["loi_dich_am"], r["goi_y_tool"]) == ("con_loi", "sai", "g")


def test_ghi_chu_sheet_preserved(tmp_path):
    p, voted = setup(tmp_path)
    write_review(p, voted)
    path = p.out / "06_review/review.xlsx"
    wb = load_workbook(path)
    ws = wb["GHI_CHU_BAN_DICH"]
    assert [c.value for c in ws[1]] == ["Tên tác phẩm", "Câu Hán", "Câu Việt", "Lỗi", "Đề xuất chỉnh sửa"]
    ws.append(["Sách", "昔樹", "Cây xưa", "lỗi", "sửa"])
    wb.save(path)
    write_review(p, voted)
    ws = load_workbook(path)["GHI_CHU_BAN_DICH"]
    assert [c.value for c in ws[2]] == ["Sách", "昔樹", "Cây xưa", "lỗi", "sửa"]


def test_nom_quoc_ngu_goes_to_phien_am(tmp_path):
    p = make_project(tmp_path, section_id="cau_doi_nom")
    add_crop(p, 61, "p0061_i001", 1, "nom", H)
    add_crop(p, 61, "p0061_i001", 2, "viet", V)
    write_review(p, vote_section(p))
    r = row_of(p, "p0061_i001")
    assert r["pa_qwen"] == "Tích thụ" and r["phien_am_final"] == "Tích thụ" and not r["viet_qwen"]


def test_locked_file_message(tmp_path, monkeypatch):
    p, voted = setup(tmp_path)
    write_review(p, voted)

    def boom(path):
        raise RuntimeError(f"Không ghi được {path} vì file đang mở trong Excel.")
    monkeypatch.setattr(review, "ensure_writable", boom)
    with pytest.raises(RuntimeError, match="đang mở trong Excel"):
        write_review(p, voted)


def test_unknown_phien_am_shown_in_phien_am_columns(tmp_path):
    p = make_project(tmp_path)
    add_crop(p, 37, "p0037_i001", 1, "han", H, box=(0, 0, 40, 20))
    add_crop(p, 37, "p0037_i001", 2, "unknown", {**H, **V}, box=(0, 30, 40, 50))
    add_crop(p, 37, "p0037_i001", 3, "viet", V, box=(0, 60, 40, 80))
    voted = vote_section(p)
    write_review(p, voted)
    r = row_of(p, "p0037_i001")
    assert r["pa_vietocr"] == "Tích thụ" and r["phien_am_final"]
    assert r["viet_vietocr"] == "Tích thụ" and r["viet_vietocr"].count("Tích") == 1


def test_spare_unknown_not_in_viet_columns(tmp_path):
    p = make_project(tmp_path)
    add_crop(p, 37, "p0037_i001", 1, "han", H, box=(0, 0, 40, 20))
    add_crop(p, 37, "p0037_i001", 2, "phien_am", V, box=(0, 30, 40, 50))
    add_crop(p, 37, "p0037_i001", 3, "viet", V, box=(0, 60, 40, 80))
    add_crop(p, 37, "p0037_i001", 4, "unknown", {**H, **V}, box=(0, 90, 40, 110))
    write_review(p, vote_section(p))
    r = row_of(p, "p0037_i001")
    assert r["viet_vietocr"] == "Tích thụ" and r["pa_vietocr"] == "Tích thụ"


def test_edit_equal_to_model_hyp_survives_two_regenerations(tmp_path):
    p, voted = setup(tmp_path)
    write_review(p, voted)
    edit(p, {(2, "han_final"): "昔樹今化"})
    write_review(p, voted)
    voted2 = [{**v, "han_voted": "X" + v["han_voted"]} for v in voted]
    write_review(p, voted2)
    write_review(p, voted2)
    assert row_of(p, "p0037_i001")["han_final"] == "昔樹今化"


def test_blanked_final_survives_regeneration(tmp_path):
    p, voted = setup(tmp_path)
    write_review(p, voted)
    edit(p, {(2, "phien_am_final"): None})
    write_review(p, voted)
    assert not row_of(p, "p0037_i001")["phien_am_final"]
    write_review(p, voted)
    assert not row_of(p, "p0037_i001")["phien_am_final"]


def test_stale_voted_without_slot_of_raises(tmp_path):
    p, voted = setup(tmp_path)
    stale = [{k: x for k, x in v.items() if k != "slot_of"} for v in voted]
    with pytest.raises(RuntimeError, match="slot_of"):
        write_review(p, stale)


def test_backups_kept_when_edits_lost(tmp_path, capsys):
    p, voted = setup(tmp_path)
    write_review(p, voted)
    d = p.out / "06_review"
    for i in range(4):
        (d / f"review.backup_2000-01-0{i + 1}_000000.xlsx").write_bytes(b"x")
    edit(p, {(3, "han_final"): "改過"})
    write_review(p, voted[:1])                      # mục i002 bị mất → lost
    assert len(list(d.glob("review.backup_*.xlsx"))) >= 5
    assert "giữ" in capsys.readouterr().out


def _couplet(tmp_path):
    p = make_project(tmp_path, sections={"cd": {"pages": [37, 58], "profile": "couplet"}})
    add_crop(p, 37, "p0037_i001", 1, "han", {m: "甲乙丙丁" for m in ("paddle_han", "senocr_zh", "qwen")})
    add_crop(p, 37, "p0037_i001", 2, "phien_am", {m: "Giáp ất; Bính đinh." for m in ("qwen", "senocr_vi", "vietocr")})
    return p, vote_section(p)


def test_couplet_han_split_not_counted_as_edit(tmp_path):
    p, voted = _couplet(tmp_path)
    assert write_review(p, voted)["n_han_split"] == 1
    assert row_of(p, "p0037_i001")["han_final"] == "甲乙\n丙丁"
    res = write_review(p, voted)                       # chạy lại: ổn định, không thành "sửa tay"
    assert res["kept_edits"] == [] and row_of(p, "p0037_i001")["han_final"] == "甲乙\n丙丁"


def test_couplet_han_split_keeps_manual_text(tmp_path):
    p, voted = _couplet(tmp_path)
    write_review(p, voted)
    edit(p, {(2, "han_final"): "甲乙丙戊"})             # sửa tay, gõ 1 dòng
    res = write_review(p, voted)
    assert row_of(p, "p0037_i001")["han_final"] == "甲乙\n丙戊"
    assert res["kept_edits"] == ["p0037_i001.han"]
    write_review(p, voted)
    assert row_of(p, "p0037_i001")["han_final"] == "甲乙\n丙戊"
