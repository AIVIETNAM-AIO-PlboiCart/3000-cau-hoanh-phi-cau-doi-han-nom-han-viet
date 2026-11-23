# **HƯỚNG DẪN THỰC HIỆN PHẦN DÓNG HÀNG DỊCH ÂM**

*Lưu ý: Tài liệu này và tài nguyên tương ứng được sử dụng khi thực hiện dóng hàng chữ Hán-Nôm và dịch âm, nghĩa là mối quan hệ 1-1 giữ chữ Hán Nôm và chữ Quốc Ngữ. Công cụ này chỉ thực hiện dóng hàng, các bước sắp xếp bbox, tách câu người dùng cần tự thực hiện (nếu cần).*

Tài nguyên: 

* Từ điển: [dict.zip](https://drive.google.com/file/d/1LxObNhBszuq7elJtu8p4olpdZaJVrt-C/view?usp=sharing)   
* GitHub: [https\://github.com/VongHaiYen11/SN-QN-alignment](https://github.com/VongHaiYen11/SN-QN-alignment) 

# **1\. Hướng dẫn chung**

Sau khi hoàn thành các bước trước, chúng ta đã có **kết quả các bounding box (bbox)** và **các chữ Hán Nôm được OCR ra,** và **phần nội dung chữ Quốc ngữ** tương ứng với các chữ Hán Nôm đó. 

Qua quá trình làm, các bạn cũng có thể thấy các bbox có thể bị nhận diện sai/thiếu/thừa hay không đúng thứ tự (từ trên xuống dưới và từ trái sang phải theo cách viết chữ Hán xưa) và các chữ Hán Nôm có thể bị OCR ra sai/thiếu/thừa hay OCR ra đúng nhưng khác mã . Yêu cầu là **phát hiện và khắc phục các lỗi sai trên**. 

Cụ thể là ta sẽ áp dụng phương pháp Dóng hàng bằng giải thuật M.E.D (Levenstein) với cụ thể các bước như sau:

* Sắp xếp các box theo đúng thứ tự (phải qua trái, trên xuống): Dựa vào tọa độ (lưu ý đến độ lệch), ngoài ra nếu bbox chưa chính xác các bạn có thể điều chỉnh tay lại cho chuẩn.  
* Dóng hàng các box (box alignment) theo các câu dịch của chữ Quốc ngữ: Dựa vào chiều dài tương ứng của từng box với chiều dài câu QN.  
* **Dóng hàng từng chữ Hán Nôm được OCR ra với từng chữ QN tương ứng trong 1 box (char alignment):** Dựa vào giải thuật M.E.D Levenstein.   
  Trong đó, việc so sánh 2 chữ Hán Nôm (gọi là **s\_n**) và chữ Quốc ngữ (gọi là **q\_n**) cần dóng hàng được thực hiện bằng cách lấy phần giao giữa 2 tập S1 và S2, trong đó:  
* S1 \= {tập những chữ Hán Nôm có hình dáng tương đồng với **s\_n** (dùng từ điển SinoNom\_Similar\_Dic)} và  
* S2  \=  {tập những chữ Hán Nôm khả dĩ được dịch từ 1 chữ **q\_n** (dùng từ điển QuocNgu\_SinoNom\_Dic)}.

	Nếu chữ **s\_n ∈ S2** \=\> xem như đã OCR đúng.   
Nếu không, thực hiện xét 3 khả năng của phần giao:	  
	*a. Kết quả giao \= 1:* Đó chính là chữ OCR đúng và trùng với chữ QN tương ứng.  
*b. Kết quả giao \> 1:* Lấy chữ OCR có độ tương đồng cao nhất (từ trái sang phải) và chữ đó cũng được xem là OCR đúng.  
*c. Kết quả giao \= 0:* Không xác định. Đánh dấu lại và Xem đó là chữ OCR sai.  
**Ví dụ:** cặp chữ đầu tiên trong box đầu tiên, ta có:  
chữ “𤾓”có S1 \= {'𤾓','庹', '度', '税', '脣', '賡', '榥', '板', '𥝽', '釈', '椩', '𣈓', '棅', '𣌋', '梘', '磨', '稂', '𥟌', '庚', '佒', '算'}  
chữ “trăm” có S2 \= {啉, 林, 百,𤾓,𬃴, 󰭖, 󱦏}  
Kết quả giao S1\&S2 \= {𤾓} \=\> đây là chữ OCR đúng và trùng với chữ QN “trăm”

**Trong công cụ, ký tự \_ đánh dấu vị trí thiếu phần tử ở một phía khi căn chỉnh:**

* Trong Hán Nôm: thiếu một ký tự so với số tiếng Quốc ngữ.  
* Trong Quốc ngữ: thiếu một tiếng so với số ký tự Hán Nôm.

Một lưu ý khi áp dụng thì sẽ áp dụng trên 1 từ hoàn chỉnh chứ ko cắt nhỏ ra.

# **2\. Định dạng Input / Output**

## **2.1. Điều kiện đầu vào**

* **Tách câu:** Phải hoàn thành OCR/trích xuất, làm sạch văn bản, tách câu và ghép tương ứng câu/box trước khi chạy bước dóng hàng ký tự. **Không đưa nguyên trang chưa tách câu vào script.**  
* Mỗi dòng dữ liệu đầu vào tương ứng một cặp câu/đoạn Hán Nôm – Quốc ngữ đã ghép sơ bộ.  
* Cột Hán Nôm chứa nguyên chuỗi văn bản, ví dụ “古南交周號越裳”, KHÔNG phải mảng ký tự như \["古", "南", ...\]. Chương trình tự tách chuỗi thành từng ký tự.  
* Cột Quốc ngữ chứa nguyên câu dịch âm, các âm/từ phân cách bằng khoảng trắng.  
* **Làm sạch dữ liệu:** Loại bỏ dấu câu không tham gia đối sánh như , . \! ? và các dấu tương ứng trong bản Hán Nôm trước khi chạy, nhưng giữ bản văn sạch gốc để đối chiếu. **Không xóa các ký hiệu \[MASK\]** (thể hiện chữ mờ quá không nhận diện được, nếu có)**.**  
* Khi thực hiện dóng hàng, đối chiếu nội dung, nếu phát hiện bản dịch có sai khác so với bản Hán thì nên ghi chú lại tại file notes.xlsx với các cột: tên tác phẩm, câu Hán, câu Việt, lỗi (mô tả ngắn gọn lỗi), chỉnh sửa; **không được chỉnh sửa nội dung bản dịch.**

* **Định dạng đầu vào:** file .csv

## **2.2. Tệp và cột dữ liệu chạy chương trình**

| Trường | Ý nghĩa / yêu cầu |
| :---- | :---- |
| **ID (nếu có)** | Mã định danh của từng dòng, nếu người dùng dùng nó để định danh thông tin thì có thể thêm. |
| **HanNom** | Chuỗi Hán Nôm đã làm sạch, một câu hoặc một box mỗi dòng. |
| **DichAm** | Chuỗi dịch âm Quốc ngữ tương ứng, tách âm bằng dấu cách. |
| **Fallback (nếu có)** | Chuỗi kết quả dự phòng để đối chiếu khi chuỗi Hán Nôm chính không khớp. |
| **Bbox (nếu có)** | Tọa độ bbox từ nhận diện văn bia; giữ nguyên theo hệ tọa độ của ảnh nguồn. |

Trong đó:

* **HanNom:** có thể là phần text được tách ra trong sách hoặc là kết quả nhận diện OCR (trong trường hợp alignment là văn bia)  
* **DichAm:** là phần dịch âm thành chữ Quốc Ngữ của câu Hán Nôm ở cùng dòng  
* **Fallback**: chuỗi dự phòng, chẳng hạn như đối với 1 số văn bia, có tồn tại cả ảnh văn bia \+ nguyên văn Hán Nôm \+ dịch âm, thì phần nguyên văn Hán Nôm trong sách có thể xem là một nguồn Fallback  
* **BBox**: trong trường hợp gióng hàng với input là chữ Hán Nôm nhận diện trên ảnh văn bia. 

## **2.3. Kết quả dóng hàng và quy định bàn giao**

* **File .tsv:** mỗi cặp Hán–Việt nằm trên một dòng vật lý trong TSV, phân cách đúng một ký tự TAB  
* **File .xlsx:** sheet DONG\_HANG với các cột tương ứng với input, ít nhất phải có các cột là: HanNom, DichAm và Bbox (nếu là input văn bia)  
* **Tên khuyến nghị**: \<MA\_TAC\_PHAM\>\_parallel.tsv và \<MA\_TAC\_PHAM\>\_parallel.xlsx.

## **2.4. Các output bổ trợ** 

1. **File \_color.xlsx — hỗ trợ kiểm tra trực quan**

Có cùng tên cột và nội dung với bản thường, nhưng tô màu HanNom và DichAm theo từng vị trí:

| Màu | Ý nghĩa |
| ----- | ----- |
| **Đen** | Chữ chính khớp dịch âm theo từ điển |
| **Đỏ** | Không khớp hoặc có khoảng trống \_ |
| **Xanh lá** | Đã thay chữ bằng kết quả từ Fallback |
| **Xanh dương** | Đã thay chữ bằng chữ tương tự khớp từ điển |

**2\. File statistic.json — hỗ trợ thống kê và xử lý tự động**

Gồm ba phần:

* **definitions**: giải thích cách tính các chỉ số.  
* **summary**: tổng số dòng đầu vào, số dòng đã xử lý/bỏ qua, số vị trí căn chỉnh, số lỗi, số lần dùng Fallback/similarity và tỷ lệ khớp.  
* **rows**: thống kê từng dòng, kèm row\_index, ID và Bbox nếu có.

  Các chỉ số chính:

| Chỉ số | Ý nghĩa |
| ----- | ----- |
| **primary\_match\_count** | Số vị trí chữ chính khớp |
| **fallback\_count** | Số vị trí được sửa bằng Fallback |
| **similarity\_count** | Số vị trí được sửa bằng chữ tương tự |
| **hannom\_error\_count** | Số vị trí còn không khớp hoặc thiếu/thừa sau khi thử sửa |
| **fallback\_error\_count** | Số lỗi khi căn chỉnh riêng chuỗi Fallback với dịch âm; null nếu không có |
| **match\_rate** | Tỉ lệ vị trí khớp, gồm cả các vị trí được sửa thành công, chia tổng vị trí căn chỉnh |
| **mismatch\_rate** | Tỉ lệ vị trí vẫn không khớp hoặc thiếu/thừa sau xử lý. |

## **2.5. Cấu trúc thư mục nộp bài**

Đây chỉ là cấu trúc đề xuất, không nhất thiết thực tế phải hoàn toàn giống cấu trúc này:

\<MA\_DE\_TAI\>\_\<MA\_TAC\_PHAM\>  
├── 01\_nguon/  
│   ├── han-nom/  
│   └── quoc-ngu/  
├── 02\_ocr\_tho/  
│   ├── han-nom/  
│   └── quoc-ngu/  
├── 03\_text\_sach/  
│   ├── han-nom.txt   
│   └── quoc-ngu.txt  
└── 04\_dong\_hang/  
    ├── \<MA\_TAC\_PHAM\>\_parallel.tsv  
    ├── \<MA\_TAC\_PHAM\>\_parallel.xlsx

Tối thiểu phải có: 

1. File kết quả dóng hàng dạng TSV.  
2. File kết quả dóng hàng dạng Excel (\`.xlsx\`).  
3. File văn bản Hán và Việt đã làm sạch.  
4. Báo cáo số lượng cặp, số dòng Hán, số dòng Việt và kết quả tự kiểm tra.  
5. Thông tin nguồn tài liệu và công cụ xử lý.

**Nếu phát hiện sai khác bản dịch**, kèm **notes.xlsx** với các cột: tên tác phẩm, câu Hán, câu Việt, lỗi, chỉnh sửa (ghi đề xuất, không tự ý sửa bản dịch).

# **3\. Hướng dẫn sử dụng chương trình**

Thực hiện clone Repo Github được cung cấp và tải từ điển về để vào folder **/dict** trước khi thực hiện các bước dưới đây

## **3.1. Chuẩn bị môi trường và dữ liệu**

**Yêu cầu**: Python 3 (khuyến nghị từ 3.10), thực hiện chạy lần lượt các lệnh dưới đây:

macOS / Linux:

python \-m venv .venv  
source .venv/bin/activate  
python \-m pip install \-r requirements.txt

Windows PowerShell:

py \-3 \-m venv .venv  
.venv\\Scripts\\python.exe \-m pip install \-r requirements.txt

Kiểm tra thư viện sau khi cài (macOS/Linux):

python \-c "import pandas, numpy, yaml, xlsxwriter; print('Dependencies OK')"

Về phần dữ liệu input, thực hiện xem lại điều kiện ở mục 2.1 và 2.2.

## **3.2. Cấu hình YAML**

File YAML dùng để chỉ định dữ liệu đầu vào, từ điển, cách dóng hàng và vị trí lưu kết quả. Chỉ sửa giá trị sau dấu hai chấm (:), giữ nguyên tên khóa.

Ở đây chỉ liệt kê một số khóa mà người dùng có thể chỉnh sửa để phù hợp với nhu cầu sử dụng, còn lại nên để mặc định

* **dataset.input\_file:** đường dẫn đến CSV Input  
* **dataset.columns.sinonom\_column / quocngu\_column:** tên các cột tương ứng với dữ liệu Hán-Nôm và dữ liệu Quốc Ngữ trong file CSV được import vào. *Khuyến nghị: nên để giống với mục 2.2 ở trên.*  
* **dataset.columns.fallback\_column**: chỉ định cột dự phòng; đặt null nếu không sử dụng. *Khuyến nghị: nên để giống với mục 2.2 ở trên.*  
* **dataset.columns.id\_column:** chỉ định cột mã định danh. *Khuyến nghị: nên để giống với mục 2.2 ở trên.*  
* **dictionary.translation\_dict / similarity\_dict:** đường dẫn đến các từ điển được sử dụng trong quá trình dóng hàng.  
* **alignment.damaged\_tokens**: khai báo ký hiệu đánh dấu chữ mà người viết sách không đoán định được/ có mức hư hại nặng, ví dụ như \[MASK\].  
* **output.directory / filename / statistics\_filename:** đổi thư mục và tên file kết quả.   
* **quick\_test:** true → chỉ xử lý số dòng đặt ở test\_limit; false → xử lý toàn bộ.   
* **processing.verbose và show\_progress:** điều khiển thông báo trên Terminal.

Lưu ý: tên cột khai báo phải trùng chính xác với tiêu đề CSV. Đường dẫn cần phù hợp cấu trúc thư mục dự án. Tham khảo file YAML mẫu để xem cú pháp đầy đủ.

## **3.4. Các lệnh chạy chính**

Cú pháp chung, sau khi kích hoạt môi trường Python:

python align\_texts.py \<đường\_dẫn\_file\_config.yaml\>

Thay toàn bộ **\<đường\_dẫn\_file\_config.yaml\>** bằng đường dẫn đến file YAML của bạn.

Ví dụ dùng cấu hình mẫu:

python align\_texts.py configs/alignment\_configs/sample-config.yaml

Trên Windows, nếu chưa kích hoạt môi trường, dùng trực tiếp Python trong .venv:

.venv\\Scripts\\python.exe align\_texts.py \<đường\_dẫn\_file\_config.yaml\>

Sao chép cấu hình (tùy chọn):

Chỉ cần sao chép nếu muốn tạo cấu hình riêng từ mẫu. Sau khi sao chép, chỉnh đường dẫn dữ liệu và tùy chọn trong file mới, rồi truyền đường dẫn file đó vào lệnh chạy ở trên.

macOS/Linux:

cp configs/alignment\_configs/sample-config.yaml configs/alignment\_configs/my\_alignment.yaml

Windows PowerShell:

Copy-Item configs/alignment\_configs/sample-config.yaml configs/alignment\_configs/my\_alignment.yaml

## **3.5. Kiểm tra kết quả và xuất file bàn giao**

Thực hiện kiểm tra kết quả được lưu ở **output.directory,** kiểm tra và chỉnh sửa theo đúng điều kiện và những tệp tin cần thiết để nộp bài được mô tả ở mục 2.3.

