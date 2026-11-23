import json
import zipfile

from openpyxl import Workbook, load_workbook

from conftest import make_project
from hoanhphi_ocr.export import HEADER, check_tsv_xlsx
from hoanhphi_ocr.merge import merge_submissions, print_merge
from hoanhphi_ocr.ppocrlabel import ALL_DIRS, FINAL_DIR

BOOK = "Sach_test"


def _zip(inbox, section, rows, created="2026-11-23T10:00:00", ok=True, owner="A", name=None, pages=(37,)):
    wb = Workbook()
    ws = wb.active
    ws.title = "DONG_HANG"
    ws.append(HEADER)
    for r in rows:
        ws.append(list(r))
    tmp = inbox / "tmp.xlsx"
    wb.save(tmp)
    man = {"schema_version": "hoanhphi-submit-v1", "section_id": section, "book_name": BOOK, "owner": owner,
           "pages_range": [1, 2], "pages_total": 2, "pages_done": 2, "missing_pages": "", "complete": True,
           "n_rows": len(rows), "validation_ok": ok, "n_dich_am_con_loi": 0, "created": created}
    zp = inbox / (name or f"{section}_submit.zip")
    with zipfile.ZipFile(zp, "w") as z:
        z.writestr("manifest.json", json.dumps(man))
        z.writestr(f"07_dong_hang/{BOOK}_{section}_parallel.tsv",
                   "".join("\t".join(r) + "\n" for r in rows))
        z.write(tmp, f"07_dong_hang/{BOOK}_{section}_parallel.xlsx")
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
    assert (dest / "04_dong_hang" / f"{BOOK}_parallel.tsv").read_text(encoding="utf-8") == "新\t\t\n"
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


def test_owner_not_in_deliverable_but_in_phan_cong(tmp_path):
    p, inbox, dest = _setup(tmp_path)
    _zip(inbox, "hoanh_phi", [("甲", "", "")], owner="Nguyễn Văn A")
    _zip(inbox, "cau_doi_nom", [("丙", "c", "")], owner="", pages=(61,))
    rep = merge_submissions(tmp_path, inbox, dest)
    ws = load_workbook(dest / "04_dong_hang" / f"{BOOK}_parallel.xlsx")["THONG_KE"]
    cells = [c for r in ws.iter_rows(values_only=True) for c in r]
    assert "người làm" not in cells and "Nguyễn Văn A" not in cells
    tk = (dest / "05_bao_cao/thong_ke.json").read_text(encoding="utf-8")
    assert "Nguyễn Văn A" not in tk and '"owner"' not in tk
    pc = inbox / "phan_cong.xlsx"
    assert rep["phan_cong"] == str(pc)
    rows = list(load_workbook(pc).active.iter_rows(values_only=True))
    assert rows[0][:2] == ("phần", "người làm")
    assert ("hoanh_phi", "Nguyễn Văn A") in [r[:2] for r in rows]
    assert ("cau_doi_nom", "(chưa ghi tên)") in [r[:2] for r in rows]
