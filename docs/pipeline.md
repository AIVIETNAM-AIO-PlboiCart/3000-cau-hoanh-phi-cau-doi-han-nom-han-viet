# Pipeline

## 1. NB1 — layout, crop và OCR local

Trước khi chạy NB1, tải PDF sách nguồn theo hướng dẫn tại
[`book/README.md`](../book/README.md). Repository chỉ lưu hướng dẫn này; PDF
được đặt local tại đường dẫn cấu hình trong `book_config.json`.

`NB1_layout_local_raw_v01.ipynb` đọc PDF tại đường dẫn trong
`book_config.json`, render các trang thuộc `SECTION_ID`, nhận diện các dòng
chữ và phân vai vùng Hán/Nôm, phiên âm, dịch nghĩa dựa trên bố cục và kiểu chữ.

NB1 tạo crop, chạy PaddleOCR/VietOCR local và đóng gói các crop cần OCR VLM vào
ZIP Kaggle. Layout v1.6 có heuristic bảo thủ để đánh dấu block chú thích ở
cuối trang thành vùng auxiliary cần xem lại, không coi đó là nội dung chính.

## 2. NB2 — OCR VLM trên Kaggle

`NB2_kaggle_raw_v01.ipynb` nhận ZIP crop của NB1 và chạy SenOCR-Vi,
SenOCR-Zh và Qwen2.5-VL-7B. Kết quả được tải về dưới dạng ZIP rồi nhập lại ở
cell cuối của NB1.

## 3. NB3 — voting và review

`NB3_vote_review_v01.ipynb` kiểm tra coverage, gom phiếu OCR và chọn kết quả
đại diện. Notebook tạo `06_review/review.xlsx`.

Con người chỉ cần chỉnh các cột `han_final`, `phien_am_final`, `viet_final`
và `drop`. Các cột model, `flags`, ảnh crop và kết quả voting là dữ liệu tham
khảo hoặc tự động sinh lại.

## 4. NB4 — dóng hàng và kiểm tra dịch âm

`NB4_dong_hang_dich_am_v01.ipynb` đọc `review.xlsx`, bỏ các dòng có `drop`,
tách dữ liệu theo đơn vị mà profile yêu cầu và xuất:

- TSV bốn cột, không có header.
- XLSX sheet `DONG_HANG` với bốn cột.
- XLSX sheet `THONG_KE`.
- `pairs_with_keys.jsonl` và `validation_report.json`.

NB4 cũng có thể chạy tool dịch âm của thầy để ghi cảnh báo kiểm tra chéo vào
review. Kết quả tool không thay thế nội dung người dùng đã sửa và không đưa
vào submit ZIP.

## 5. NB5 — đóng gói submit

`NB5_dong_goi_v01.ipynb` tạo PPOCRLabel cho từng model và `03_ocr_Final`, sau
đó đóng gói `<section_id>_submit.zip`. Notebook không chạy lại OCR hoặc xóa
chỉnh sửa tay trong `review.xlsx`.

`complete=False` là cờ cho biết còn thiếu trang hoặc phiếu OCR. Đây là cảnh
báo chất lượng đầu vào, không tự động làm mất ZIP.

## 6. NB6 — gộp kết quả nhóm

`NB6_nhom_truong_v01.ipynb` đọc các submit ZIP trong `team_inbox/`, kiểm tra
`manifest`, TSV và số trang, rồi dựng:

```text
Sach_3000_cau_hoanh_phi_cau_doi_Han_Nom/
├── 01_nguon/
├── 02_ocr_tho/
├── 03_ocr_Final/
├── 04_dong_hang/
└── 05_bao_cao/
```

Ngưỡng thống kê số dòng là tùy chọn do người chạy NB6 đặt; không có tên người
phụ trách trong config hay output.

## Chạy lại an toàn

Thay đổi source code không tự ghi đè `review.xlsx` nếu người chạy không chạy
cell tương ứng. Khi layout version thay đổi, NB1 có thể tạo crop/layout mới;
các crop thay đổi cần được OCR lại. Output nộp cũ vẫn nằm độc lập cho đến khi
người dùng chủ động tạo ZIP mới.
