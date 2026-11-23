# NB3–NB6 theo phần + kiểm tra dịch âm — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Tách output theo từng phần sách, sửa lỗi phân vai phiên âm/dịch, và thêm NB3 (voting+review), NB4 (dóng hàng 3 cột + tool thầy), NB5 (gói gửi nhóm trưởng), NB6 (nhóm trưởng gộp).

**Architecture:** Mở rộng package `hoanhphi_ocr/` bằng các module port từ `D:\NLP_ChauBanTrieuNguyen\hanviet` (chỉ đọc), đổi khóa từ `segment_id`+2 vùng sang `item_id`+3 vùng. `Project` gắn với một `section_id`, mọi output nằm ở `outputs/hoanh_phi_3000/<section_id>/`. `review.xlsx` là nơi duy nhất người sửa; NB4 tạo lại nó kèm kết quả tool.

**Tech Stack:** Python 3.10 — conda env `nlp310` (cho cả notebook lẫn test), openpyxl, rapidfuzz, pandas+numpy+PyYAML+XlsxWriter (tool thầy), pytest, nbformat-JSON viết tay.

**Spec:** `docs/superpowers/specs/2026-11-23-nb3-nb6-theo-phan-design.md`

## Global Constraints

- `book_name` = `Sach_3000_cau_hoanh_phi_cau_doi_Han_Nom`; KHÔNG đổi `book_id` (`hoanh_phi_3000`).
- Không ghi vào `D:\NLP_ChauBanTrieuNguyen*`.
- Không làm mất OCR đã có; mọi thay đổi layout phải chứng minh trên bản sao trước khi chạy dữ liệu thật.
- Đầu ra dóng hàng: TSV 3 cột (đúng 2 tab/dòng), XLSX sheet `DONG_HANG` tiêu đề `Hán`, `Phiên âm`, `Dịch nghĩa`; cột thiếu để trống, cột Hán không trống.
- Một dòng dóng hàng = một vế (một hàng chữ Hán-Nôm); chỉ tiêu = số dòng.
- Nôm: Quốc ngữ → cột Phiên âm; Dịch nghĩa trống.
- Kết quả tool thầy (`09_dich_am/`) không đóng vào zip gửi nhóm trưởng.
- Mọi ghi file nguyên tử; file Excel đang mở → báo lỗi tiếng Việt rõ ràng, không ghi đè.
- Thư mục dự án không phải git repo: không có bước commit.
- Văn bản hiển thị cho người dùng (print, cột `can_xem`, `loi_dich_am`) viết tiếng Việt.

## Review Focus

1. Chạy lại NB3/NB4 sau khi đã sửa tay → mọi ô `*_final` sửa tay và `drop` phải còn nguyên (kể cả khi NB4 tạo lại review.xlsx với cột tool). Test: `test_rewrite_keeps_manual_edits_with_tool_columns` (Task 4).
2. Tăng `LAYOUT_VERSION` → ảnh crop của các trang không đổi phải ra cùng sha256 để OCR cũ không bị đẩy vào `_stale`. Kiểm chứng: dry-run trên bản sao (Task 2, Step 6).
3. Mục nối trang (crop cùng `item_id` ở 2 trang) → text được nối đúng thứ tự trong review, và Final được chia lại đúng crop. Test: `test_item_spanning_pages_joins_in_order` (Task 3), `test_final_split_across_crops` (Task 7).
4. `;` thiếu/thừa hoặc OCR đọc `;` thành `,` → mục thành 1 dòng + cờ `split_mismatch`, không lệch vế. Test: `test_split_mismatch_keeps_single_row` (Task 5).
5. Phiếu Fallback khác độ dài so với `han_final` → không đưa vào tool (tool so theo vị trí). Test: `test_fallback_only_when_same_length` (Task 6).

---

## File Structure

| File | Trách nhiệm |
|---|---|
| `hoanhphi_ocr/pipeline.py` (sửa) | `Project(root, section_id, …)`; zip Kaggle theo phần |
| `hoanhphi_ocr/migrate.py` (mới) | Chuyển output phẳng cũ sang thư mục phần |
| `hoanhphi_ocr/typography.py`, `layout.py` (sửa) | Phân vai nghiêng/đứng có dung sai + suy theo dòng kề |
| `hoanhphi_ocr/storage.py` (sửa) | thêm `read_jsonl`, `ensure_writable`, `save_wb` |
| `hoanhphi_ocr/text.py` (mới) | chuẩn hóa chữ, `clean_cell`, bỏ dấu câu cho tool |
| `hoanhphi_ocr/voting.py` (mới) | lọc phiếu, medoid, gom theo item, xử lý unknown/pending |
| `hoanhphi_ocr/review.py` (mới) | ghi/đọc `review.xlsx`, giữ sửa tay |
| `hoanhphi_ocr/export.py` (mới) | tách vế, TSV/XLSX 3 cột, validation |
| `hoanhphi_ocr/dich_am.py` (mới) | chạy tool thầy, chú thích lỗi theo item |
| `hoanhphi_ocr/ppocrlabel.py`, `submit.py`, `merge.py` (mới) | Label/fileState, zip thành viên, gộp nhóm trưởng |
| `NB1_layout_local_raw_v01.ipynb` (sửa cell 5) | truyền `SECTION_ID` vào `Project` |
| `NB3_vote_review_v01.ipynb`, `NB4_dong_hang_dich_am_v01.ipynb`, `NB5_dong_goi_v01.ipynb`, `NB6_nhom_truong_v01.ipynb` (mới) | notebook |
| `tests/` (mới) | pytest, fixture project tạm |
| `README.md`, `requirements.txt`, `.gitignore`, `book_config.json` (sửa) | tài liệu, deps, config |

Môi trường: conda env `nlp310` của người dùng, Python `C:/Users/ACER/anaconda3/envs/nlp310/python.exe` (3.10.22; có openpyxl, rapidfuzz, pandas, PyYAML, paddleocr, vietocr, torch, PyMuPDF, jupyter; đã cài thêm XlsxWriter, pytest). Lệnh test: `C:/Users/ACER/anaconda3/envs/nlp310/python.exe -m pytest tests -q`. Không tạo `.venv`. Dùng `PYTHONIOENCODING=utf-8` khi in tiếng Việt từ shell.

Fixture chung `tests/conftest.py`: `make_project(tmp_path, sections=…)` tạo `book_config.json` (pdf = file byte giả `book.pdf`, `output_root="outputs/hp"`, `book_name`), trả `Project`; helper `add_crop(project, page, item_id, n, region, text_by_model, n_lines=1, box=…, typography=…)` ghi `02_layout/regions/page_XXXX.json`, PNG crop trắng nhỏ và raw JSON từng model (`status="done"`, `lines` cho paddle/vietocr).

---

### Task 1: Output theo phần + chuyển dữ liệu hoành phi

**Files:**
- Modify: `hoanhphi_ocr/pipeline.py` (`Project.__init__`, `prepare`, `make_kaggle_zip`), `book_config.json`, `NB1_layout_local_raw_v01.ipynb` cell 5
- Create: `hoanhphi_ocr/migrate.py`, `tests/conftest.py`, `tests/test_sections.py`

**Interfaces:**
- Produces: `Project(root, section_id: str, config_file="book_config.json", settings=None)` với `.section_id`, `.section` (dict cấu hình phần), `.out = root/output_root/section_id`, `.book_name` (config `book_name`, mặc định `book_id`). `prepare` báo lỗi khi trang ngoài phần của project. ZIP: `kaggle_upload/crops_<section_id>_pXXXX-YYYY.zip`, manifest thêm `"section_id"`.
- Produces: `migrate_flat_output(root, config_file="book_config.json") -> dict` — nếu `output_root/02_layout/regions` tồn tại (bố cục phẳng cũ): đọc mọi `section_id` trong regions; nếu đúng 1 phần → chuyển mọi mục con (trừ các thư mục trùng tên phần) vào `output_root/<section_id>/`; nhiều phần → `ValueError` liệt kê. Trả `{"section_id", "moved": [...]}`. Gọi lần hai là no-op.

- [ ] **Step 1: Tạo venv test và viết test thất bại** — `test_project_out_is_section_dir` (`p.out == root/"outputs/hp/hoanh_phi"`), `test_prepare_rejects_page_outside_section` (`pytest.raises(ValueError)`), `test_kaggle_zip_named_by_section` (tên bắt đầu `crops_hoanh_phi_p`), `test_migrate_moves_single_section` (bố cục phẳng giả → nằm dưới `hoanh_phi/`, chạy lại trả `moved == []`), `test_migrate_refuses_mixed_sections`.
- [ ] **Step 2: Chạy** `pytest tests/test_sections.py -q` → FAIL.
- [ ] **Step 3: Cài đặt** các interface trên; `book_config.json` thêm `"book_name": "Sach_3000_cau_hoanh_phi_cau_doi_Han_Nom"`; NB1 cell 5 đổi thành `Project(ROOT, SECTION_ID, settings=settings)` và in thư mục output phần. NB1 bỏ `SECTION_ID=None` khỏi markdown (bắt buộc). NB1 cell 2: bỏ kiểm tra bắt buộc kernel `.venv` (đang `raise RuntimeError`); thay bằng cảnh báo nếu `sys.version_info[:2]!=(3,10)`. Markdown cell 0/1 đổi hướng dẫn kernel sang conda `nlp310`.
- [ ] **Step 4: Chạy** test → PASS.
- [ ] **Step 5: Chuyển dữ liệu thật.** Ghi `report()` cũ ra file tạm (đếm `done` mỗi model: paddle_han 153, vietocr 302, senocr_zh 154, senocr_vi 303, qwen 449). Chạy `migrate_flat_output(ROOT)`. Chạy `report(Project(ROOT,"hoanh_phi"))` → số `done` mỗi model **khớp y hệt**, `missing_or_stale` = 0. Không khớp → dừng, chuyển ngược, báo người dùng.

### Task 2: Sửa phân vai phiên âm/dịch

**Files:**
- Modify: `hoanhphi_ocr/typography.py`, `hoanhphi_ocr/layout.py` (`_split_latin`, `LAYOUT_VERSION`)
- Test: `tests/test_layout_roles.py`

**Interfaces:**
- Produces: `classify_slant(slope: float, gain: float) -> str` trong `typography.py` (dùng trong `measure_slant`): làm tròn `slope` 3 chữ số trước khi so; `italic` nếu `slope>=0.10 and gain>=0.035`, `upright` nếu `abs(slope)<=0.075`, còn lại `uncertain`.
- Produces: `resolve_styles(styles: list[str]) -> list[str] | None` trong `layout.py`: `uncertain` sau một `upright` → `upright`; `uncertain` trước `italic` đầu tiên → `italic`; còn `uncertain` hoặc có `italic` sau `upright` → `None` (pending).
- `LAYOUT_VERSION = "interleaved-raw-v1.5-section-dirs"`.

- [ ] **Step 1: Test thất bại** — `test_boundary_slope_is_upright` (`classify_slant(-0.07500000000000001, 0.016) == "upright"`); `test_resolve_styles` tham số hóa:
  - `["italic","upright","uncertain"] → ["italic","upright","upright"]`
  - `["uncertain","italic","upright"] → ["italic","italic","upright"]`
  - `["italic","uncertain","upright"] → None`
  - `["upright","italic"] → None`
  - `["uncertain"] → None`

  Thêm `test_split_latin_p0044_case`: 3 dòng có style như trên → `[("phien_am",1 dòng),("viet",2 dòng)]`.
- [ ] **Step 2:** chạy → FAIL. **Step 3:** cài đặt. **Step 4:** chạy → PASS.
- [ ] **Step 5: Đo ảnh hưởng trên bản sao.** Chép `book_config.json` (pdf trỏ đường dẫn tuyệt đối tới PDF thật) và `outputs/hoanh_phi_3000/hoanh_phi/` vào `<scratchpad>/dryrun/`. Chạy `prepare(Project(dry,"hoanh_phi"), range(37,59))` (dùng dòng đã cache, không cần Paddle).
- [ ] **Step 6: Kiểm chứng** trên bản sao: liệt kê crop có `crop_id` hoặc `crop_sha256` khác trước. Kỳ vọng: chỉ trang 44, 16 crop (r005 tách thành `phien_am`+`viet`, r006–r019 đổi số). Nếu trang khác cũng đổi sha (PNG không tái lập) → dừng, báo người dùng, không chạy thật.
- [ ] **Step 7:** Chạy `prepare` trên dữ liệu thật; `report()` cho thấy chỉ các crop trang 44 thiếu phiếu. Ghi lại danh sách cho người dùng (họ tự chạy OCR local + ZIP Kaggle nhỏ trong môi trường có Paddle/GPU).

### Task 3: Text + voting theo item

**Files:**
- Create: `hoanhphi_ocr/text.py`, `hoanhphi_ocr/voting.py`, `tests/test_voting.py`
- Modify: `hoanhphi_ocr/storage.py` (thêm `read_jsonl(path)->list`, `ensure_writable(path)`, `save_wb(wb, path)` — port nguyên từ `hanviet/fileio.py`)

**Interfaces:**
- `text.py`: port `CJK`, `FW`, `fold`, `clean_lines`, `norm(text, kind)`, `clean_cell(s, kind)` từ `hanviet/text.py` với `kind ∈ {"han","viet"}` (bỏ regex riêng Châu bản); thêm `strip_punct_han(s)->str` (bỏ mọi ký tự không phải CJK và không phải `[MASK]`, đổi `□`→`[MASK]`), `strip_punct_qn(s)->str` (bỏ dấu câu, gộp khoảng trắng, `□`→`[MASK]`).
- `voting.py`:
  - `KIND = {"han":"han","nom":"han","phien_am":"viet","viet":"viet","quoc_ngu_pending":"viet","unknown":"viet"}`
  - `MODELS = {"han":["paddle_han","senocr_zh","qwen"],"viet":["qwen","senocr_vi","vietocr"]}`; unknown dùng cả 5 (thứ tự han rồi viet, bỏ trùng).
  - `vote_crop(project, crop) -> dict` gồm `crop_id, region, voted, agreement, source, runner_up, flags, hyps{model:{text,flags}}`. Cờ nặng `empty, foreign_script, hallucination` loại khỏi vote; nhẹ: `truncated_by_max_tokens`, `needs_review_raw` (raw `status!="done"`), `digit_in_han`. Medoid và `low_agreement<0.90` như Châu bản. `runner_up` = phiếu hợp lệ có tổng khoảng cách nhỏ thứ hai.
  - `vote_section(project) -> list[dict]` (một dict/item, theo thứ tự (trang, số r) của crop đầu), ghi `05_voted/voted.jsonl`. Trường: `item_id, section_id, profile, pages, crops{region:[crop_id…]}, han_voted, phien_am_voted, viet_voted, han_fallback, flags, can_xem[list[str]]`.
  - `coverage(project) -> dict` (trang đã/ chưa layout trong phần, thiếu phiếu theo model, file lạ) ghi `05_voted/coverage_report.json`; `print_coverage(cov)`.

  Luật gom (đúng spec 14b):
  - Nhiều crop cùng vùng → nối voted bằng `\n` theo (trang, r).
  - `nom` → `han_voted`; profile `nom`: vùng `viet` → `phien_am_voted`, `viet_voted=""`.
  - `quoc_ngu_pending`: nếu số dòng voted = `n_lines` crop và `resolve_styles` thành công → chia dòng nghiêng vào phiên âm, đứng vào dịch, `can_xem` "Phiên âm và dịch bị gộp, đã tách theo dòng → kiểm tra chỗ tách". Ngược lại → toàn bộ vào `viet_voted`, `can_xem` "Phiên âm và dịch bị gộp, chưa tách được → tách tay".
  - `unknown` khi item thiếu đúng vùng mà nó đứng thế chỗ theo thứ tự y (giữa han và viet → phiên âm; trước mọi vùng và item thiếu han → han) → điền, `can_xem` "Vùng chưa rõ loại đã được đoán là PHIÊN ÂM → kiểm tra lại ảnh" (hoặc HÁN). Ngược lại → không điền, `can_xem` `Có vùng thừa "<text≤20 ký tự>" (có thể là số trang/rác) → không cần làm gì nếu là rác`.
  - `han_fallback` = nối `runner_up` các crop Hán (chỉ khi mọi crop Hán có runner_up).

- [ ] **Step 1: Test thất bại**
  - `test_medoid_picks_consensus`: 3 phiếu "昔樹今花","昔樹今花","昔樹今化" → `voted=="昔樹今花"`, `runner_up` có giá trị.
  - `test_empty_vote_rejected`: phiếu rỗng bị loại, cờ `paddle_han_rejected`.
  - `test_item_spanning_pages_joins_in_order`: han ở p37 r019 và viet ở p38 r001 cùng item → một item, `pages==[37,38]`.
  - `test_nom_reading_goes_to_phien_am`.
  - `test_unknown_fills_missing_phien_am`: item `han, unknown("Hiển kỳ quang."), viet` → `phien_am_voted=="Hiển kỳ quang."` + `can_xem` chứa "PHIÊN ÂM".
  - `test_unknown_extra_not_filled`: item đủ 3 vùng + unknown "48" → không vào `_voted`, `can_xem` chứa `"48"`.
  - `test_pending_split_by_lines`.
- [ ] **Step 2:** FAIL. **Step 3:** cài đặt. **Step 4:** PASS.
- [ ] **Step 5:** Chạy `vote_section` trên dữ liệu thật hoành phi; in số item (kỳ vọng ≈151), số item có `can_xem`, và kiểm tra tay `p0052_i005`, `p0046_i007`, `p0055_i005`.

### Task 4: review.xlsx + NB3

**Files:**
- Create: `hoanhphi_ocr/review.py`, `NB3_vote_review_v01.ipynb`, `tests/test_review.py`

**Interfaces:**
- `COLS = ["item_id","pages","img_han","img_phien_am","img_viet", "han_paddle","han_senocr","han_qwen","han_voted","han_final", "pa_qwen","pa_senocr","pa_vietocr","phien_am_voted","phien_am_final", "viet_qwen","viet_senocr","viet_vietocr","viet_voted","viet_final", "can_xem","flags","tinh_trang_dich_am","loi_dich_am","goi_y_tool","drop"]`. Sheet `REVIEW`; sheet phụ `GHI_CHU_BAN_DICH` (cột: Tên tác phẩm, Câu Hán, Câu Việt, Lỗi, Đề xuất chỉnh sửa) được giữ nguyên nội dung qua các lần ghi.
- `write_review(project, voted: list, tool: dict | None = None) -> dict` — port logic `_autofill.json`/backup 3 bản của Châu bản; key ô sửa tay `"<item_id>.<han|phien_am|viet>"`; chỉ `*_final` và `drop` là ô người dùng (cột tool do NB luôn ghi mới). `tool[item_id] = {"tinh_trang","loi","goi_y"}`; `con_loi` → tô đỏ ô `tinh_trang_dich_am` + `loi_dich_am`. Nếu `tool is None` khi chạy lại → giữ nguyên giá trị 3 cột tool từ file cũ. Ảnh: mỗi vùng một thumbnail (nhiều crop → ghép dọc). `*_final` tô vàng, `can_xem` khác trống tô cam.
- `read_review(project, include_dropped=False) -> list[dict]`.
- In: "Đã ghi …: N dòng | giữ K ô sửa tay | D dòng drop | C mục cần xem".

- [ ] **Step 1: Test thất bại**
  - `test_rewrite_keeps_manual_edits`: ghi → sửa `han_final` bằng openpyxl → ghi lại → giá trị sửa còn.
  - `test_rewrite_keeps_manual_edits_with_tool_columns`: như trên, lần hai truyền `tool` → ô sửa còn, cột tool có giá trị.
  - `test_tool_columns_kept_when_tool_none`.
  - `test_ghi_chu_sheet_preserved`.
  - `test_locked_file_message`: monkeypatch `ensure_writable` raise → thông báo chứa "đang mở trong Excel".
- [ ] **Step 2:** FAIL. **Step 3:** cài đặt. **Step 4:** PASS.
- [ ] **Step 5: NB3** (cell): (0) tìm ROOT + kiểm tra kernel như NB1; (1) `SECTION_ID`; (2) `coverage` + in; (3) `vote_section`; (4) `write_review`; (5) markdown hướng dẫn sửa tay (chỉ sửa `*_final`/`drop`; câu đối: 2 vế trên 2 dòng trong `han_final`, giữ `;` giữa 2 vế ở phiên âm/dịch; lọc cột `can_xem`). Chạy NB3 thật cho hoành phi bằng `nlp310` (`jupyter nbconvert --to notebook --execute` ra scratchpad, hoặc gọi các hàm tương đương) → mở `review.xlsx` kiểm tra 5 mục ngẫu nhiên khớp ảnh.

### Task 5: Tách vế + xuất dóng hàng 3 cột

**Files:**
- Create: `hoanhphi_ocr/export.py`, `tests/test_export.py`

**Interfaces:**
- `split_item(row: dict) -> tuple[list[dict], list[str]]`: Hán = `clean_lines(han_final)` (n vế). Phiên âm/dịch: tách sau mỗi `;` (giữ `;` ở cuối phần), bỏ phần rỗng; nếu số phần ≠ n thì thử tách theo xuống dòng; vẫn ≠ n (và cột không trống) → 1 dòng duy nhất: Hán nối `""`, phiên âm/dịch nối khoảng trắng, cờ `split_mismatch`. Mỗi dòng `{"item_id","ve","han","phien_am","viet"}`; ô qua `clean_cell`.
- `build_rows(project, review_rows) -> tuple[list[dict], list[dict]]` — bỏ `drop`; item không có Hán → problem `MISSING_HAN`.
- `write_parallel(project, rows, problems) -> dict` — `07_dong_hang/<book_name>_<section_id>_parallel.{tsv,xlsx}`, `pairs_with_keys.jsonl`, `validation_report.json` với `n_rows, n_items, header_ok, every_line_two_tabs, no_empty_han, tsv_equals_xlsx, duplicates, problems, split_mismatch_items, flagged_items, ok` (`ok` = AND 4 kiểm tra định dạng). `THONG_KE`: phần, trang, số dòng, số mục, mục thiếu.
- `check_tsv_xlsx(tsv, xlsx) -> dict` (dùng lại ở NB6).

- [ ] **Step 1: Test thất bại**
  - `test_couplet_splits_two_ve`: han "和順一門添百福\n平安二字值千金", pa "Hoà thuận nhất môn thiêm bách phúc;\nBình an nhị tự trị thiên kim." → 2 dòng.
  - `test_wrapped_translation_split_by_semicolon` (dịch 3 dòng ví dụ trang 62).
  - `test_split_mismatch_keeps_single_row`.
  - `test_hoanh_phi_single_row`.
  - `test_nom_row_has_empty_dich_nghia`.
  - `test_tsv_has_two_tabs_and_equals_xlsx`.
- [ ] **Step 2:** FAIL. **Step 3:** cài đặt. **Step 4:** PASS.

### Task 6: Tool thầy + NB4

**Files:**
- Create: `hoanhphi_ocr/dich_am.py`, `NB4_dong_hang_dich_am_v01.ipynb`, `tests/test_dich_am.py`

**Interfaces:**
- `TOOL_DIR = root/"tools/SN-QN-alignment"`; `check_tool(root) -> list[str]` (thiếu `align_texts.py` / 2 file dict / pandas, yaml, xlsxwriter → câu tiếng Việt).
- `tool_rows(rows, voted_by_item) -> list[dict]` — chỉ dòng có `han` và `phien_am`; `ID=f"{item_id}#{ve}"`, `HanNom=strip_punct_han(han)`, `DichAm=strip_punct_qn(phien_am)`, `Fallback` = vế tương ứng của `han_fallback` sau `strip_punct_han` **chỉ khi cùng số token** với `HanNom`, ngược lại `""`; `Bbox` = khung dòng Paddle của vế (tọa độ trang) nếu số dòng Paddle = số vế, không thì box crop.
- `run_tool(project, rows) -> Path` — ghi `09_dich_am/input.csv` (utf-8-sig), `09_dich_am/config.yaml` (đường dẫn tuyệt đối; `damaged_tokens: ["[MASK]"]`), chạy `sys.executable align_texts.py config.yaml` trong `TOOL_DIR` (subprocess, lỗi → in stderr) → `_align.tsv/.xlsx/_color.xlsx`, `statistic.json` trong `09_dich_am/`.
- `annotate(project, rows) -> dict[item_id, dict]` — nạp `align_texts.py` bằng `importlib.util.spec_from_file_location`, dùng `load_translation_dict`, `load_similarity_dict`, `levenshtein_align` để có `alignment_info` từng vị trí. Mỗi item: `tinh_trang` ∈ `khop` / `con_loi` / `bo_qua` (không có dòng nào chạy tool); `loi` = các mục `vế {ve}, chữ {k}: {han}≠{âm}` / `vế {ve}: thiếu chữ cho "{âm}"` / `vế {ve}: thừa chữ "{han}"` nối `"; "` (vị trí `k` đếm theo chữ Hán, 1-based); `goi_y` = `han_final` với các chữ ở vị trí `ocr_fallback`/`similarity` thay bằng chữ tool chọn (giữ nguyên dấu câu và xuống dòng gốc), rỗng nếu không có thay thế. Ghi `09_dich_am/ket_qua.json` và trả về; in `"Lần trước N mục còn lệch, lần này M."` (N đọc từ `ket_qua.json` cũ).

- [ ] **Step 1: Test thất bại** (dùng tool thật + dict thật trong repo, bỏ qua bằng `pytest.skip` nếu `check_tool` báo thiếu)
  - `test_match_row_is_khop`: 遺訓在耳 / "Di huấn tại nhĩ." → `khop`.
  - `test_similarity_suggestion`: 和順一門添白福 / "Hoà thuận nhất môn thiêm bách phúc" → `goi_y=="和順一門添百福"` (nếu từ điển giống không chứa cặp 白/百 thì chọn một cặp thật tồn tại trong `SinoNom_Similar_Dic_v2.csv` và ghi chú lại).
  - `test_mismatch_message_vietnamese`: chuỗi `loi` có dạng `vế 1, chữ k: X≠y`.
  - `test_fallback_only_when_same_length`.
  - `test_no_phien_am_is_bo_qua`.
  - `test_nom_row_runs`: 民蹺黨全心 / "Dân theo Đảng toàn tâm" → `khop`.
- [ ] **Step 2:** FAIL. **Step 3:** cài đặt. **Step 4:** PASS.
- [ ] **Step 5: NB4** (cell): (1) `SECTION_ID` + `check_tool`; (2) `read_review` + `build_rows`; (3) `write_parallel` + in validation; (4) `run_tool` + `annotate`; (5) `write_review(project, voted, tool=…)` (đọc `voted.jsonl`) + in thống kê và hướng dẫn: lọc `tinh_trang_dich_am = con_loi`, so ảnh, tham khảo `goi_y_tool`, sửa `*_final`; đóng Excel rồi chạy lại từ cell 2. Chạy NB4 thật cho hoành phi và báo số mục `con_loi`.

### Task 7: PPOCRLabel + zip thành viên + NB5

**Files:**
- Create: `hoanhphi_ocr/ppocrlabel.py`, `hoanhphi_ocr/submit.py`, `NB5_dong_goi_v01.ipynb`, `tests/test_submit.py`

**Interfaces:**
- `MODEL_DIRS = {"paddle_han":"PaddleOCRV5","vietocr":"VietOCR","qwen":"Qwen2.5-VL-7B","senocr_zh":"SenOCR-Zh","senocr_vi":"SenOCR-Vi"}`, `FINAL_DIR="03_ocr_Final"`, `image_name(book_name, page) -> f"{book_name}.{page:04d}.jpg"`.
- `build_labels(project, review_rows) -> dict[dir, n_boxes]` — `08_ppocrlabel/<dir>/{Label.txt,fileState.txt}` theo định dạng Châu bản. Paddle/VietOCR: mỗi `lines[]` một khung = `box crop + line.box`; VLM: một khung bằng `box`. Final: text vùng lấy từ `*_final` tương ứng (nom profile: `han_final`→crop `nom`, `phien_am_final`→crop `viet`); item nhiều crop cùng vùng → chia `clean_lines` theo `n_lines` từng crop, tổng không khớp → cả vào crop đầu + in cảnh báo. Ô text qua `clean_cell`. Crop `unknown` không được điền → không có khung Final.
- `build_submit_zip(project, owner: str, report: dict, cov: dict) -> Path` — `<out>/<section_id>_submit.zip`: `manifest.json` (`schema_version="hoanhphi-submit-v1"`, `section_id, book_name, owner, pages_range, pages_total, pages_done, missing_pages, complete, n_rows, validation_ok, n_dich_am_con_loi, created`), `07_dong_hang/*`, `08_ppocrlabel/*`, `review.xlsx`, `images/<image_name>` (JPEG q85 từ `01_images`). Không chứa `09_dich_am`.

- [ ] **Step 1: Test thất bại**
  - `test_label_line_boxes_offset_by_crop`: crop box [745,472,…] + line [19,17,370,87] → điểm đầu `[764,489]`.
  - `test_final_split_across_crops`.
  - `test_zip_contents`: tên file trong zip ⊇ {manifest.json, review.xlsx, 08_ppocrlabel/PaddleOCRV5/Label.txt, 08_ppocrlabel/03_ocr_Final/fileState.txt, images/Sach_3000_cau_hoanh_phi_cau_doi_Han_Nom.0037.jpg}, không có tên nào bắt đầu `09_dich_am`.
- [ ] **Step 2:** FAIL. **Step 3:** cài đặt. **Step 4:** PASS.
- [ ] **Step 5: NB5** (cell): `SECTION_ID`, `OWNER`; coverage; `build_rows`+`write_parallel` (luôn xuất lại từ review mới nhất); `build_labels`; đọc `09_dich_am/ket_qua.json` nếu có để lấy số `con_loi` (cảnh báo nếu >0 hoặc chưa chạy NB4); `build_submit_zip`; in "→ Gửi file này cho nhóm trưởng". Chạy thật cho hoành phi, mở `Label.txt` vẽ khung lên 2 trang bằng PIL vào scratchpad để kiểm tra mắt.

### Task 8: Nhóm trưởng gộp + NB6

**Files:**
- Create: `hoanhphi_ocr/merge.py`, `NB6_nhom_truong_v01.ipynb`, `tests/test_merge.py`

**Interfaces:**
- `merge_submissions(root, inbox, dest, copy_images="all", n_members=4, min_rows_per_member=2000) -> dict` — port `hanviet/submit.merge_submissions`: thứ tự theo `book_config.json["sections"]`; bỏ zip `validation_ok` sai / phần lạ; 2 zip cùng phần → lấy `created` mới hơn. Dựng `dest/` (= `<book_name>`): `01_nguon/<pdf>`, `02_ocr_tho/<Model>/` + `03_ocr_Final/` (ảnh + Label + fileState), `04_dong_hang/<book_name>_parallel.{tsv,xlsx}` (3 cột, `THONG_KE`: phần | người làm | trang | số dòng | tình trạng, dòng TỔNG, dòng so với `n_members*min_rows_per_member`), `05_bao_cao/<book_name>_{han,phien_am,dich_nghia}_clean.txt` + `thong_ke.json` (gồm model OCR thật của dự án này).
- `print_merge(report)`.

- [ ] **Step 1: Test thất bại**
  - `test_merge_orders_by_config`: zip `cau_doi_nom` và `hoanh_phi` → hoành phi trước.
  - `test_merge_picks_newer_zip`.
  - `test_merge_rejects_invalid`.
  - `test_merged_tsv_equals_xlsx_three_cols`.
- [ ] **Step 2:** FAIL. **Step 3:** cài đặt. **Step 4:** PASS.
- [ ] **Step 5: NB6** (cell): `INBOX = ROOT/"team_inbox"`, `DEST = ROOT/book_name`, `N_MEMBERS`, `COPY_IMAGES`; gọi merge; in bảng. Chạy thử với zip hoành phi từ Task 7.

### Task 9: Tài liệu và môi trường

**Files:**
- Modify: `README.md`, `requirements.txt`, `.gitignore`, `hoanhphi_ocr/__init__.py`

- [ ] **Step 1:** `requirements.txt` thêm `openpyxl`, `rapidfuzz`, `XlsxWriter` (ghim phiên bản đã dùng trong venv test). `.gitignore` thêm `team_inbox/`, `Sach_3000_cau_hoanh_phi_cau_doi_Han_Nom/`, `tools/SN-QN-alignment/dict/`, `tools/SN-QN-alignment/dict.zip`. `__init__.py` export hàm NB3–NB6.
- [ ] **Step 2: README** viết lại: sơ đồ NB1→NB6; môi trường = conda env `nlp310` (Python 3.10): lệnh tạo cho máy mới (`conda create -n nlp310 python=3.10`, `pip install -r requirements.txt`, đăng ký kernel), bỏ toàn bộ hướng dẫn `.venv`; chia việc theo phần, cây thư mục `outputs/hoanh_phi_3000/<phần>/`; NB1 (`SECTION_ID` bắt buộc); NB2; NB3 + quy tắc sửa `review.xlsx` (bảng cột, `can_xem`, 2 vế = 2 dòng, `;`); NB4 + vòng sửa theo tool (ví dụ 4 dòng đã thống nhất); NB5 (`OWNER`); NB6; tool thầy (vị trí repo + dict); việc cần làm ngay cho hoành phi: chạy lại OCR 16 crop trang 44 (NB1 cell OCR + ZIP Kaggle + NB2 + import).
- [ ] **Step 3: Kiểm chứng cuối:** `pytest tests -q` toàn bộ PASS; chạy NB3→NB6 trên hoành phi bằng `nlp310` không lỗi; `validation_report.ok == true`.

---

## Self-review notes
- Spec §6 → Task 1; §7 → Task 1; §8 → Task 2; §9/14b → Task 3–4; §10 → Task 5–6; §11 → Task 7; §12 → Task 8; §13 → Task 9; §14 kiểm chứng → các Step cuối mỗi task.
- `openpyxl` không giữ ảnh khi load/save → NB4 luôn tạo lại review qua `write_review(…, tool=…)`, không sửa tại chỗ (Task 4/6).
