# TÓM TẮT DỰ ÁN: Dóng hàng Hán–Việt, sách *Châu bản triều Nguyễn*

> Tài liệu bàn giao (23/11/2026) để mở một folder mới xử lý **sách khác**.
> Folder gốc là `D:\NLP_MidTerm_Project`.
> Mỗi phần đánh dấu một trong hai nhãn:
> - 🟢 **DÙNG LẠI ĐƯỢC**: cách làm hoặc code chung cho sách nào cũng dùng được.
> - 🔴 **RIÊNG SÁCH NÀY**: phụ thuộc bố cục của Châu bản, sang sách khác phải làm lại.

---

## 1. Yêu cầu đồ án (🟢 áp dụng cho mọi sách)

- **Tài liệu chi phối: `Guideline_v02.md`** (thầy đưa). Nhóm đã quyết định **giữ đúng định dạng của Guideline_v02**, không theo bản PDF v1.1. Bản v1.1 yêu cầu thư mục `ch/` và `vi/`, file CSV 4 cột (`img_id`, `sentence_id`, `SinoNom_Char`, `ChuQN_txt`) và độ giống ≥95%, nhưng nhóm **không dùng**.
- **Chỉ tiêu**: theo Guideline là 2000 cặp mỗi thành viên (sách scan cần OCR) hoặc 3000 (sách text). Nhóm tối đa 4 người.
  - **Đã đính chính: chỉ tiêu tính theo SỐ CÂU TIẾNG VIỆT**, không tính theo số cặp. Mỗi đoạn trong cột Việt tách bởi dấu `.` là 1 câu. Hàm đếm:
    ```python
    def count_viet_sentences(s): return sum(1 for part in str(s or "").split(".") if re.search(r"\w", part))
    ```
- **File dóng hàng bắt buộc** (Guideline mục 3):
  - `.tsv`: mỗi dòng là `<HÁN>\t<VIỆT>`, đúng **1 tab**, không có tab hay xuống dòng bên trong một vế.
  - `.xlsx`: sheet **`DONG_HANG`** gồm đúng 2 cột, tiêu đề `Hán` và `Việt`. Nội dung phải **giống hệt** file TSV. Được thêm sheet thống kê riêng (nhóm dùng sheet `THONG_KE`).
  - Các kiểu dóng hàng được chấp nhận: 1–1, 1–n, n–1, n–m.
- **Cây thư mục nộp** (Guideline mục 2):
  ```
  <Tên_sách>/
  ├── 01_nguon/<Tên_sách>.pdf
  ├── 02_ocr_tho/<Model>/   <Tên_sách>.<số_ảnh>.jpg + Label.txt + fileState.txt
  ├── 03_ocr_Final/         ảnh + Label.txt + fileState.txt  (chữ đã sửa tay)
  ├── 04_dong_hang/         <Tên_sách>_parallel.tsv / .xlsx
  └── 05_bao_cao/           text Hán/Việt đã làm sạch + thong_ke.json
  ```
  - **Không nộp `results.json`**. Đây là quyết định của nhóm, dù Guideline có liệt kê file này.
  - `Label.txt` theo định dạng PPOCRLabel: `<thư_mục>/<ảnh>\t[{"transcription": "...", "points": [[x,y]×4], "difficult": false}, ...]`.
  - `fileState.txt`: mỗi dòng là `<thư_mục>/<ảnh>\t1`.
- **Đã bỏ**:
  - công cụ dóng hàng dịch âm SN-QN-alignment, vì nó ghép chữ với âm tiết, không hợp với **dịch nghĩa**;
  - plan cũ trong `docs/superpowers/plans`.
- **Câu hỏi còn chờ thầy trả lời**:
  1. Cách tính tỉ lệ lỗi OMISSION / ADDITION / MISSING khi không có nhãn chuẩn để đối chiếu.
  2. Công cụ dịch âm có bắt buộc dùng không.

---

## 2. Kiến trúc pipeline (🟢 khung chung, 🔴 phần layout)

Gồm 5 notebook và package Python `hanviet/` (khoảng 1.700 dòng). Mọi notebook gọi chung package này.

| NB | Chạy ở | Làm gì | Đầu ra (trong `pipeline_v04/<book_id>/<tập>/`) |
|---|---|---|---|
| **NB1** `NB1_layout_ocr_v07` | máy local | Render PDF thành PNG (200 DPI); phân tích bố cục (🔴); cắt crop Hán/Việt; OCR local (PaddleOCR Hán, VietOCR); đóng zip gửi Kaggle | `01_images`, `02_layout/*.jsonl`, `03_crops`, `04_ocr_raw/{paddle_han,vietocr}`, `kaggle_upload/*.zip` |
| **NB2** `NB2_kaggle_vlm_v08` | Kaggle (GPU T4) | Chạy 3 VLM trên các crop: Qwen2.5-VL-7B (4-bit, Hán + Việt), SenOCR-Zh, SenOCR-Vi | `04_ocr_raw/{qwen,senocr_zh,senocr_vi}` (tải về rồi giải nén) |
| **NB3** `NB3_vote_review_v01` | local | Kiểm tra độ đủ; lọc và voting medoid; xuất `review.xlsx` để sửa tay | `05_voted/`, `06_review/review.xlsx` |
| **NB4** `NB4_export_v01` | local | Đọc `review.xlsx`; ghép cặp theo văn bản; xuất TSV/XLSX + `validation_report`; PPOCRLabel; tạo zip nộp | `07_dong_hang/`, `08_ppocrlabel/`, `<tập>_submit.zip` |
| **NB5** `NB5_merge_nhom_truong_v01` | local, chỉ nhóm trưởng | Gộp các `*_submit.zip` trong `team_inbox/` thành thư mục nộp | `<Tên_sách>/01..05` |

**Chia việc**: `volumes.json` chia sách thành các "tập" theo khoảng trang PDF. Mỗi thành viên nhận một hoặc vài tập, chạy NB1 đến NB4 riêng cho từng tập, rồi gửi zip cho nhóm trưởng. Ví dụ cấu trúc file:
```json
{"book_id": "chau_ban_trieu_nguyen", "book_name": "Sach_Chau_ban_trieu_Nguyen",
 "pdf": "Sach_Chau_ban_trieu_Nguyen.pdf", "output_root": "pipeline_v04",
 "volumes": {"Gia_Long_T1": {"pages": [55, 227], "owner": ""}, "...": {}}}
```
Sách này có 15 tập, tổng 1.128 trang. Ngoài ra mỗi tập có file `volume_config.json` để sửa tay, ví dụ `docno_fix: [[trang, số đọc nhầm, số đúng]]`.

**Môi trường**:
- Local: Python 3.10, env conda `nlp310`. Cài `requirements.txt`, gồm pymupdf, opencv, openpyxl, rapidfuzz, paddlepaddle 3.0, paddleocr 3.0–3.2, torch bản CPU, vietocr (cài `--no-deps`).
- Code tìm thư mục gốc dự án bằng cách đi ngược lên tới chỗ có `volumes.json`, hoặc theo biến môi trường `HANVIET_ROOT`. Nhờ vậy test được trên bản sao mà không đụng dữ liệu thật.
- ⚠️ Thư mục `.venv` không mang sang máy khác được, vì nó trỏ tới Python của máy đã tạo ra nó.

---

## 3. Bố cục sách Châu bản và cách tách (🔴 RIÊNG SÁCH NÀY, phải làm lại cho sách mới)

Mỗi trang gồm:
- **Header chạy** ở đầu trang ("MỤC LỤC CHÂU BẢN TRIỀU NGUYỄN" / "TRIỀU GIA LONG") và **số trang** ở cuối trang. Layout rev 2 lọc bỏ cả hai.
- Nhiều **văn bản**, mỗi văn bản gồm:
  1. **Số văn bản** `N.` ở mép trái (regex `^\s*(\d{1,4})\s*[.,]\s*$`).
  2. **Dải thông tin**: Ngày / Tờ-Tập / Loại / Xuất xứ / Đề tài, kết thúc bằng chữ **TRÍCH YẾU**.
  3. **Nội dung chia 2 cột**: chữ Hán bên **trái**, bản dịch nghĩa tiếng Việt bên **phải**, ngăn cách bởi một khe dọc (gutter).
- Có watermark xám "LƯU TRỮ VN". Mọi pixel xám hơn ngưỡng 170 được tẩy thành trắng.

Thuật toán (`hanviet/layout.py`):
1. Chạy PaddleOCR chữ Latin trên cả trang để có các dòng chữ kèm tọa độ (`page_XXXX.lines.json`).
2. Tìm số `N.` và dải thông tin. Mỗi khoảng nội dung nằm giữa 2 dải thông tin là một **zone**.
3. Tìm gutter bằng hình chiếu dọc, trong khoảng 35–65% chiều rộng trang.
4. Cắt ra `page_XXXX_zN_block.han.png` và `.viet.png`.

Hằng số đã đo cho sách này: `DPI=200`, `META_H_FRAC=0.111`, `HEADER_MAX_FRAC=0.08`, `PAGENO_MIN_FRAC=0.85`, `GUTTER_SEARCH=(0.35, 0.65)`, `WATERMARK_THRESH=170`.

**Văn bản kéo dài sang trang sau**: thông tin trạng thái `current_doc` được chuyển từ trang này sang trang kế. Khối ở đầu trang mới được đánh dấu `continuation=True` và nhận `doc_no` của văn bản trước. Vì vậy **phải chạy các trang theo thứ tự**.

**Những chỗ hay hỏng trên sách này** (bài học):
- **OCR không đọc ra số văn bản** (ví dụ đọc `2.` thành `y`) thì hai văn bản bị **dồn vào một khối**, và `validation_report.doc_no_gaps` sẽ báo khoảng trống. Đã gặp: T4 mất văn bản 2 và 9; Minh_Menh_T2 mất 4, 309 và 577.
- **Gutter cắt vào chữ Hán**, làm mất 1–3 chữ cuối mỗi dòng, khi dòng Hán dài lấn qua khe.
- **Dải thông tin lọt vào nội dung**: có cờ `layout:meta_in_zone`.
- Có trang bị in trùng. Đồng đội đã tự thêm `duplicate_pages` và `docno_ignore` vào config, nhưng **code chính không hỗ trợ** hai khóa này.

> **Với sách mới**, hãy trả lời trước các câu hỏi sau:
> - Hán và Việt nằm **cạnh nhau**, **trên/dưới**, hay ở **trang chẵn/lẻ** riêng?
> - Ranh giới đơn vị dóng hàng là gì: số văn bản, tiêu đề, số câu, hay dòng?
> - Có header, số trang, watermark hay chú thích cuối trang không?
> - Chữ Hán viết **dọc** hay **ngang**? PaddleOCR và VLM xử lý chữ dọc khác nhiều.
> - PDF có lớp text sẵn không? Nếu có thì đây là sách dạng text, chỉ tiêu 3000, và **không cần OCR**.

---

## 4. Dữ liệu trung gian (🟢 giữ nguyên được)

Khóa chung của mọi thứ là **`segment_id` = `page_XXXX_zN_block`**. Mỗi segment có 2 vùng (`region`) là `han` và `viet`.

`02_layout/segments.jsonl`, mỗi dòng một khối:
```json
{"segment_id":"page_0055_z1_block","book_id":"...","volume_id":"Gia_Long_T1","page":55,"zone":1,
 "seg_type":"block","doc_no":1,"doc_no_inferred":false,"continuation":false,
 "y":[702,996],"gutter":1100,"page_w":2281,"page_h":3334,"n_lines_han":2,"n_lines_viet":4,
 "crop_han":"03_crops/page_0055_z1_block.han.png","crop_viet":"03_crops/page_0055_z1_block.viet.png"}
```
Các file khác:
- `documents.jsonl`: danh sách văn bản (`doc_no`, `page`).
- `pages_report.jsonl`: mỗi trang có `layout_rev`, `flags` và gutter.
- OCR của từng model nằm ở `04_ocr_raw/<model>/<segment_id>.<region>.json`, dạng `{"text":..., "status":"done", "finish_reason":..., "lines":[{"text","box":[x1,y1,x2,y2]}]?}`. Mục `lines` chỉ có ở các model trả về khung chữ (Paddle, VietOCR).
- Mọi thao tác ghi đều atomic (ghi ra `.tmp` rồi `replace`), và đều chạy tiếp được. Chạy lại không làm lại phần đã xong.

---

## 5. Voting và review (🟢 dùng lại gần như nguyên vẹn)

**Lọc từng phiếu OCR** (`voting.py`):
- **Cờ nặng**, loại khỏi vote: `empty`; `foreign_script` (bản Việt có chữ Hán, hoặc bản Hán có chữ Latin dài 3 ký tự trở lên); `hallucination` (lọt code hoặc câu như "here is", "图片").
- **Cờ nhẹ**, vẫn được vote nhưng nếu bản thắng có cờ thì cờ đó được đưa lên khối: `meta_leak`, `header_leak`, `pageno_leak`, `digit_in_han`, `truncated_by_max_tokens`. 🔴 Các regex này viết riêng cho Châu bản.

**Medoid**:
- Chọn phiếu có **tổng khoảng cách Levenshtein chuẩn hóa** (rapidfuzz) tới các phiếu khác **nhỏ nhất**.
- Hòa thì xét theo thứ tự ưu tiên model, xếp theo CER đo trên 11 khối mẫu:
  - Hán: `paddle_han`, `senocr_zh`, `qwen`
  - Việt: `qwen`, `senocr_vi`, `vietocr`
- `agreement = 1 − trung bình khoảng cách từng cặp phiếu`. Nhỏ hơn 0,90 thì gắn cờ `low_agreement`.
- Cờ khác: `number_mismatch` (các bản Việt có chữ số khác nhau), `single_vote`, `no_valid_vote`, `<model>_rejected`.
- Trước khi so, bản Hán bỏ khoảng trắng và đổi dấu câu sang full-width; bản Việt gộp khoảng trắng.

**`review.xlsx`**:
- Mỗi khối một dòng, gồm ảnh crop, phiếu của từng model, `*_voted`, `*_final` (tô vàng, để sửa), `flags` (tô đỏ) và `drop`.
- **Phần sửa tay được giữ qua các lần chạy lại**: file `_autofill.json` ghi lại giá trị tự điền; ô `*_final` khác giá trị đó được coi là đã sửa tay. Dấu `x` ở cột `drop` cũng được giữ. NB3 giữ 3 bản backup.
- **Quy tắc sửa tay**:
  - Chỉ sửa các ô `*_final` và cột `drop`.
  - **Không** xóa hay chèn dòng, **không** sửa `segment_id`/`doc_no`, **không** chuyển chữ sang dòng khác (khung `03_ocr_Final` lấy tọa độ theo segment).
  - Chỉ `drop` khi **cả khối là rác**. Khối lẫn rác thì sửa ô `*_final`.
  - Hai bên Hán và Việt phải **cùng nội dung, cùng thứ tự**. Khối dồn 2 văn bản thì giữ cả hai ở **cả hai bên** và xóa dải thông tin ở giữa.
- Quy trình: chạy NB3 **một lần**, sửa xong thì chạy NB4, sửa thêm thì chạy lại NB4. NB4 chạy nhanh: tập 192 trang mất khoảng 41 giây, phần lớn là nén ảnh JPG.

---

## 6. Xuất kết quả (🟢)

- **Ghép cặp** (`export.build_pairs`): các khối cùng `doc_no`, theo thứ tự trong registry, được nối thành **1 cặp**. Hán nối liền không khoảng cách, Việt nối bằng dấu cách. Văn bản thiếu một vế được ghi vào `problems` (`MISSING_HAN` / `MISSING_VIET`).
  - 🔴 "1 văn bản = 1 cặp" là lựa chọn riêng cho Châu bản. Với sách khác có thể nên tách theo câu hoặc đoạn để được nhiều câu hơn.
- **`clean_cell`**: bỏ chỉ mục chú thích `[1]`, `(1)`; bỏ tab, xuống dòng và ký tự điều khiển; chuẩn hóa NFC.
- **`validation_report.json`**: `n_pairs`, `n_viet_sentences`, `header_ok`, `every_line_one_tab`, `no_empty_side`, `tsv_equals_xlsx`, `duplicates`, `doc_no_range`, `doc_no_gaps`, `problems`, `flagged_segments`. Kết quả `ok` là AND của 4 kiểm tra định dạng.
- **PPOCRLabel**: tọa độ tính trên trang gốc. Paddle và VietOCR có khung cho từng dòng; các VLM và bản Final dùng một khung bằng cả crop. Tên ảnh là `<Tên_sách>.<trang 4 chữ số>.jpg`.
- **Zip nộp của mỗi thành viên**: `manifest.json`, `07_dong_hang/*`, `08_ppocrlabel/<dir>/{Label,fileState}.txt`, `review.xlsx`, `images/*.jpg`.
- **NB5**: đọc `team_inbox/*_submit.zip`, bỏ zip có `validation_report` không đạt, gặp 2 zip cùng tập thì lấy bản mới hơn, và dựng lại các thư mục `02` đến `05`. Sheet `THONG_KE` liệt kê số trang, số cặp và số câu Việt của từng tập, kèm dòng TỔNG. Ô cuối so số câu Việt với `N_MEMBERS × MIN_PAIRS_PER_MEMBER`.

---

## 7. Bài học và quyết định cần mang theo

1. **Đừng bắt đồng đội chạy lại OCR.** NB1 và NB2 rất tốn thời gian, đặc biệt là Kaggle GPU. Mọi sửa đổi sau đó nên dồn vào bước voting, review và export.
2. **Chốt layout trước khi OCR hàng loạt.** Đổi layout sau khi OCR làm đổi `segment_id`, và kết quả OCR cùng phần sửa tay sẽ mất hiệu lực. Nên chạy thử 10–20 trang, xem ảnh debug và crop, rồi mới chạy cả tập.
3. **Kiểm tra layout ngay sau NB1**:
   - khoảng trống `doc_no` (số văn bản bị bỏ sót);
   - dòng chữ bên trái lấn qua gutter (chữ Hán bị cắt);
   - dải thông tin lọt vào nội dung.
4. **Ghi cờ ở cấp trang** (`pages_report.flags`) và gắn xuống đúng khối với tiền tố `layout:`, để người sửa nhìn thấy trong `review.xlsx`.
5. **Mọi tùy chỉnh riêng nên đưa vào config** (`volume_config.json`) thay vì sửa code trên từng máy. Đồng đội từng sửa `layout.py` riêng, và bản đó đã bị ghi đè khi cập nhật.
6. **Luôn test trên bản sao** (đặt `HANVIET_ROOT` trỏ vào thư mục tạm) trước khi chạy trên dữ liệu thật.
7. **Model**: Qwen2.5-VL-7B 4-bit đọc được cả Hán lẫn Việt. SenOCR (VietAlphaLabs) chạy FP16 trên T4, có fallback FP32 khi kết quả đáng ngờ. NB2 tự tính `max_new_tokens` theo số dòng của crop.

---

## 8. Danh sách việc khi bắt đầu sách mới

- [ ] Xác định loại sách: **scan** (cần OCR, chỉ tiêu 2000) hay **text** (3000).
- [ ] Mô tả bố cục (xem câu hỏi cuối mục 3) và chọn **đơn vị dóng hàng**.
- [ ] Viết `volumes.json` mới: `book_id`, `book_name`, `pdf`, khoảng trang cho từng tập.
- [ ] Sao chép các phần dùng lại được: `config.py`, `fileio.py`, `registry.py`, `text.py` (trừ regex riêng), `voting.py` (trừ `leak_flags`), `review.py`, `export.py`, `ppocrlabel.py`, `submit.py`, NB3, NB4, NB5.
- [ ] **Viết lại** `layout.py` (và có thể cả `pages.py`) theo bố cục mới. Giữ nguyên đầu ra là `segments.jsonl` theo schema ở mục 4, để các bước sau dùng được ngay.
- [ ] Đánh giá lại model OCR trên vài trang mẫu. Bộ 5 model hiện tại chỉ được chọn cho Châu bản.
- [ ] Viết lại các regex rác (header, số trang, metadata) trong `text.py` và `voting.leak_flags`.
- [ ] Chạy thử toàn bộ pipeline trên một tập nhỏ rồi mới chia việc cho cả nhóm.
