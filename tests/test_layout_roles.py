import pytest

from hoanhphi_ocr.layout import _mark_annotation_candidates, _split_latin, make_regions, resolve_styles
from hoanhphi_ocr.typography import classify_slant


def test_boundary_slope_is_upright():
    assert classify_slant(-0.07500000000000001, 0.016) == "upright"


def test_classify_slant_italic_and_uncertain():
    assert classify_slant(0.25, 0.1) == "italic"
    assert classify_slant(0.25, 0.01) == "uncertain"
    assert classify_slant(-0.2, 0.1) == "uncertain"


@pytest.mark.parametrize("styles,expected", [
    (["italic", "upright", "uncertain"], ["italic", "upright", "upright"]),
    (["uncertain", "italic", "upright"], ["italic", "italic", "upright"]),
    (["italic", "uncertain", "upright"], None),
    (["upright", "italic"], None),
    (["uncertain"], None),
])
def test_resolve_styles(styles, expected):
    assert resolve_styles(styles) == expected


def _line(i, style):
    return {"line_id": f"l{i}", "box": [0, i * 20, 100, i * 20 + 15], "typography": {"style": style}}


def test_split_latin_p0044_case():
    lines = [_line(0, "italic"), _line(1, "upright"), _line(2, "uncertain")]
    parts = _split_latin(lines, "hoanh_phi", "typography")
    assert [(p[0], len(p[1])) for p in parts] == [("phien_am", 1), ("viet", 2)]


def _layout_line(line_id, script, y, text, width=700, height=60):
    return {
        "line_id": line_id,
        "box": [0, y, width, y + height],
        "script": script,
        "text": text,
        "flags": [],
    }


def test_annotation_block_without_rule_is_marked_auxiliary():
    lines = [
        _layout_line("l001", "cjk", 1200, "雁塔風霜古", 700),
        _layout_line("l002", "cjk", 1280, "禪房花木深", 700),
        _layout_line("l003", "latin", 1380, "Nhan thap phong suong co;", 800),
        _layout_line("l004", "latin", 1510, "Ke Phat: Bai ke ve duc Phat.", 700),
        _layout_line("l005", "unknown", 1580, "-", 20, 8),
        _layout_line("l006", "latin", 1600, "Co thien: Lay dong noi cua Phat.", 800),
    ]

    _mark_annotation_candidates(lines, (2000, 2000))

    assert [line["line_id"] for line in lines if "annotation_candidate" in line["flags"]] == [
        "l004", "l005", "l006"
    ]


def test_wide_lower_annotation_without_colon_is_marked():
    lines = [
        _layout_line("l001", "cjk", 1200, "甲", 400),
        _layout_line("l002", "latin", 1300, "Phien am", 600),
        _layout_line("l003", "latin", 1450, "Tam co Ba vi thanh hien Trung Quoc thi cu dien", 1800),
    ]

    _mark_annotation_candidates(lines, (2000, 2000))

    assert "annotation_candidate" in lines[-1]["flags"]


def test_regular_translation_is_not_marked_without_annotation_signal():
    lines = [
        _layout_line("l001", "cjk", 1200, "甲", 400),
        _layout_line("l002", "latin", 1300, "Phien am", 600),
        _layout_line("l003", "latin", 1370, "Dich nghia binh thuong", 700),
    ]

    _mark_annotation_candidates(lines, (2000, 2000))

    assert not any("annotation_candidate" in line["flags"] for line in lines)


def test_make_regions_excludes_annotation_block_from_main_item():
    raw = []
    for line_id, script, y, text, style, width, height in [
        ("l001", "cjk", 1200, "雁塔風霜古", "uncertain", 700, 60),
        ("l002", "cjk", 1280, "禪房花木深", "uncertain", 700, 60),
        ("l003", "latin", 1380, "Nhan thap phong suong co;", "italic", 800, 60),
        ("l004", "latin", 1510, "Ke Phat: Bai ke ve duc Phat.", "upright", 700, 60),
        ("l005", "unknown", 1580, "-", "uncertain", 20, 8),
    ]:
        raw.append({
            "box": [0, y, width, y + height],
            "script": script,
            "text": text,
            "typography": {"style": style},
            "flags": [],
            "line_id": line_id,
        })

    _, regions, _, _, _ = make_regions(raw, (2000, 2000), "couplet", 250, role_policy="typography")

    auxiliary = next(region for region in regions if region.get("scope") == "auxiliary_candidate")
    main_line_ids = [line_id for region in regions if region.get("scope") != "auxiliary_candidate"
                     for line_id in region["line_ids"]]
    assert auxiliary["line_ids"] == ["l004", "l005"]
    assert main_line_ids == ["l001", "l002", "l003"]
