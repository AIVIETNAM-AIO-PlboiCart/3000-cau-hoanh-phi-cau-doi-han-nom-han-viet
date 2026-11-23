import pytest

from conftest import make_project
from hoanhphi_ocr import dich_am
from hoanhphi_ocr.dich_am import annotate, check_tool, tool_rows


def need_tool(root=None):
    from pathlib import Path
    miss = check_tool(root or Path(__file__).resolve().parent.parent)
    if miss:
        pytest.skip("; ".join(miss))


def row(item, han, pa, ve=1, viet=""):
    return {"item_id": item, "ve": ve, "han": han, "phien_am": pa, "viet": viet}


def run(tmp_path, rows, finals=None, voted=None, profile="hoanh_phi"):
    need_tool()
    p = make_project(tmp_path)
    p.root = dich_am.REPO_ROOT          # dùng tool + từ điển thật của repo
    finals = finals or [{"item_id": r["item_id"], "han_final": r["han"]} for r in rows]
    return annotate(p, rows, review_rows=finals, voted=voted or [])


def test_match_row_is_khop(tmp_path):
    res = run(tmp_path, [row("a", "遺訓在耳", "Di huấn tại nhĩ.")])
    assert res["a"]["tinh_trang"] == "khop" and res["a"]["loi"] == "" and res["a"]["goi_y"] == ""


def test_similarity_suggestion(tmp_path):
    res = run(tmp_path, [row("a", "和順一門添白福", "Hoà thuận nhất môn thiêm bách phúc")],
              finals=[{"item_id": "a", "han_final": "和順一門添白福。"}])
    assert res["a"]["goi_y"] == "和順一門添百福。"


def test_mismatch_message_vietnamese(tmp_path):
    res = run(tmp_path, [row("a", "遺訓在耳", "Di huấn tại xyz")])
    assert res["a"]["tinh_trang"] == "con_loi"
    assert "vế 1, chữ 4: 耳≠xyz" in res["a"]["loi"]


def test_missing_and_extra_messages(tmp_path):
    res = run(tmp_path, [row("a", "遺訓在", "Di huấn tại nhĩ"), row("b", "遺訓在耳", "Di huấn tại", ve=2)])
    assert 'vế 1: thiếu chữ cho "nhĩ"' in res["a"]["loi"]
    assert 'vế 2: thừa chữ "耳"' in res["b"]["loi"]


def test_fallback_only_when_same_length():
    voted = {"a": {"han_fallback": "遺訓在耳"}, "b": {"han_fallback": "遺訓在"}}
    out = tool_rows([row("a", "遺訓在耳", "Di huấn tại nhĩ"), row("b", "遺訓在耳", "Di huấn tại nhĩ")], voted)
    assert out[0]["Fallback"] == "遺訓在耳" and out[1]["Fallback"] == ""
    assert out[0]["ID"] == "a#1" and out[0]["HanNom"] == "遺訓在耳" and out[0]["DichAm"] == "Di huấn tại nhĩ"


def test_fallback_per_ve():
    voted = {"a": {"han_fallback": "遺訓\n在耳"}}
    out = tool_rows([row("a", "遺訓", "Di huấn"), row("a", "在耳", "tại nhĩ", ve=2)], voted)
    assert [o["Fallback"] for o in out] == ["遺訓", "在耳"]


def test_no_phien_am_is_bo_qua(tmp_path):
    assert tool_rows([row("a", "遺訓在耳", "")], {}) == []
    res = run(tmp_path, [row("a", "遺訓在耳", "")])
    assert res["a"]["tinh_trang"] == "bo_qua"


def test_nom_row_runs(tmp_path):
    res = run(tmp_path, [row("a", "民蹺黨全心", "Dân theo Đảng toàn tâm")])
    assert res["a"]["tinh_trang"] == "khop"


def test_two_ve_suggestion_keeps_newline(tmp_path):
    res = run(tmp_path, [row("a", "遺訓在耳", "Di huấn tại nhĩ", 1), row("a", "和順一門添白福", "Hoà thuận nhất môn thiêm bách phúc", 2)],
              finals=[{"item_id": "a", "han_final": "遺訓在耳；\n和順一門添白福。"}])
    assert res["a"]["goi_y"] == "遺訓在耳；\n和順一門添百福。"


def test_tool_rows_reads_crops_once(tmp_path):
    p = make_project(tmp_path)
    n = {"c": 0}
    orig = p.crops
    p.crops = lambda *a, **k: (n.__setitem__("c", n["c"] + 1), orig(*a, **k))[1]
    rows = [row(f"i{k}", "遺訓在耳", "Di huấn tại nhĩ") for k in range(5)]
    voted = {f"i{k}": {"item_id": f"i{k}", "crops": {"han": []}} for k in range(5)}
    tool_rows(rows, voted, p)
    assert n["c"] == 1
