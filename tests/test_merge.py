import json
import zipfile

from openpyxl import Workbook, load_workbook

from conftest import make_project
from hoanhphi_ocr.export import HEADER, check_tsv_xlsx
from hoanhphi_ocr.merge import merge_submissions, print_merge
from hoanhphi_ocr.ppocrlabel import ALL_DIRS, FINAL_DIR

BOOK = "Sach_test"


def _zip(inbox, section, rows, created="2026-11-23T10:00:00", ok=True, name=None, pages=(37,),
         old=False, item_pages=None, row_unit=None):
    """rows: (Hán, PA, Dịch). Gói mới (old=False): TSV 4 cột, Trang = pages[0].
    Gói cũ (old=True): TSV 3 cột như NB5 trước khi có cột Trang. Cả hai đều có pairs_with_keys.jsonl;
    item_pages: cột pages của từng dòng trong jsonl (mặc định str(pages[0]))."""
    item_pages = item_pages or [str(pages[0])] * len(rows)
    full = [(*r, str(min(int(x) for x in p.split(",")))) for r, p in zip(rows, item_pages)]
    out = [r[:3] for r in full] if old else full
    wb = Workbook()
    ws = wb.active
    ws.title = "DONG_HANG"
    ws.append(HEADER[:3] if old else HEADER)
    for r in out:
        ws.append(list(r))
    tmp = inbox / "tmp.xlsx"
    wb.save(tmp)
    man = {"schema_version": "hoanhphi-submit-v1", "section_id": section, "book_name": BOOK,
           "pages_range": [1, 2], "pages_total": 2, "pages_done": 2, "missing_pages": "", "complete": True,
           "n_rows": len(rows), "validation_ok": ok, "n_dich_am_con_loi": 0, "created": created}
    if row_unit is not None:
        man["row_unit"] = row_unit
    zp = inbox / (name or f"{section}_submit.zip")
    with zipfile.ZipFile(zp, "w") as z:
        z.writestr("manifest.json", json.dumps(man))
        z.writestr(f"07_dong_hang/{BOOK}_{section}_parallel.tsv",
                   "".join("\t".join(r) + "\n" for r in out))
        z.write(tmp, f"07_dong_hang/{BOOK}_{section}_parallel.xlsx")
        z.writestr("07_dong_hang/pairs_with_keys.jsonl", "".join(
            json.dumps({"section_id": section, "item_id": f"i{n}", "ve": 1, "han": r[0], "phien_am": r[1],
                        "viet": r[2], "pages": p}, ensure_ascii=False) + "\n"
            for n, (r, p) in enumerate(zip(rows, item_pages))))
        for d in ALL_DIRS:
            lab = "".join(f"{d}/{BOOK}.{p:04d}.jpg\t[]\n" for p in pages)
            z.writestr(f"08_ppocrlabel/{d}/Label.txt", lab)
            z.writestr(f"08_ppocrlabel/{d}/fileState.txt", "".join(f"{d}/{BOOK}.{p:04d}.jpg\t1\n" for p in pages))
        for p in pages:
            z.writestr(f"images/{BOOK}.{p:04d}.jpg", b"jpg")
    tmp.unlink()
    return zp


def _setup(tmp_path):
    p = make_project(tmp_path)
    inbox = tmp_path / "team_inbox"
    inbox.mkdir()
    return p, inbox, tmp_path / BOOK


def test_merge_orders_by_config(tmp_path):
    p, inbox, dest = _setup(tmp_path)
    _zip(inbox, "cau_doi_nom", [("乙", "b", "")], pages=(61,))
    _zip(inbox, "hoanh_phi", [("甲", "a", "A")], pages=(37,))
    rep = merge_submissions(tmp_path, inbox, dest)
    lines = (dest / "04_dong_hang" / f"{BOOK}_parallel.tsv").read_text(encoding="utf-8").splitlines()
    assert [l.split("\t")[0] for l in lines] == ["甲", "乙"]
    lab = (dest / "02_ocr_tho/PaddleOCRV5/Label.txt").read_text(encoding="utf-8").splitlines()
    assert [l.split("\t")[0].split(".")[-2] for l in lab] == ["0037", "0061"]
    assert (dest / "02_ocr_tho/PaddleOCRV5" / f"{BOOK}.0037.jpg").exists()
    assert (dest / FINAL_DIR / f"{BOOK}.0061.jpg").exists()
    assert (dest / "01_nguon/book.pdf").exists()
    assert rep["n_rows"] == 2 and rep["ok"]
    clean = (dest / "05_bao_cao" / f"{BOOK}_dich_nghia_clean.txt").read_text(encoding="utf-8")
    assert clean == "A\n"                       # dòng dịch rỗng bị bỏ
    print_merge(rep)


def test_merge_picks_newer_zip(tmp_path, capsys):
    p, inbox, dest = _setup(tmp_path)
    _zip(inbox, "hoanh_phi", [("舊", "", "")], created="2026-11-23T09:00:00", name="hoanh_phi_submit.zip")
    _zip(inbox, "hoanh_phi", [("新", "", "")], created="2026-11-23T11:00:00", name="hoanh_phi_submit (1).zip")
    rep = merge_submissions(tmp_path, inbox, dest)
    assert (dest / "04_dong_hang" / f"{BOOK}_parallel.tsv").read_text(encoding="utf-8") == "新\t\t\t37\n"
    assert "CẢNH BÁO" in capsys.readouterr().out and rep["n_rows"] == 1


def test_merge_rejects_invalid(tmp_path):
    p, inbox, dest = _setup(tmp_path)
    _zip(inbox, "hoanh_phi", [("甲", "", "")], ok=False)
    _zip(inbox, "la_hoac", [("乙", "", "")])
    (inbox / "hong_submit.zip").write_bytes(b"not a zip")
    rep = merge_submissions(tmp_path, inbox, dest)
    assert rep["n_rows"] == 0 and len(rep["invalid_zips"]) == 3
    assert rep["sections"]["hoanh_phi"]["status"] == "chưa nộp"


def test_merged_tsv_equals_xlsx_three_cols(tmp_path):
    p, inbox, dest = _setup(tmp_path)
    _zip(inbox, "hoanh_phi", [("甲", "a", "A"), ("乙", "", "")], pages=(37,))
    _zip(inbox, "cau_doi_nom", [("丙", "c", "")], pages=(61,))
    merge_submissions(tmp_path, inbox, dest, n_members=4, min_rows_per_member=2000)
    tsv, xlsx = dest / "04_dong_hang" / f"{BOOK}_parallel.tsv", dest / "04_dong_hang" / f"{BOOK}_parallel.xlsx"
    res = check_tsv_xlsx(tsv, xlsx)
    assert res["ok"] and res["n_rows"] == 3
    wb = load_workbook(xlsx)
    stats = list(wb["THONG_KE"].iter_rows(values_only=True))
    assert stats[0][0] == "phần" and any(r[0] == "TỔNG" and r[2] == 3 for r in stats)
    assert any(r[2] == 8000 for r in stats)
    tk = json.loads((dest / "05_bao_cao/thong_ke.json").read_text(encoding="utf-8"))
    assert "SenOCR-Zh" in tk["ocr_models"]


def test_copy_images_final(tmp_path):
    p, inbox, dest = _setup(tmp_path)
    _zip(inbox, "hoanh_phi", [("甲", "", "")])
    merge_submissions(tmp_path, inbox, dest, copy_images="final")
    assert (dest / FINAL_DIR / f"{BOOK}.0037.jpg").exists()
    assert not (dest / "02_ocr_tho/PaddleOCRV5" / f"{BOOK}.0037.jpg").exists()


def test_merge_rejects_wrong_book_or_schema(tmp_path):
    p, inbox, dest = _setup(tmp_path)
    for sid, key, val in (("hoanh_phi", "book_name", "Sach_khac"), ("cau_doi_nom", "schema_version", "v0")):
        zp = _zip(inbox, sid, [("甲", "", "")])
        with zipfile.ZipFile(zp) as z:
            items = {n: z.read(n) for n in z.namelist()}
        man = json.loads(items["manifest.json"])
        man[key] = val
        items["manifest.json"] = json.dumps(man).encode()
        with zipfile.ZipFile(zp, "w") as z:
            for n, b in items.items():
                z.writestr(n, b)
    rep = merge_submissions(tmp_path, inbox, dest)
    assert rep["n_rows"] == 0 and len(rep["invalid_zips"]) == 2


def test_merge_skips_unsafe_member_names(tmp_path, capsys):
    p, inbox, dest = _setup(tmp_path)
    zp = _zip(inbox, "hoanh_phi", [("甲", "", "")])
    with zipfile.ZipFile(zp, "a") as z:
        z.writestr("images/../../evil.jpg", b"x")
        z.writestr("images/sub/x.jpg", b"x")
    rep = merge_submissions(tmp_path, inbox, dest)
    assert not (tmp_path / "evil.jpg").exists() and not (dest.parent / "evil.jpg").exists()
    assert rep["sections"]["hoanh_phi"]["n_images"] == 1
    assert capsys.readouterr().out.count("không an toàn") == 2


def test_merge_warns_on_row_count_mismatch(tmp_path, capsys):
    p, inbox, dest = _setup(tmp_path)
    zp = _zip(inbox, "hoanh_phi", [("甲", "", ""), ("乙", "", "")])
    with zipfile.ZipFile(zp) as z:
        items = {n: z.read(n) for n in z.namelist()}
    man = json.loads(items["manifest.json"])
    man["n_rows"] = 5
    items["manifest.json"] = json.dumps(man).encode()
    with zipfile.ZipFile(zp, "w") as z:
        for n, b in items.items():
            z.writestr(n, b)
    merge_submissions(tmp_path, inbox, dest)
    assert "CẢNH BÁO" in capsys.readouterr().out


def test_merge_warns_when_newer_zip_invalid_and_clears_nguon(tmp_path, capsys):
    p, inbox, dest = _setup(tmp_path)
    _zip(inbox, "hoanh_phi", [("舊", "", "")], created="2026-11-23T09:00:00", name="hoanh_phi_submit.zip")
    _zip(inbox, "hoanh_phi", [("新", "", "")], created="2026-11-23T11:00:00", ok=False,
         name="hoanh_phi_submit (1).zip")
    (dest / "01_nguon").mkdir(parents=True)
    (dest / "01_nguon/cu.txt").write_text("x")
    merge_submissions(tmp_path, inbox, dest)
    out = capsys.readouterr().out
    assert "bị loại" in out and "hoanh_phi_submit (1).zip" in out
    assert not (dest / "01_nguon/cu.txt").exists() and (dest / "01_nguon/book.pdf").exists()


def _merged(dest):
    d = dest / "04_dong_hang"
    tsv, xlsx = d / f"{BOOK}_parallel.tsv", d / f"{BOOK}_parallel.xlsx"
    lines = tsv.read_text(encoding="utf-8").splitlines()
    sheet = list(load_workbook(xlsx)["DONG_HANG"].iter_rows(values_only=True))
    return lines, sheet, check_tsv_xlsx(tsv, xlsx)


def test_new_zip_page_from_tsv(tmp_path):
    p, inbox, dest = _setup(tmp_path)
    _zip(inbox, "hoanh_phi", [("甲", "a", "A")], pages=(37,))
    _zip(inbox, "cau_doi_nom", [("乙", "b", ""), ("丙", "c", "")], pages=(61,))
    rep = merge_submissions(tmp_path, inbox, dest, page_source="tsv")
    lines, sheet, res = _merged(dest)
    assert [l.split("\t")[3] for l in lines] == ["37", "61", "61"]
    assert sheet[0] == ("Hán", "Phiên âm", "Dịch nghĩa", "Trang") and [r[3] for r in sheet[1:]] == [37, 61, 61]
    assert res["ok"] and res["page_ok"] and res["page_non_decreasing"] and rep["page_source"] == "tsv"


def test_old_zip_rejected_by_tsv_mode(tmp_path):
    p, inbox, dest = _setup(tmp_path)
    _zip(inbox, "hoanh_phi", [("甲", "a", "A")], old=True)
    rep = merge_submissions(tmp_path, inbox, dest, page_source="tsv")
    assert rep["n_rows"] == 0 and "chạy lại NB5" in rep["invalid_zips"][0][1]


def test_pair_mode_rejects_zip_without_pair_marker(tmp_path):
    p, inbox, dest = _setup(tmp_path)
    _zip(inbox, "hoanh_phi", [("甲", "a", "A")])
    rep = merge_submissions(tmp_path, inbox, dest, page_source="tsv", row_unit="pair")
    assert rep["n_rows"] == 0 and "row_unit" in rep["invalid_zips"][0][1]


def test_pair_mode_accepts_new_pair_zip(tmp_path):
    p, inbox, dest = _setup(tmp_path)
    _zip(inbox, "hoanh_phi", [("甲", "a", "A")], row_unit="pair")
    rep = merge_submissions(tmp_path, inbox, dest, page_source="tsv", row_unit="pair",
                            min_rows_per_member=1)
    assert rep["n_rows"] == 1 and rep["row_unit"] == "pair" and rep["target_rows"] == 4


def test_verse_mode_accepts_new_verse_zip(tmp_path):
    p, inbox, dest = _setup(tmp_path)
    _zip(inbox, "hoanh_phi", [("甲", "a", "A")], row_unit="verse")
    rep = merge_submissions(tmp_path, inbox, dest, page_source="tsv", row_unit="verse")
    assert rep["n_rows"] == 1 and rep["row_unit"] == "verse" and rep["target_rows"] is None
    assert "phan_cong" not in rep and not (inbox / "phan_cong.xlsx").exists()


def test_old_zip_page_from_keys(tmp_path):
    p, inbox, dest = _setup(tmp_path)
    _zip(inbox, "cau_doi_nom", [("甲乙", "a b;", "x;"), ("丙丁", "c d.", "y.")], pages=(61, 62), old=True,
         item_pages=["61, 62", "61, 62"])                       # mục trải 2 trang → trang đầu
    _zip(inbox, "hoanh_phi", [("戊", "e", "E")], pages=(37,))      # gói mới cũng gộp được bằng v01
    rep = merge_submissions(tmp_path, inbox, dest, page_source="keys")
    lines, sheet, res = _merged(dest)
    assert lines == ["戊\te\tE\t37", "甲乙\ta b;\tx;\t61", "丙丁\tc d.\ty.\t61"]
    assert [r[3] for r in sheet[1:]] == [37, 61, 61] and res["ok"] and rep["n_rows"] == 3


def test_keys_mismatch_rejected(tmp_path):
    p, inbox, dest = _setup(tmp_path)
    zp = _zip(inbox, "hoanh_phi", [("甲", "a", "A")], old=True)
    with zipfile.ZipFile(zp) as z:
        items = {n: z.read(n) for n in z.namelist()}
    items["07_dong_hang/pairs_with_keys.jsonl"] = items["07_dong_hang/pairs_with_keys.jsonl"].replace(
        "甲".encode(), "乙".encode())
    with zipfile.ZipFile(zp, "w") as z:
        for n, b in items.items():
            z.writestr(n, b)
    rep = merge_submissions(tmp_path, inbox, dest, page_source="keys")
    assert rep["n_rows"] == 0 and "không khớp" in rep["invalid_zips"][0][1]
