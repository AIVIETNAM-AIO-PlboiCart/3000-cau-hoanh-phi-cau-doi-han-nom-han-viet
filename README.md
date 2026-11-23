# Dóng hàng Hán–Việt: 3000 câu hoành phi, câu đối Hán Nôm

Mỗi thành viên phụ trách **một hoặc vài phần** của sách (xem mục 3). Mỗi phần chạy qua 5 notebook, rồi gửi **1 file zip** cho nhóm trưởng; nhóm trưởng gộp bằng NB6.

```
 máy mình                 Kaggle               máy mình                                                  nhóm trưởng
NB1 ── zip crop ──▶ NB2 ── vlm_results.zip ──▶ NB1 (nhập) ──▶ NB3 ──▶ NB4 ⇄ (sửa review.xlsx) ──▶ NB5 ── <phần>_submit.zip ──▶ NB6
```

| Bước | Notebook | Chạy ở đâu | Cần đặt | Kết quả |
|---|---|---|---|---|
| 1 | `NB1_layout_local_raw_v01.ipynb` | máy mình | `SECTION_ID`, `PAGES` | crop + OCR local (Paddle, VietOCR) + zip cho Kaggle |
| 2 | `NB2_kaggle_raw_v01.ipynb` | Kaggle (GPU) | (không) | `vlm_results.zip` (SenOCR-Vi, SenOCR-Zh, Qwen) |
| 3 | `NB3_vote_review_v01.ipynb` | máy mình | `SECTION_ID` | `06_review/review.xlsx` để sửa tay |
| 4 | `NB4_dong_hang_dich_am_v01.ipynb` | máy mình | `SECTION_ID` | file dóng hàng 3 cột + kiểm tra chéo bằng tool thầy |
| 5 | `NB5_dong_goi_v01.ipynb` | máy mình | `SECTION_ID`, `OWNER` | `<SECTION_ID>_submit.zip` |
| 6 | `NB6_nhom_truong_v01.ipynb` | máy nhóm trưởng | (không) | thư mục nộp cả nhóm |

Notebook nào cũng tự tìm `book_config.json` nên mở từ thư mục dự án hoặc thư mục con đều được. Đã có sách PDF thì đặt đúng đường dẫn ghi trong `book_config.json` (`book/3000 câu hoành phi câu đối Hán Nôm.pdf`; `book/` không nằm trong git).

---

## 1. Môi trường

Dùng **conda env `nlp310` (Python 3.10)**. Máy của chủ dự án đã có sẵn tại `C:\Users\ACER\anaconda3\envs\nlp310`; chỉ cần mở Jupyter:

```powershell
conda activate nlp310
cd D:\NLP_3000CauHoanhPhiCauDoiHanNom
jupyter notebook
```

Trong Jupyter chọn kernel **Python 3 (nlp310)**. Mỗi notebook sẽ in cảnh báo nếu kernel không phải Python 3.10.

**Máy mới** (Anaconda Prompt, tại thư mục dự án):

```powershell
conda create -n nlp310 python=3.10 -y
conda activate nlp310
pip install -r requirements.txt
python -m ipykernel install --user --name nlp310 --display-name "Python 3 (nlp310)"
jupyter notebook
```

`requirements.txt` là file thư viện duy nhất (Windows 64-bit, PyTorch CPU; gồm PaddleOCR, VietOCR, `openpyxl`, `rapidfuzz`, `XlsxWriter`). NB2 chạy trên Kaggle và tự cài thư viện GPU của nó. Model/weights tải lần đầu cần Internet và được lưu ở `.cache/` (không chép vào zip). `pytest` không bắt buộc, chỉ người phát triển mới cần (`pip install pytest` rồi `python -m pytest tests -q`).

## 2. Tool của thầy (dùng ở NB4)

```powershell
git clone https://github.com/VongHaiYen11/SN-QN-alignment.git tools/SN-QN-alignment
```

Giải nén `dict.zip` của tool vào `tools/SN-QN-alignment/dict/` sao cho có đủ 2 file:

- `QuocNgu_SinoNom_TongHop3.csv`
- `SinoNom_Similar_Dic_v2.csv`

Cell 1 của NB4 (`check_tool`) báo còn thiếu gì. Cả thư mục `tools/SN-QN-alignment/` đã nằm trong `.gitignore`.

## 3. Chia việc theo phần

`book_config.json` khai báo các phần (trang là **số trang PDF, 1-based**, không phải số in trên giấy):

| `SECTION_ID` | Trang PDF | Loại (`profile`) |
|---|---|---|
| `hoanh_phi` | 37–58 | `hoanh_phi` |
| `cau_doi_nom` | 61–110 | `nom` |
| `cau_doi_han_tet` | 112–144 | `couplet` |
| `cau_doi_han_phong_canh` | 146–239 | `couplet` |
| `cau_doi_han_tu_duong` | 241–430 | `couplet` |
| `cau_doi_han_chuc_mung` | 431–702 | `couplet` |

Mỗi người đặt `SECTION_ID` của mình ở NB1–NB5. Nhận phần nào là làm trọn phần đó. Kết quả nằm riêng ở `outputs/hoanh_phi_3000/<SECTION_ID>/`:

```
outputs/hoanh_phi_3000/<SECTION_ID>/
├── 01_images/       ảnh trang (png + json)
├── 02_layout/       dòng, vùng, ảnh debug, overrides.json (sửa khung tay)
├── 03_crops/        ảnh crop từng vùng Hán / phiên âm / dịch nghĩa
├── 04_ocr_raw/      OCR thô theo model: paddle_han, vietocr, senocr_vi, senocr_zh, qwen (_stale/ = kết quả cũ bị thay)
├── 05_voted/        voted.jsonl, coverage_report.json (kết quả bầu chọn)
├── 06_review/       review.xlsx (file để sửa tay), _autofill.json, bản sao lưu
├── 07_dong_hang/    TSV + XLSX 3 cột (Hán | Phiên âm | Dịch nghĩa), validation_report.json
├── 08_ppocrlabel/   Label.txt + fileState.txt cho từng model và bản Final (03_ocr_Final)
├── 09_dich_am/      kết quả tool thầy (chỉ để kiểm tra, KHÔNG gửi nhóm trưởng)
├── reports/         coverage.json, crops.csv, kaggle_import.json
├── kaggle_upload/   zip crop gửi lên Kaggle
└── <SECTION_ID>_submit.zip   (sau NB5)
```

`outputs/` không nằm trong git.

**Cách đếm chỉ tiêu:** một dòng trong file nộp = **một vế** (một hàng chữ Hán/Nôm). Hoành phi = 1 dòng; câu đối = 2 dòng. Chỉ tiêu mỗi thành viên: **2000 dòng**.

## 4. NB1 — layout, crop, OCR local

1. Cell 5: đặt `SECTION_ID` (bắt buộc) và `PAGES` (ví dụ `range(37, 59)`; `range(a, b)` chạy tới b−1). Trang ngoài phần bị từ chối.
2. Chạy lần lượt: cell `prepare` (mục 2, tạo crop) → xem ảnh debug (mục 3, xanh lá = Hán/Nôm, tím = phiên âm, cam = Việt chưa rõ, đỏ = unknown) → OCR local (mục 5, `run_local`) → báo cáo + zip Kaggle (mục 6, `make_kaggle_zip`).
3. Sai khung thì sửa ở mục 4 (`OVERRIDE_UPDATES`) rồi chạy lại cell layout.
4. `OVERWRITE=False` nên chạy lại chỉ OCR crop còn thiếu; kết quả hợp lệ được giữ.

## 5. NB2 — Kaggle

1. Import NB2 vào Kaggle, Add Input là dataset chứa zip crop của NB1 (`kaggle_upload/`), bật GPU + Internet.
2. Cell cấu hình: `DRY_RUN=False`; chạy thử thì đặt `MAX_JOBS_PER_MODEL = 2`, sau đó `None`.
3. Run All, tải `vlm_results.zip`.
4. Quay lại NB1, cell **mục 7** (cuối): điền `KAGGLE_RESULTS_ZIP` rồi chạy (`import_kaggle_results`); hàm kiểm tra đúng sách/hash trước khi nhập, không ghi đè kết quả đã `done`.

## 6. NB3 — bầu chọn và `review.xlsx`

Đặt `SECTION_ID`, chạy lần lượt: độ phủ (`coverage`, xem còn crop nào thiếu OCR) → `vote_section` → `write_review`. Mở `06_review/review.xlsx` (sheet `REVIEW`).

**Quy tắc sửa:**

- Chỉ sửa 4 cột: `han_final`, `phien_am_final`, `viet_final`, `drop`. Ô **vàng** là ô sửa được; các cột khác bị ghi đè khi chạy lại.
- Ô **cam** ở cột `can_xem`: lọc cột này, xem các mục này **trước**, đối chiếu với ảnh `img_*`.
- `drop`: gõ `x` để loại cả mục (ảnh rác, số trang…).
- **Câu đối:** `han_final` mỗi vế một dòng (2 dòng trong ô); `phien_am_final` và `viet_final` ngăn 2 vế bằng dấu `;`.
- **Phần Nôm (`cau_doi_nom`):** bản đọc Quốc ngữ ghi vào `phien_am_final`; `viet_final` để trống.
- Sheet `GHI_CHU_BAN_DICH`: ghi chú lỗi bản dịch, được giữ qua các lần chạy.
- Sửa tay **không mất** khi chạy lại NB3/NB4 (tự điền lại, có bản sao lưu trong `06_review/`). **Đóng Excel trước khi chạy**; nếu file đang mở, notebook báo lỗi và không ghi đè.

## 7. NB4 — dóng hàng và kiểm tra dịch âm

Cell 1 kiểm tra tool thầy (mục 2). Các cell tiếp: `read_review` + `build_rows` (tách vế) → `write_parallel` (ghi `07_dong_hang/`, in `ok`, `n_rows`…) → `run_tool` + `annotate` → `write_review(..., tool=tool)` ghi kết quả vào 3 cột của `review.xlsx`:

- `tinh_trang_dich_am`: `khop` / `con_loi` / `bo_qua`
- `loi_dich_am`: chữ nào lệch (vế, vị trí chữ)
- `goi_y_tool`: chữ tool **đề xuất**, chỉ để tham khảo, **không bao giờ tự chép** vào `*_final`.

Tool chỉ là kiểm tra chéo; kết quả ở `09_dich_am/` không gửi nhóm trưởng.

**Vòng lặp:** lọc `tinh_trang_dich_am = con_loi` → so với ảnh → sửa `*_final` → **đóng Excel** → chạy lại NB4 **từ cell 2**. Dòng "Lần trước N mục còn lệch, lần này M." cho biết số lỗi giảm chưa.

| tinh_trang_dich_am | loi_dich_am | Bạn thấy trong ảnh | Việc cần làm |
|---|---|---|---|
| `khop` | (trống) | — | Không làm gì. |
| `con_loi` | vế 1, chữ 2: 鞏≠cùng | ảnh là 共 | OCR sai → sửa `han_final` thành 共. |
| `con_loi` | vế 1, chữ 1: 萱≠Huyền | ảnh in "Huyên" | Phiên âm OCR sai → sửa `phien_am_final`. |
| `con_loi` | vế 1, chữ 3: 不≠hất | sách in đúng như vậy (dị thể / từ điển tool thiếu) | Giữ nguyên; tool chỉ là kiểm tra chéo. |

## 8. NB5 — đóng gói

1. Cell 3: đặt `SECTION_ID` và `OWNER` (họ tên người phụ trách).
2. **Đóng `review.xlsx`**, rồi Run All. Notebook xuất lại dóng hàng từ `review.xlsx` mới nhất, tạo Label/fileState PPOCRLabel, cảnh báo nếu phần chưa đủ trang hoặc còn `con_loi` (vẫn đóng gói được).
3. Kết quả: `outputs/hoanh_phi_3000/<SECTION_ID>/<SECTION_ID>_submit.zip` gồm: `manifest.json`, `review.xlsx`, `07_dong_hang/` (TSV, XLSX, `pairs_with_keys.jsonl`, `validation_report.json`), `08_ppocrlabel/<model>/{Label.txt,fileState.txt}` (PaddleOCRV5, VietOCR, SenOCR-Vi, SenOCR-Zh, Qwen2.5-VL-7B, 03_ocr_Final), `images/` (ảnh trang jpg). **Không có** `09_dich_am/`.
4. Gửi file zip cho nhóm trưởng.

## 9. NB6 — nhóm trưởng gộp

1. Chép các `<SECTION_ID>_submit.zip` vào `team_inbox/`.
2. Chạy NB6 (chỉnh `N_MEMBERS`, `COPY_IMAGES` = `"all"` / `"final"` / `"none"` nếu cần). Gói `validation_ok` sai bị bỏ; hai gói cùng phần lấy gói mới hơn; thứ tự phần theo `book_config.json`.
3. Kết quả ở `Sach_3000_cau_hoanh_phi_cau_doi_Han_Nom/`:

```
Sach_3000_cau_hoanh_phi_cau_doi_Han_Nom/
├── 01_nguon/       PDF sách
├── 02_ocr_tho/     <Model>/ (PaddleOCRV5, VietOCR, SenOCR-Vi, SenOCR-Zh, Qwen2.5-VL-7B)
├── 03_ocr_Final/   Label.txt, fileState.txt, ảnh trang
├── 04_dong_hang/   ..._parallel.tsv, ..._parallel.xlsx (sheet DONG_HANG + THONG_KE)
└── 05_bao_cao/     *_clean.txt, thong_ke.json
```

`team_inbox/` và thư mục nộp đều nằm trong `.gitignore`.

## 10. Việc cần làm ngay cho hoành phi

16 crop ở **trang 44** chưa có OCR vì layout đã đổi (OCR cũ giữ ở `04_ocr_raw/_stale/`): 5 crop Hán (`r007, r010, r013, r016, r019`) và 11 crop Quốc ngữ (`r005, r006, r008, r009, r011, r012, r014, r015, r017, r018, r020`).

1. **NB1** với `SECTION_ID = "hoanh_phi"`, `PAGES = range(37, 59)`: chạy cell OCR local (mục 5; chỉ chạy crop còn thiếu), rồi cell báo cáo + `make_kaggle_zip` (mục 6) để tạo zip các job còn thiếu.
2. **NB2** trên Kaggle với zip đó, tải `vlm_results.zip`.
3. **NB1 mục 7**: điền `KAGGLE_RESULTS_ZIP`, chạy nhập kết quả.
4. Chạy lại **NB3 → NB4 → NB5** (sửa tay đã có được giữ nguyên).

## 11. Gỡ lỗi nhanh

- "Mở notebook từ thư mục có book_config.json": mở Jupyter từ thư mục dự án.
- File Excel đang mở → đóng Excel rồi chạy lại cell.
- NB4 báo thiếu tool: làm theo mục 2.
- Sửa khung tay: `02_layout/overrides.json` (xem NB1 mục 4). Tọa độ theo ảnh gốc, không theo ảnh debug thu nhỏ.
