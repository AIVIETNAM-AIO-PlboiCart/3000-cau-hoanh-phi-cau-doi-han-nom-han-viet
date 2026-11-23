import pytest

from hoanhphi_ocr.layout import _split_latin, resolve_styles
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
