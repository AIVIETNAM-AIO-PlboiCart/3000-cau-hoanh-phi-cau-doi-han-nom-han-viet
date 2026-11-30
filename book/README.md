# PDF sách nguồn

Thư mục này là vị trí local để các notebook đọc PDF sách nguồn. PDF không được
commit vào repository; hãy tải asset từ GitHub Release rồi đặt đúng tên:

```text
book/Sach_3000_cau_hoanh_phi_cau_doi_Han_Nom.pdf
```

Tải bản mới nhất:

[Download PDF từ GitHub Release](https://github.com/AIVIETNAM-AIO-PlboiCart/3000-cau-hoanh-phi-cau-doi-han-nom-han-viet/releases/latest/download/Sach_3000_cau_hoanh_phi_cau_doi_Han_Nom.pdf)

Hoặc chạy PowerShell từ thư mục gốc repository:

```powershell
Invoke-WebRequest `
  -Uri "https://github.com/AIVIETNAM-AIO-PlboiCart/3000-cau-hoanh-phi-cau-doi-han-nom-han-viet/releases/latest/download/Sach_3000_cau_hoanh_phi_cau_doi_Han_Nom.pdf" `
  -OutFile "book/Sach_3000_cau_hoanh_phi_cau_doi_Han_Nom.pdf"
```

Sau khi tải, kiểm tra `book_config.json` để bảo đảm đường dẫn PDF và các khoảng
trang của từng section phù hợp với bản sách đang dùng.
