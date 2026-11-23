import json

from conftest import add_crop, make_project
from hoanhphi_ocr.storage import read_json, write_json
from hoanhphi_ocr.text import strip_punct_han, strip_punct_qn
from hoanhphi_ocr.voting import coverage, vote_crop, vote_section

H3 = {"paddle_han": "昔樹今花", "senocr_zh": "昔樹今花", "qwen": "昔樹今化"}
V3 = {"qwen": "Hiển kỳ", "senocr_vi": "Hiển kỳ", "vietocr": "Hiển kỳ"}


def one(project, page, item, n, region, text, box=(0, 0, 40, 20), **kw):
    models = ["paddle_han", "senocr_zh", "qwen"] if region in ("han", "nom") else ["qwen", "senocr_vi", "vietocr"]
    if region == "unknown":
        models = ["paddle_han", "senocr_zh", "qwen", "senocr_vi", "vietocr"]
    return add_crop(project, page, item, n, region, {m: text for m in models}, box=box, **kw)


def test_medoid_picks_consensus(tmp_path):
    p = make_project(tmp_path)
    c = add_crop(p, 37, "p0037_i001", 1, "han", H3)
    v = vote_crop(p, c)
    assert v["voted"] == "昔樹今花"
    assert v["runner_up"]
    assert v["source"] in ("paddle_han", "senocr_zh")


def test_empty_vote_rejected(tmp_path):
    p = make_project(tmp_path)
    c = add_crop(p, 37, "p0037_i001", 1, "han", {**H3, "paddle_han": ""})
    v = vote_crop(p, c)
    assert "paddle_han_rejected" in v["flags"]
    assert v["voted"] == "昔樹今花"
    assert "empty" in v["hyps"]["paddle_han"]["flags"]


def test_failed_and_missing_not_votes_needs_review_flagged(tmp_path):
    p = make_project(tmp_path)
    c = add_crop(p, 37, "p0037_i001", 1, "han", H3)
    path = p.raw_path("qwen", c["crop_id"])
    o = read_json(path); o["status"] = "failed"; write_json(path, o)
    p.raw_path("senocr_zh", c["crop_id"]).unlink()
    v = vote_crop(p, c)
    assert v["voted"] == "昔樹今花" and "single_vote" in v["flags"]
    path = p.raw_path("paddle_han", c["crop_id"])
    o = read_json(path); o["status"] = "needs_review"; write_json(path, o)
    v = vote_crop(p, c)
    assert "needs_review_raw" in v["flags"]


def test_item_spanning_pages_joins_in_order(tmp_path):
    p = make_project(tmp_path)
    one(p, 38, "p0037_i009", 1, "viet", "Dịch nghĩa")
    one(p, 37, "p0037_i009", 19, "han", "昔樹今花")
    items = vote_section(p)
    assert len(items) == 1
    it = items[0]
    assert it["pages"] == [37, 38]
    assert it["han_voted"] == "昔樹今花" and it["viet_voted"] == "Dịch nghĩa"
    assert (p.out / "05_voted/voted.jsonl").exists()


def test_multi_crop_same_region_joined(tmp_path):
    p = make_project(tmp_path)
    one(p, 37, "p0037_i001", 2, "han", "乙乙")
    one(p, 37, "p0037_i001", 1, "han", "甲甲")
    it = vote_section(p)[0]
    assert it["han_voted"] == "甲甲\n乙乙"
    assert it["han_fallback"] == "甲甲\n乙乙"


def test_nom_reading_goes_to_phien_am(tmp_path):
    p = make_project(tmp_path, section_id="cau_doi_nom")
    one(p, 61, "p0061_i001", 1, "nom", "𠄩𠄩")
    one(p, 61, "p0061_i001", 2, "viet", "Hai hai")
    it = vote_section(p)[0]
    assert it["han_voted"] == "𠄩𠄩"
    assert it["phien_am_voted"] == "Hai hai" and it["viet_voted"] == ""
    assert it["profile"] == "nom"


def test_unknown_fills_missing_phien_am(tmp_path):
    p = make_project(tmp_path)
    one(p, 37, "p0037_i001", 1, "han", "昔樹今花", box=(0, 0, 40, 20))
    one(p, 37, "p0037_i001", 2, "unknown", "Hiển kỳ quang.", box=(0, 30, 40, 50))
    one(p, 37, "p0037_i001", 3, "viet", "Rạng rỡ", box=(0, 60, 40, 80))
    it = vote_section(p)[0]
    assert it["phien_am_voted"] == "Hiển kỳ quang."
    assert any("PHIÊN ÂM" in s for s in it["can_xem"])


def test_unknown_extra_not_filled(tmp_path):
    p = make_project(tmp_path)
    one(p, 37, "p0037_i001", 1, "han", "昔樹今花", box=(0, 0, 40, 20))
    one(p, 37, "p0037_i001", 2, "phien_am", "Hiển kỳ", box=(0, 30, 40, 50))
    one(p, 37, "p0037_i001", 3, "viet", "Rạng rỡ", box=(0, 60, 40, 80))
    one(p, 37, "p0037_i001", 4, "unknown", "48", box=(0, 90, 40, 100))
    it = vote_section(p)[0]
    assert "48" not in it["phien_am_voted"] + it["viet_voted"] + it["han_voted"]
    assert any('"48"' in s for s in it["can_xem"])


def test_pending_split_by_lines(tmp_path):
    p = make_project(tmp_path)
    one(p, 37, "p0037_i001", 1, "han", "昔樹今花")
    ty = [{"line_id": f"l{i}", "style": s} for i, s in enumerate(["italic", "italic", "upright"])]
    one(p, 37, "p0037_i001", 2, "quoc_ngu_pending", "Hiển kỳ\nquang minh\nRạng rỡ", n_lines=3, typography=ty)
    it = vote_section(p)[0]
    assert it["phien_am_voted"] == "Hiển kỳ quang minh" and it["viet_voted"] == "Rạng rỡ"
    assert any("đã tách theo dòng" in s for s in it["can_xem"])


def test_pending_unsplittable_goes_to_viet(tmp_path):
    p = make_project(tmp_path)
    ty = [{"line_id": "l0", "style": "uncertain"}, {"line_id": "l1", "style": "uncertain"}]
    one(p, 37, "p0037_i001", 1, "quoc_ngu_pending", "Hiển kỳ\nRạng rỡ", n_lines=2, typography=ty)
    it = vote_section(p)[0]
    assert it["phien_am_voted"] == "" and it["viet_voted"] == "Hiển kỳ\nRạng rỡ"
    assert any("chưa tách được" in s for s in it["can_xem"])


def test_coverage(tmp_path):
    p = make_project(tmp_path)
    c = add_crop(p, 37, "p0037_i001", 1, "han", {"paddle_han": "甲"})
    write_json(p.out / "04_ocr_raw/qwen/lạ.json", {})
    cov = coverage(p)
    assert cov["pages_done"] == 1 and "senocr_zh" in cov["missing_votes"]
    assert "paddle_han" not in cov["missing_votes"]
    assert cov["orphan_files"] == ["qwen/lạ.json"]
    assert (p.out / "05_voted/coverage_report.json").exists()


def test_strip_punct():
    assert strip_punct_han("昔樹，今花。□A") == "昔樹今花[MASK]"
    assert strip_punct_qn("Hiển kỳ,  quang. □ x") == "Hiển kỳ quang [MASK] x"


def test_unknown_cjk_fills_missing_han(tmp_path):
    p = make_project(tmp_path)
    one(p, 37, "p0037_i001", 1, "unknown", "顯其光", box=(0, 0, 40, 20))
    one(p, 37, "p0037_i001", 2, "phien_am", "Hiển kỳ quang", box=(0, 30, 40, 50))
    one(p, 37, "p0037_i001", 3, "viet", "Tỏ rõ", box=(0, 60, 40, 80))
    it = vote_section(p)[0]
    assert it["han_voted"] == "顯其光"
    assert any("HÁN" in s for s in it["can_xem"])


def test_empty_unknown_ignored(tmp_path):
    p = make_project(tmp_path)
    one(p, 37, "p0037_i001", 1, "han", "昔樹今花", box=(0, 0, 40, 20))
    one(p, 37, "p0037_i001", 2, "unknown", "", box=(0, 30, 40, 50))
    one(p, 37, "p0037_i001", 3, "unknown", "Hiển kỳ", box=(0, 40, 40, 55))
    one(p, 37, "p0037_i001", 4, "viet", "Tỏ rõ", box=(0, 60, 40, 80))
    it = vote_section(p)[0]
    assert it["phien_am_voted"] == "Hiển kỳ"
    assert len([s for s in it["can_xem"] if "đoán" in s]) == 1


def test_unknown_multiline_han_votes_agree(tmp_path):
    p = make_project(tmp_path)
    texts = {"paddle_han": "顯其\n光", "senocr_zh": "顯 其光", "qwen": "顯其光"}
    add_crop(p, 37, "p0037_i001", 1, "unknown", texts, n_lines=2, box=(0, 0, 40, 20))
    one(p, 37, "p0037_i001", 2, "phien_am", "Hiển kỳ quang", box=(0, 30, 40, 50))
    one(p, 37, "p0037_i001", 3, "viet", "Tỏ rõ", box=(0, 60, 40, 80))
    it = vote_section(p)[0]
    assert it["han_voted"] == "顯其光"
    assert "low_agreement" not in it["flags"]


def test_slot_of_recorded(tmp_path):
    p = make_project(tmp_path)
    one(p, 37, "p0037_i001", 1, "han", "昔樹今花", box=(0, 0, 40, 20))
    c = one(p, 37, "p0037_i001", 2, "unknown", "Hiển kỳ", box=(0, 30, 40, 50))
    one(p, 37, "p0037_i001", 3, "viet", "Hiển kỳ", box=(0, 60, 40, 80))
    item = vote_section(p)[0]
    assert item["slot_of"][c["crop_id"]] == "phien_am"
    assert sorted(item["slot_of"].values()) == ["han", "phien_am", "viet"]
