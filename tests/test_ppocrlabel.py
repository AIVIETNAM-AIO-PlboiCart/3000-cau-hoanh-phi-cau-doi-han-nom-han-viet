from hoanhphi_ocr.ppocrlabel import _split_for_crops


def test_split_for_crops_uses_semantic_delimiters_when_lines_are_joined():
    assert _split_for_crops("A; B; C", 3) == ["A", "B", "C"]
    assert _split_for_crops("A. B. C.", 3) == ["A.", "B.", "C."]


def test_split_for_crops_prefers_real_lines():
    assert _split_for_crops("A\nB\nC", 3) == ["A", "B", "C"]
