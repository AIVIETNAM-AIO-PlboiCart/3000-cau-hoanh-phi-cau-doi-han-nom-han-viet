# Data contract

## 1. Cấu hình sách

`book_config.json` là cấu hình public của pipeline. PDF sách nguồn không nằm trong Git;
đường dẫn mặc định là:

```text
book/Sach_3000_cau_hoanh_phi_cau_doi_Han_Nom.pdf
```

Hướng dẫn tải PDF từ GitHub Release và đặt đúng tên nằm trong
[`book/README.md`](../book/README.md). File PDF sách nguồn không thuộc
repository; chỉ có README trong `book/` được commit.

Các section dùng trang PDF 1-based. Phân công nội bộ không thuộc contract và
không được lưu trong `book_config.json`.

## 2. Review workbook

NB3 tạo:

```text
outputs/hoanh_phi_3000/<section_id>/06_review/review.xlsx
```

Các trường người dùng được phép chỉnh là:

```text
han_final
phien_am_final
viet_final
drop
```

Các trường OCR model, voting, flags, ảnh và coverage là dữ liệu tự động sinh
hoặc tham khảo. NB4 đọc lại các trường `*_final` và `drop` để tạo artifact mới.

## 3. Dóng hàng

NB4 tạo trong `07_dong_hang/`:

```text
<book>_<section>_parallel.tsv
<book>_<section>_parallel.xlsx
pairs_with_keys.jsonl
validation_report.json
```

Header logic của XLSX sheet `DONG_HANG` là:

```text
Hán | Phiên âm | Dịch nghĩa | Trang
```

TSV không có header và mỗi dòng có đúng bốn cột, phân cách bằng ba tab. `Trang`
là số nguyên dương, lấy từ trang PDF đầu tiên của mục. TSV và XLSX phải chứa
cùng các dòng dữ liệu.

Đơn vị nội dung được ghi rõ bằng `row_unit` trong report/manifest. Một vế dài
có thể chiếm nhiều dòng vật lý trên ảnh nhưng không vì vậy mà trở thành nhiều
vế dữ liệu.

## 4. Submit ZIP của NB5

Submit ZIP phải có:

```text
manifest.json
review.xlsx
07_dong_hang/
  *_parallel.tsv
  *_parallel.xlsx
  pairs_with_keys.jsonl
  validation_report.json
08_ppocrlabel/
  <model>/Label.txt
  <model>/fileState.txt
images/*.jpg
```

`manifest.json` ghi `section_id`, `book_name`, `pages_range`, `pages_total`,
`pages_done`, `missing_pages`, `complete`, `validation_ok`, `n_rows`,
`row_unit` và thống kê dịch âm. Không ghi `OWNER` hoặc thông tin phân công.

## 5. Input của NB6

NB6 ở chế độ chuẩn đọc trực tiếp TSV bốn cột trong `07_dong_hang/`. ZIP cũ
chỉ có TSV ba cột bị từ chối để tránh suy ra lại số trang từ nguồn khác.

NB6 kiểm tra:

- đúng `schema_version` và `book_name`;
- section tồn tại trong `book_config.json`;
- TSV có bốn cột và `Trang` hợp lệ;
- `validation_ok=True`;
- dữ liệu TSV khớp XLSX;
- `row_unit` nếu người chạy đặt bộ lọc tương ứng.

Ngưỡng số dòng mỗi thành viên là tham số runtime tùy chọn. `None` nghĩa là
không áp ngưỡng và không làm truncated dữ liệu.
