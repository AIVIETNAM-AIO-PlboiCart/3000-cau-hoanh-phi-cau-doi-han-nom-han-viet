# OCR raw — 3000 hoành phi, câu đối Hán Nôm

Mở **`NB1_layout_local_raw_v01.ipynb`**, chọn kernel Python 3.10 và chạy các cell theo thứ tự.
Notebook lấy ảnh trang, tìm dòng, tạo crop Hán/Nôm và Quốc ngữ, chạy Paddle/VietOCR,
rồi tạo ZIP công việc cho `NB2_kaggle_raw_v01.ipynb` trên Kaggle. Chưa thực hiện voting hay dóng hàng cuối cùng.

## Môi trường

Môi trường Python 3.10 nằm riêng tại `D:\NLP_3000_cau\.venv`. Thư viện, kernel và cache của dự án được cài/lưu trong thư mục này và `.cache/` của dự án.

Môi trường đã được cài đặt. Mở Jupyter trực tiếp bằng PowerShell:

```powershell
cd D:\NLP_3000_cau
.\.venv\Scripts\python.exe -m jupyter notebook
```

Trong danh sách file của Jupyter, chọn `NB1_layout_local_raw_v01.ipynb` để chạy local.

Chọn kernel **NLP 3000 cau (.venv)**. Cell đầu NB01 kiểm tra kernel thực sự dùng `.venv` của dự án; chọn nhầm môi trường sẽ dừng với hướng dẫn.
Kernel được đăng ký trong `.venv/share/jupyter/kernels/`, không cần đăng ký vào thư mục user.
Không cần activate môi trường bằng tay. `requirements.txt` là file thư viện duy nhất, ghim phiên bản cho môi trường local Windows 64-bit, Python 3.10 và PyTorch CPU.

**Thành viên cài trên máy mới:** cài Python 3.10 64-bit, mở PowerShell tại thư mục dự án rồi chạy:

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m ipykernel install --sys-prefix --name nlp-3000-cau --display-name "NLP 3000 cau (.venv)"
.\.venv\Scripts\python.exe -m jupyter notebook
```

Tất cả thư viện local, gồm PaddleOCR, VietOCR và PyTorch CPU, được cài từ file này.
NB02 chạy trên Kaggle và có cell cài thư viện riêng phù hợp môi trường GPU của Kaggle.

Cell cài đặt trong notebook mặc định tắt. Model/config lần đầu có thể cần Internet.
Không chép môi trường, cache hoặc weights vào gói bàn giao OCR.

## Cấu hình quan trọng

`book_config.json` khai báo nguồn PDF, các phần theo số trang PDF (1-based), output và model.
Đã đối chiếu ranh giới các phần và bỏ trang chỉ có tiêu đề/ảnh minh họa tại ranh giới. `excluded_pages` ghi các trang bị loại. Các trang bên trong vẫn cần kiểm tra debug.

Ví dụ cấu hình lượt chạy trong notebook:

```python
SECTION_ID = None
PAGES = [37, 112, 113]
DETECTOR = "paddle"
LATIN_ROLE_POLICY = "typography"
OVERWRITE = False
RUN_LOCAL_OCR = True
PADDLE_MODEL_CACHE = str(ROOT / ".cache" / "paddlex")
```

Notebook chỉ dùng cache trong dự án; không dò tìm môi trường hoặc cache ở thư mục dự án khác.
VietOCR dùng `vgg_transformer`, tải YAML/weights vào `.cache/vietocr/`; có thể đặt `VIETOCR_WEIGHTS` trỏ `.pth` có sẵn.

## Phân vùng và ảnh debug

- `paddle`: PP-OCRv5 mobile detector + hai bộ nhận dạng Hán/Latin trên toàn trang để xác định sơ bộ loại dòng. Ngưỡng nhận dạng bằng 0 để giữ cả dòng khó; nhãn script là heuristic.
- `geometry`: preview hình học không cần model. Crop có nhãn provisional, mặc định bị chặn OCR chính thức và ZIP Kaggle.
- `typography` (mặc định): đo độ nghiêng nét chữ trên ảnh dòng Quốc ngữ, ưu tiên phiên âm in nghiêng và dịch nghĩa chữ đứng. Kiểm tra thứ tự nghiêng -> đứng trong mỗi mục; vùng không rõ hoặc thứ tự bất thường vẫn `quoc_ngu_pending`. Đây là heuristic, cần xem debug, chưa phải ground truth. Không dựa vào metadata font của PDF scan.
- `conservative`: giữ các dòng phiên âm và dịch trong cùng crop `quoc_ngu_pending`. Toàn bộ chữ vẫn được OCR và giữ nguyên xuống dòng.
- `heuristic`: tách dự kiến phiên âm/dịch theo số dòng/khoảng cách. Nhãn cần được kiểm tra; không phải ground truth.
- Phần Nôm: nguyên văn có nhãn `nom`, bản đọc Quốc ngữ lưu dưới `viet` với cờ `nom_reading_quoc_ngu`; không tạo phiên âm Hán–Việt giả.
- Các phần nối qua trang dùng chung `item_id` của trang bắt đầu mục. `continuation_of` lưu mã mục được nối; `continuation_status=inferred` và flag `continuation_needs_review` nhắc kiểm tra suy luận bố cục. OCR vẫn chạy riêng từng crop.
- Không lọc watermark bằng ngưỡng làm trắng của sách cũ. Không loại dòng trùng liên tiếp vì có thể là lặp hợp lệ.
- Nếu thấy đường kẻ chú thích cuối trang, giữ phần bên dưới thành crop `auxiliary_candidate` riêng; không để chú thích làm đổi trạng thái mục chính nối trang. Đây là gợi ý cần xem ảnh, không tự loại nội dung.

Mở `02_layout/debug/page_XXXX.png` và `02_layout/regions/page_XXXX.json`.
File JSON chứa mã dòng, tọa độ trên ảnh gốc, giả thuyết OCR và các vùng đã tạo.
Sửa trong `02_layout/overrides.json` (notebook có cell và ví dụ):

```json
{
  "pages": {
    "59": {"skip": true, "reason": "Ảnh minh họa"},
    "37": {"line_scripts": {"l001": "cjk"}, "ignore_lines": []}
  }
}
```

Có thể thay toàn bộ `regions` bằng các khung thủ công. Dòng chưa được phủ sẽ được giữ thành crop unknown.
Overrides dùng tọa độ ảnh gốc, không dùng tọa độ ảnh debug đã thu nhỏ.
Không có bước tự động chứng minh đã phát hiện hết chữ trong ảnh: ảnh debug cần kiểm tra, nhất là ảnh, chú thích, chữ mờ và vế dài.

Tên ảnh và JSON raw bắt đầu bằng `item_id`, sau đó là trang chứa crop, số crop và loại nội dung:

```text
p0037_i007__p0037_r019_han.png
p0037_i007__p0037_r020_phien_am.png
p0037_i007__p0038_r001_viet.png
```

Ba file trên cùng mục `p0037_i007`, dù phần dịch ở trang 38. JSON OCR của từng model dùng cùng tên gốc với đuôi `.json`.
`page_item_id` lưu mã cục bộ theo trang để truy vết. `item_id` là mã dùng để gom mục và dóng hàng.

Nếu nối trang bị đoán sai, sửa `02_layout/overrides.json`, rồi chạy lại cell layout từ trang sửa đến các trang sau đã chuẩn bị:

```json
{"pages": {"38": {"continuation": false}}}
```

`false` mở mục mới ở đầu trang. Để chỉ định mục tiếp nối, dùng `"continuation": "p0037_i007"`.
Với `regions` thủ công, đặt cùng `item_id` cho các phần thuộc một mục; trạng thái mục cuối vẫn được truyền sang trang kế tiếp.

## Raw local và chạy tiếp

- `paddle_han`: `PP-OCRv5_mobile_rec`, vùng Hán/Nôm/unknown.
- `vietocr`: `vgg_transformer`, vùng phiên âm/Việt/Quốc ngữ chưa rõ/unknown.
- Mỗi crop/model tạo một JSON trong `04_ocr_raw/<model>/`.
- `text_raw` giữ đầu ra model, xuống dòng; `text` là bản sao phục vụ giao tiếp, không phải bản sửa.
- JSON có tọa độ, hash ảnh, model, identity, trạng thái và lỗi/thời gian.
- `done` là có kết quả, không bảo đảm chính xác. `needs_review` dùng cho đầu ra rỗng/ký tự lỗi. `failed` ghi lỗi thực thi.
- Chạy tiếp bỏ qua raw đúng hash/config và có `done`. Crop/model thay đổi làm kết quả cũ hết hiệu lực, bản cũ giữ trong `_stale/`.
- Sau 3 lỗi liên tiếp của một model, dừng model đó, giữ kết quả đã chạy; báo cáo vẫn thể hiện các job còn thiếu.
- Chuẩn bị các trang theo thứ tự từ đầu phần hoặc từ nơi đã có layout trang trước. Nếu thiếu trang trước, báo cáo có `missing_previous_pages`; OCR và ZIP sẽ yêu cầu bổ sung ngữ cảnh để tránh xuất mã mục chưa xác định. Nếu state trang trước đổi, `context_changed_pages` yêu cầu chạy lại layout trang sau.

## ZIP cho Kaggle

ZIP có `manifest.json`, `crops.jsonl` và `crops/*.png`, dùng schema **`crop-jobs-v1`**.
**Dùng `NB2_kaggle_raw_v01.ipynb` của dự án này. NB2 v08 của Châu bản không đọc được ZIP này.**

Model giữ nguyên:

| Model | Vùng |
|---|---|
| `VietAlphaLabs/SenOCR-Zh` | Hán/Nôm; unknown để đối chiếu |
| `VietAlphaLabs/SenOCR-Vi` | Phiên âm, Việt, Quốc ngữ chưa rõ; unknown |
| `Qwen/Qwen2.5-VL-7B-Instruct` | Tất cả vùng |

NB02 giữ `identity`, `crop_sha256`, `model`, `crop_id`, `item_id` và thông tin nối trang trong từng kết quả `<model>/<crop_id>.json`.
ZIP mới có `crop_naming=item-id-v1`; cần dùng NB02 cập nhật cùng phiên bản với NB01. Identity ràng buộc cả `crop_id` và `item_id`.
`status=done` chỉ dùng khi không bị truncate/lỗi; hết giới hạn token được tăng ngân sách và thử lại, chưa đủ thì giữ `truncated`.
Model commit thực tế (khi thư viện cung cấp), phiên bản thư viện, prompt và cấu hình suy luận được lưu để truy vết.

## Chạy NB02 trên Kaggle

1. Tạo dataset từ ZIP do NB01 xuất. Import `NB2_kaggle_raw_v01.ipynb` vào notebook Kaggle.
2. Add Input dataset crop, bật **GPU + Internet**. Notebook tự chứa runtime, không cần upload `hoanhphi_ocr/`.
3. Giữ `DRY_RUN=False`. Có thể đặt `MAX_JOBS_PER_MODEL=2` để chạy mẫu trước, sau đó `None` để chạy tiếp.
4. Run All. Nếu có yêu cầu restart sau khi cài Transformers, Restart kernel rồi Run All lại.
5. Tải `vlm_results.zip` từ Output/FileLink. Checkpoint được cập nhật mỗi 10 crop và sau mỗi model.

Nếu input có nhiều gói NB01, notebook in các đường dẫn và yêu cầu điền `BUNDLE_PATH`; không tự chọn gói đầu tiên.
Có thể dùng T4 x2 như pipeline cũ, nhưng các model chạy **lần lượt trên GPU 0**, không sử dụng tổng VRAM hai GPU.
SenOCR giữ cách chạy FP16/cache và fallback FP32 từ pipeline nhóm. Chất lượng FP16 trên sách này cần kiểm tra thực tế.
Giao diện suy luận được đối chiếu với [SenOCR-Vi](https://huggingface.co/VietAlphaLabs/SenOCR-Vi),
[SenOCR-Zh](https://huggingface.co/VietAlphaLabs/SenOCR-Zh), [Qwen](https://huggingface.co/Qwen/Qwen2.5-VL-7B-Instruct).

**Chạy tiếp:** Add Input thêm dataset chứa `vlm_results.zip` cũ, hoặc thư mục raw đã giải nén.
Chỉ raw done khớp nguồn, ảnh, identity, cấu hình và phiên bản thư viện được dùng lại. Failed/truncated/needs_review sẽ được thử lại.
Notebook lưu mỗi crop ngay; nếu dừng tương tác bằng interrupt, vẫn cố đóng gói. Kernel bị kill/reset đột ngột chỉ còn ZIP checkpoint gần nhất.
Nếu cần giữ checkpoint qua phiên, tải ZIP hoặc lưu Output thành dataset trước khi tắt phiên.

**Nhập về NB01:** dùng cell cuối mới thêm trong NB01, hoặc:

```python
from hoanhphi_ocr import import_kaggle_results
import_kaggle_results(project, r"D:\Downloads\vlm_results.zip")
```

Hàm kiểm tra nguồn, ảnh và identity; từ chối kết quả lẫn sách/crop cũ, không ghi đè raw done hiện có mặc định.
Có thể chép gộp thủ công ba thư mục model vào `04_ocr_raw/`, nhưng dùng hàm nhập sẽ kiểm tra thêm trạng thái và hash ảnh hiện tại.

**Dry run trên CPU:** đặt `DRY_RUN=True` để kiểm tra ZIP, routing và checkpoint mà không tải model hoặc tạo raw giả.
Đây không phải phép đo chất lượng/suy luận GPU.

## Thành phần cần giữ

- Hai notebook: chạy OCR local và Kaggle.
- `hoanhphi_ocr/`: module NB01 sử dụng; NB02 đã nhúng code để chạy độc lập.
- `book_config.json`, `requirements.txt` và README.
- `book/`, `docs/`: sách nguồn và guideline.
- `.venv/`, `.cache/`, `outputs/`: môi trường, model và kết quả OCR.
