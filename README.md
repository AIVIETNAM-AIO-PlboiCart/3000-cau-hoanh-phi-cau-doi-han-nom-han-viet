# Hán–Việt OCR: 3000 câu hoành phi, câu đối Hán Nôm

Repository này chứa pipeline bán tự động để tạo dữ liệu song ngữ Hán/Nôm –
phiên âm – dịch nghĩa từ sách **3000 câu hoành phi câu đối Hán Nôm**.

Tên repository GitHub đề xuất:

```text
3000-cau-hoanh-phi-cau-doi-han-nom-han-viet
```

Sau khi tạo repository, link tải nhanh có dạng:

```text
https://github.com/AIVIETNAM-AIO-PlboiCart/3000-cau-hoanh-phi-cau-doi-han-nom-han-viet/releases/latest/download/Sach_3000_cau_hoanh_phi_cau_doi_Han_Nom.pdf
```

PDF sách nguồn không commit vào Git history. Khi phát hành, tải PDF từ GitHub
Release rồi đặt tại:

```text
book/Sach_3000_cau_hoanh_phi_cau_doi_Han_Nom.pdf
```

Asset PDF nên dùng đúng tên ASCII ở trên để đường dẫn Release ổn định.

## Tài liệu

- [Guideline.pdf](Guideline.pdf): hướng dẫn tổng quan về pipeline, layout/crop,
  review thủ công và cách sử dụng các notebook.
- [docs/pipeline.md](docs/pipeline.md): luồng chạy NB1–NB6 và cấu trúc output.
- [docs/data_contract.md](docs/data_contract.md): format review, file dóng hàng,
  submit ZIP và dữ liệu NB6 nhận vào.

## Pipeline

```text
PDF Release
   ↓
NB1: render, layout, crop, OCR local, tạo ZIP crop
   ↓
NB2: OCR VLM trên Kaggle
   ↓
NB1: nhập kết quả Kaggle
   ↓
NB3: voting và tạo review.xlsx
   ↓  người dùng sửa *_final và drop
NB4: dóng hàng 4 cột và kiểm tra dịch âm
   ↓
NB5: PPOCRLabel và submit ZIP theo phần
   ↓
NB6: nhóm trưởng gộp các submit ZIP
```

Notebook nằm trong thư mục `notebooks/`:

| Bước | Notebook | Mục đích |
|---|---|---|
| 1 | [`NB1_layout_local_raw_v01.ipynb`](notebooks/NB1_layout_local_raw_v01.ipynb) | Render, layout, crop và OCR local |
| 2 | [`NB2_kaggle_raw_v01.ipynb`](notebooks/NB2_kaggle_raw_v01.ipynb) | Chạy SenOCR/Qwen trên Kaggle |
| 3 | [`NB3_vote_review_v01.ipynb`](notebooks/NB3_vote_review_v01.ipynb) | Nhập kết quả, voting và tạo `review.xlsx` |
| 4 | [`NB4_dong_hang_dich_am_v01.ipynb`](notebooks/NB4_dong_hang_dich_am_v01.ipynb) | Xuất dóng hàng 4 cột và kiểm tra dịch âm |
| 5 | [`NB5_dong_goi_v01.ipynb`](notebooks/NB5_dong_goi_v01.ipynb) | Tạo PPOCRLabel và `<section>_submit.zip` |
| 6 | [`NB6_nhom_truong_v01.ipynb`](notebooks/NB6_nhom_truong_v01.ipynb) | Gộp các submit ZIP thành bộ kết quả cuối |

Mỗi người chạy notebook với `SECTION_ID` của phần được giao nội bộ. Thông tin
phân công không phải là dữ liệu của pipeline và không được ghi vào config,
manifest hay output cuối.

## Cài đặt local

Pipeline được kiểm thử với Python 3.10/3.11 trên Windows:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m ipykernel install --user --name hoanhphi-ocr --display-name "Python (hoanhphi-ocr)"
```

Hoặc dùng conda:

```powershell
conda create -n hoanhphi-ocr python=3.10 -y
conda activate hoanhphi-ocr
pip install -r requirements.txt
```

Mở Jupyter từ thư mục gốc repository để notebook tự tìm được
`book_config.json`:

```powershell
jupyter notebook
```

NB2 chạy trên Kaggle và tự xử lý các package VLM cần thiết trong notebook.
Model weights và cache được lưu local, không đưa vào Git.

## Tool kiểm tra dịch âm của thầy

NB4 có thể chạy tool `SN-QN-alignment` để kiểm tra chéo Hán/Nôm và phiên âm.
Tool là thành phần tùy chọn của bước kiểm tra, không tự thay thế nội dung đã
sửa trong `review.xlsx`.

```powershell
git clone https://github.com/VongHaiYen11/SN-QN-alignment.git tools/SN-QN-alignment
```

Đặt hai file từ `dict.zip` của tool vào:

```text
tools/SN-QN-alignment/dict/
├── QuocNgu_SinoNom_TongHop3.csv
└── SinoNom_Similar_Dic_v2.csv
```

`tools/SN-QN-alignment/` và từ điển local đã được ignore.

## Chuẩn bị PDF từ GitHub Release

Hướng dẫn ngắn gọn cũng được đặt tại [`book/README.md`](book/README.md).
Thư mục `book/` giữ README này trên GitHub, còn PDF sách nguồn được tải về
local từ GitHub Release.

Sau khi tạo Release, upload asset:

```text
Sach_3000_cau_hoanh_phi_cau_doi_Han_Nom.pdf
```

Tải asset về thư mục `book/` của bản checkout local:

```text
book/Sach_3000_cau_hoanh_phi_cau_doi_Han_Nom.pdf
```

`book/` chỉ giữ `README.md` trong Git; PDF sách nguồn vẫn bị ignore để không bị
commit nhầm. Các notebook kiểm tra đường dẫn này thông qua `book_config.json`.

## Các phần của sách

Trang trong `book_config.json` là số trang PDF, bắt đầu từ 1; không phải số
trang in trên sách.

| Section | Trang PDF | Profile |
|---|---:|---|
| `hoanh_phi` | 37–58 | `hoanh_phi` |
| `cau_doi_nom` | 61–110 | `nom` |
| `cau_doi_han_tet` | 112–144 | `couplet` |
| `cau_doi_han_phong_canh` | 146–239 | `couplet` |
| `cau_doi_han_tu_duong` | 241–430 | `couplet` |
| `cau_doi_han_chuc_mung` | 431–702 | `couplet` |

## Output local

Kết quả của một phần nằm tại:

```text
outputs/hoanh_phi_3000/<section_id>/
├── 01_images/
├── 02_layout/
├── 03_crops/
├── 04_ocr_raw/
├── 05_voted/
├── 06_review/
├── 07_dong_hang/
├── 08_ppocrlabel/
├── 09_dich_am/
├── reports/
├── kaggle_upload/
└── <section_id>_submit.zip
```

Các thư mục này là artifact chạy local và không thuộc source public.

## Kiểm thử

Chạy từ thư mục gốc repository:

```powershell
python -m compileall -q hoanhphi_ocr tests
python -m pytest tests -q
```

Test tập trung vào layout, voting, giữ chỉnh sửa tay trong `review.xlsx`,
xuất dóng hàng, PPOCRLabel, submit ZIP và gộp NB6.

## Quy tắc dữ liệu chính

- Người dùng chỉ chỉnh các cột `*_final` và `drop` trong `review.xlsx`.
- NB4 xuất TSV/XLSX với bốn cột: `Hán | Phiên âm | Dịch nghĩa | Trang`.
- TSV không có dòng tiêu đề; XLSX có sheet `DONG_HANG` và `THONG_KE`.
- `Trang` là trang PDF đầu tiên của mục tương ứng.
- NB5 tạo ZIP có `manifest.json`, `review.xlsx`, `07_dong_hang/`,
  `08_ppocrlabel/` và ảnh trang.
- NB6 ở chế độ chuẩn chỉ nhận TSV bốn cột do NB5 mới tạo.
- `complete=False` chỉ là cờ cảnh báo về mức độ đầy đủ OCR/layout; ZIP vẫn có
  thể được tạo để kiểm tra hoặc gộp theo quyết định của người chạy.

Chi tiết contract nằm trong [docs/data_contract.md](docs/data_contract.md).

## Những gì không đưa lên GitHub

Các file local sau được ignore:

- PDF sách nguồn và model/cache. `Guideline.pdf` là tài liệu public nên được
  commit cùng repository.
- `outputs/`, `team_inbox/` và thư mục kết quả NB6.
- `problem.md`, `compact.md`, `scratchpad/` và ảnh ghi chú cá nhân.
- ZIP trung gian, file tạm và metadata Jupyter local.

Không commit token Kaggle/GitHub, cookie, API key hoặc thông tin tài khoản vào
notebook, source code hay tài liệu.
