# Thiết kế: NB3–NB6, output theo từng phần, kiểm tra dịch âm

Ngày: 2026-11-23 · Sách: *3000 câu hoành phi câu đối Hán Nôm*

## 1. Mục đích

NB1/NB2 hiện tại (layout, crop, OCR thô) chạy tốt và được giữ nguyên.
Cần bổ sung phần sau OCR, thừa hưởng cách làm của sách Châu bản triều Nguyễn
(`D:\NLP_ChauBanTrieuNguyen`, chỉ đọc): voting → `review.xlsx` sửa tay → xuất dóng hàng →
đóng zip gửi nhóm trưởng → nhóm trưởng gộp. Thêm một lớp **kiểm tra chéo bằng tool dịch âm
của thầy** (SN-QN-alignment). Mỗi thành viên làm một **phần** sách mà không chồng chéo file.

## 2. Mục tiêu / không làm / tránh

**Mục tiêu**
- Mỗi phần sách (key trong `book_config.json → sections`) có thư mục output riêng.
- Kết quả OCR đã có của phần `hoanh_phi` được giữ, không chạy lại OCR.
- Đầu ra nộp gồm 3 cột: `Hán` | `Phiên âm` | `Dịch nghĩa` (nhóm quyết định khác Guideline 2 cột).
- Zip thành viên gửi có đủ thành phần như Châu bản (PPOCRLabel `Label.txt`/`fileState.txt`, ảnh JPG...).

**Không làm**
- Không nộp kết quả của tool thầy cho nhóm trưởng; tool chỉ là kiểm tra lại.
- Không sửa dữ liệu trên file dóng hàng (file này được tạo lại mỗi lần chạy).
- Không ghi gì vào `D:\NLP_ChauBanTrieuNguyen*`.

**Tránh (coi là hỏng dù chạy được)**
- Mất phần sửa tay trong `review.xlsx` khi chạy lại NB3/NB4.
- Bắt thành viên chạy lại OCR vì đổi code sau.
- Hai thành viên cùng ghi vào một file chung.

## 3. Bố cục sách (đã xác nhận trên ảnh trang)

| Phần | Bố cục một mục (`item_id`) | Cột Hán | Cột Phiên âm | Cột Dịch nghĩa |
|---|---|---|---|---|
| `hoanh_phi` | 1 dòng Hán, 1 dòng phiên âm (nghiêng), 1 dòng dịch (đứng) | Hán | phiên âm | dịch |
| `cau_doi_han_*` | 2 vế Hán, 2 dòng phiên âm, 2 dòng dịch | Hán | phiên âm | dịch |
| `cau_doi_nom` | 2 vế Nôm, 2 dòng Quốc ngữ | Nôm | **Quốc ngữ** (là âm đọc 1 chữ : 1 âm) | **để trống** |

Thiếu thành phần nào thì cột đó để trống.

## 4. Cách tiếp cận (đã chọn)

| Cách | Đánh đổi | Chọn? |
|---|---|---|
| **A. Port các module Châu bản (`voting`, `review`, `export`, `ppocrlabel`, `submit`) vào `hoanhphi_ocr/`, đổi khóa sang `item_id` + 3 vùng; thêm `dich_am.py`** | Tái dùng logic đã chạy thật (giữ sửa tay, kiểm TSV=XLSX); phải chỉnh schema | ✅ |
| B. Viết lại từ đầu | Mất các bài học đã có | ✗ |
| C. Import trực tiếp package `hanviet` của Châu bản | Package viết cho 2 vùng Hán/Việt; không được ghi vào folder đó | ✗ |

## 5. Luồng làm việc

```
NB1 (local: layout, crop, OCR Paddle/VietOCR, zip Kaggle)
NB2 (Kaggle: SenOCR-Zh/Vi, Qwen)  → import về NB1
NB3 (voting → review.xlsx)         → thành viên sửa tay *_final
NB4 (dóng hàng 3 cột + tool thầy)  → tô đỏ dòng lệch, cột gợi ý → sửa tiếp *_final → chạy lại NB4
NB5 (PPOCRLabel + <phần>_submit.zip) → gửi nhóm trưởng
NB6 (nhóm trưởng: gộp team_inbox → thư mục nộp)
```

Mọi chỉnh sửa của người chỉ nằm ở `review.xlsx` (các cột `*_final`, `drop`).

## 6. Thư mục theo phần

```
outputs/hoanh_phi_3000/<section_id>/
  01_images/ 02_layout/{lines,regions,state,debug,crops.jsonl,overrides.json}
  03_crops/ 04_ocr_raw/<model>/ kaggle_upload/ reports/
  05_voted/ 06_review/ 07_dong_hang/ 08_ppocrlabel/ 09_dich_am/
  <section_id>_submit.zip
```
- `Project` nhận `section_id`; `project.out = output_root/<section_id>`.
  NB1 cấu hình `SECTION_ID` bắt buộc; `PAGES` phải nằm trong phần đó.
- `overrides.json`, `reports/` theo phần (hết dùng chung).
- ZIP Kaggle: `crops_<section_id>_pXXXX-YYYY.zip` (bỏ tên cứng `crops_hoanhphi_`).
- NB2 không cần sửa (đọc ZIP, trả về `<model>/<crop_id>.json`); import về đúng phần nhờ crop_id.

**Di chuyển dữ liệu cũ**: toàn bộ 454 crop hiện có thuộc `hoanh_phi`; đường dẫn trong JSON là
tương đối, identity không chứa đường dẫn. Chuyển `outputs/hoanh_phi_3000/*` → `outputs/hoanh_phi_3000/hoanh_phi/`,
sau đó chạy `report()` để xác nhận số phiếu `done` không đổi (paddle 153, vietocr 302, senocr_zh 154,
senocr_vi 303, qwen 449) trước khi xóa bản cũ.

## 7. Config

`book_config.json` thêm `"book_name": "Sach_3000_cau_hoanh_phi_cau_doi_Han_Nom"`.
`book_name` không tham gia identity/hash nên không làm mất OCR. Không đổi `book_id`.
`owner` không đặt trong config; thành viên điền ở cell đầu NB5 (ghi vào manifest).

## 8. Sửa layout: dòng phiên âm/dịch bị `quoc_ngu_pending`

Nguyên nhân (mục `p0044_i002`): dòng dịch xuống hàng "trăng xưa nay." đo slant −0.075 →
`uncertain` do sai số float (`abs(-0.07500000000000001) <= .075` là False) và luật
"một dòng uncertain → cả khối pending".
- Sửa ngưỡng có dung sai (vd. so sánh sau `round(...,3)`).
- Dòng `uncertain` đứng **sau** một dòng `upright` trong cùng khối → coi là `upright` (dòng dịch xuống hàng);
  dòng `uncertain` đứng **trước** dòng `italic` đầu tiên → `italic`. Còn lại vẫn pending.
- Tăng `LAYOUT_VERSION`; chạy lại `prepare` cho 22 trang hoành phi (dòng đã cache trong `02_layout/lines`).
  Chỉ crop đổi (trang 44) mất hiệu lực; chạy lại OCR local + một ZIP Kaggle nhỏ cho các crop đó.
  Người xây dựng phải đo và báo số crop đổi trước khi chạy thật.

## 9. NB3 — voting + review

- Nhóm model theo vùng: `han`/`nom` → `paddle_han, senocr_zh, qwen`; `phien_am`/`viet` →
  `qwen, senocr_vi, vietocr` (thứ tự ưu tiên khi hòa lấy theo Châu bản; *quyết định của người xây dựng:
  có thể đo lại CER trên vài mục hoành phi*). `quoc_ngu_pending`/`unknown`: vote như vùng Việt, gắn cờ.
- Lọc phiếu và medoid Levenshtein như Châu bản; viết lại regex rác cho sách này
  (bỏ regex header/metadata riêng Châu bản; giữ `empty`, `foreign_script`, `hallucination`, `truncated`).
- Mục nối trang: nhiều crop cùng `item_id` + vùng → nối theo (trang, số crop), xuống dòng giữa các crop.
- `06_review/review.xlsx`: **một dòng = một item**. Cột: `item_id`, trang, ảnh crop (Hán, phiên âm, dịch),
  phiếu từng model, `*_voted`, `han_final`, `phien_am_final`, `viet_final` (tô vàng), `flags` (đỏ), `drop`.
  Giữ phần sửa tay qua các lần chạy (`_autofill.json`, 3 bản backup) như Châu bản.
- Phần Nôm: vùng `nom` → `han_final`; vùng `viet` (Quốc ngữ) → `phien_am_final`; `viet_final` trống.
- Mục có `quoc_ngu_pending`: đưa toàn bộ text vào `viet_final`, gắn cờ `can_tach_phien_am` để người tách tay.

## 10. NB4 — dóng hàng + tool thầy

**Đơn vị dòng**: một dòng = **một vế** (= một hàng chữ Hán-Nôm). Hoành phi: một dòng/mục.
- Tách Hán theo xuống dòng trong `han_final`; tách phiên âm/dịch theo `;` (dự phòng: xuống dòng).
- Nếu số phần không khớp số vế → giữ cả mục thành 1 dòng, cờ `split_mismatch`.

**Xuất `07_dong_hang/`**: `<book_name>_<section_id>_parallel.tsv` (3 cột, 1 tab giữa mỗi cột) và `.xlsx`
(sheet `DONG_HANG`, tiêu đề `Hán`, `Phiên âm`, `Dịch nghĩa`; sheet `THONG_KE`), `pairs_with_keys.jsonl`,
`validation_report.json`. Chỉ tiêu đếm = **số dòng** (số hàng Hán-Nôm). `clean_cell` như Châu bản.
Kiểm tra: tiêu đề, mỗi dòng đúng 2 tab, không trống cột Hán, TSV = XLSX, trùng lặp.

**Tool thầy** (`tools/SN-QN-alignment/`, từ điển ở `tools/SN-QN-alignment/dict/`):
- Chỉ chạy cho dòng có cả Hán và Phiên âm (Nôm: Quốc ngữ nằm ở cột Phiên âm nên vẫn chạy).
- Tạo `09_dich_am/input.csv` (utf-8-sig): `ID` (= `item_id#vế`), `HanNom` (bỏ dấu câu), `DichAm`
  (bỏ dấu câu, tách âm bằng dấu cách), `Fallback` (phiếu Hán xếp thứ hai, **chỉ khi cùng số chữ** với
  `HanNom`, vì tool so theo vị trí), `Bbox` (box crop trên trang). `□` → `[MASK]`.
- Sinh YAML cấu hình với đường dẫn tuyệt đối, chạy `align_texts.py` bằng subprocess trong cùng venv.
- Đọc kết quả, ghi ngược vào `review.xlsx` (cột do NB4 quản lý, không tính là sửa tay):
  `tinh_trang_dich_am` (`khop` / `con_loi` / `bo_qua`), `loi_dich_am` (vd. `vế 1, chữ 6: 白≠bách`),
  `goi_y_tool` (chuỗi gốc thay các vị trí xanh lá/xanh dương; không chứa `_`). Tô đỏ dòng `con_loi`.
- Gợi ý chỉ để **tham khảo**; người tự sửa `*_final`. In "lần trước N lỗi, lần này M lỗi".
- Nếu `review.xlsx` đang mở trong Excel → báo rõ, không ghi đè.

**Cell NB4**: (1) chọn phần, kiểm tra từ điển; (2) đọc review; (3) xuất dóng hàng; (4) chạy tool;
(5) ghi kết quả vào review, in thống kê. Sửa xong → chạy lại từ cell 2.

## 11. NB5 — gói gửi nhóm trưởng

- Cell đầu: `SECTION_ID`, `OWNER`.
- `08_ppocrlabel/{PaddleOCRV5, VietOCR, Qwen2.5-VL-7B, SenOCR-Zh, SenOCR-Vi, 03_ocr_Final}/{Label.txt, fileState.txt}`:
  tọa độ trên trang gốc 300 DPI. Paddle/VietOCR: mỗi dòng 1 khung (`box crop + lines[].box`);
  VLM và Final: 1 khung bằng crop. Ảnh `<book_name>.<trang 4 số>.jpg`.
  `03_ocr_Final` lấy text vùng tương ứng từ `*_final` theo crop (mục nối trang: phải tách lại theo crop →
  *quyết định của người xây dựng*: chia theo số dòng của từng crop; không khớp thì gán cả vào crop đầu và gắn cờ).
- `<section_id>_submit.zip`: `manifest.json` (section_id, book_name, owner, khoảng trang, trang đã làm,
  complete, n_rows, validation_ok, số dòng tool còn báo lệch, created), `07_dong_hang/*`,
  `08_ppocrlabel/*`, `review.xlsx`, `images/*.jpg`. Không có `09_dich_am`.

## 12. NB6 — nhóm trưởng

- Đọc `team_inbox/*_submit.zip`; bỏ zip `validation_ok=false` (báo rõ); hai zip cùng phần lấy bản mới hơn.
- Gộp theo thứ tự phần trong `book_config.json`, dựng:
  `<book_name>/01_nguon/<book_name>.pdf`, `02_ocr_tho/<Model>/`, `03_ocr_Final/`,
  `04_dong_hang/<book_name>_parallel.tsv/.xlsx` (3 cột), `05_bao_cao/` (text Hán/Phiên âm/Dịch sạch, `thong_ke.json`).
- `THONG_KE`: mỗi phần (owner, trang, số dòng, tình trạng) + TỔNG, so với `N_MEMBERS × 2000`.

## 13. Môi trường và tài nguyên ngoài

- Thêm vào `requirements.txt`: `openpyxl`, `rapidfuzz`, `XlsxWriter` (tool thầy cần pandas, numpy, PyYAML — đã có).
- Repo tool: clone `VongHaiYen11/SN-QN-alignment` vào `tools/SN-QN-alignment/`.
- **Người dùng tự tải** `dict.zip` (Google Drive trong hướng dẫn của thầy), giải nén vào `tools/SN-QN-alignment/dict/`.
- `.venv` không có trong folder → tạo lại theo README.
- `.gitignore` thêm `tools/SN-QN-alignment/dict/`, `team_inbox/`, thư mục nộp.

## 14. Kiểm chứng

- Sau di chuyển: `report()` khớp số phiếu cũ.
- Test NB3→NB5 trên bản sao (biến môi trường trỏ root tạm), dữ liệu hoành phi thật.
- Kiểm tra tay: 5 mục ngẫu nhiên trong `review.xlsx` khớp ảnh; `p0044_i002` được tách đúng; TSV=XLSX;
  `Label.txt` vẽ khung đúng vị trí trên 2 trang; tool chạy được trên vài dòng (khi có từ điển).
- README cập nhật toàn bộ quy trình NB1→NB6.

## 14b. Bổ sung sau thảo luận (đã duyệt)

- **Từ điển đã đặt sẵn**: `tools/SN-QN-alignment/dict/{QuocNgu_SinoNom_TongHop3.csv, SinoNom_Similar_Dic_v2.csv}`
  (repo đã clone, `dict.zip` gốc cất ở `tools/SN-QN-alignment/dict.zip`). Từ điển có cả chữ Nôm
  (`trăm→𤾓`, `theo→蹺`) và dị thể (`vạn→万`, `vạn→萬`).
- **Vùng `unknown`/`quoc_ngu_pending` trong NB3**: nếu mục thiếu đúng một vùng (vd. `han, unknown, viet`
  thiếu `phien_am`) và `unknown` nằm đúng vị trí → điền phiếu tốt nhất vào `_final` tương ứng.
  `quoc_ngu_pending` → tách theo dòng dựa vào typography từng dòng. `unknown` thừa (mục đã đủ vùng,
  vd. số trang "48", dấu ",") → không điền vào `_final`. Mọi trường hợp ghi cột `can_xem` bằng câu tiếng
  Việt dễ hiểu; NB3 in "N mục cần xem".
- **Bbox theo vế**: cột `Bbox` của tool và khung `03_ocr_Final` theo vế ưu tiên khung dòng Paddle
  (cộng góc crop → tọa độ trang) khi số dòng Paddle = số vế; không thì dùng khung cả crop.
- **`split_mismatch`**: người sửa thêm `;` vào `phien_am_final`/`viet_final` rồi chạy lại NB4 để tách.
- **Re-OCR do sửa layout**: trang 44 có 19 crop; sau sửa, 2 crop mới + 14 crop đổi số thứ tự → 16 crop
  chạy lại (local + một zip Kaggle nhỏ). Chấp nhận chạy lại, không viết code chuyển tên kết quả cũ.

## 15. Để lại cho người xây dựng
Thứ tự ưu tiên model khi hòa; regex rác cụ thể; cách tách text Final theo crop cho mục nối trang;
định dạng chi tiết các cột phụ trong `review.xlsx`.
