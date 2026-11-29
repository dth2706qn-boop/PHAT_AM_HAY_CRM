# BÁO CÁO KIỂM THỬ – PHIÊN BẢN CUỐI 17/11/2026

## 1. Môi trường

- Python 3.13
- Django 5.2.19
- SQLite
- Các bộ test chạy riêng theo ứng dụng để thu được kết quả độc lập.

## 2. Kết quả kiểm thử tự động

**98/98 PASS**

| Nhóm | Số test | Kết quả |
|---|---:|---|
| `apps.accounts` + `apps.pronunciation` | 13 | PASS |
| `apps.care` | 19 | PASS |
| `apps.crm` + `apps.learning` | 24 | PASS |
| `apps.training` | 21 | PASS |
| `apps.students` | 6 | PASS |
| `apps.portal` | 10 | PASS |
| `apps.feedback` | 5 | PASS |
| **Tổng** | **98** | **PASS** |

### Các kiểm thử nghiệp vụ mới trong đợt chốt

- Học viên chỉ mở hội thoại dịch vụ với CSKH; không tự chọn luồng chat với Trợ giảng.
- Học viên không tạo Ticket trực tiếp; Ticket phải do nhân viên tạo.
- CSKH tạo Ticket học tập từ hội thoại hiện tại và bàn giao cho Trợ giảng được phân công.
- Trợ giảng không xem được Ticket chưa được giao cho mình.
- Sau khi được giao Ticket học tập, Trợ giảng có thể xem và gửi tin nhắn trong hội thoại nguồn; tin nhắn vẫn nằm cùng Conversation.
- Trợ giảng không được tạo Ticket dịch vụ.
- Care Activity chỉ cho CSKH ghi nhận hoạt động chăm sóc ngoài chat; Trợ giảng bị chặn khỏi trang nhật ký.
- CSKH không thể mở lớp bằng cách POST trực tiếp; Service `open_class` chỉ chấp nhận Quản lý.

## 3. Kiểm tra cấu hình và dữ liệu

| Kiểm tra | Kết quả |
|---|---|
| `python manage.py check` | `System check identified no issues (0 silenced).` |
| `python manage.py makemigrations --check --dry-run` | `No changes detected` |
| `python -m compileall apps config` | Hoàn tất, không lỗi cú pháp |
| SQLite `PRAGMA integrity_check` | `ok` |
| SQLite `PRAGMA foreign_key_check` | Không có vi phạm |
| Số bản ghi Assignment trong DB kèm ZIP | 3 |
| Cột `assignment.instructions` | Có |

## 4. Phạm vi chưa kiểm thử trong lần cuối

- Không chạy lại toàn bộ E2E browser trong lần cập nhật Care này.
- Không thử gửi/nhận Messenger với Meta Page thật; phụ thuộc HTTPS công khai và cấu hình ứng dụng Meta.
- Không kiểm tra giao diện trên Safari/Firefox và thiết bị thật.
- Không kiểm thử tải đồng thời nhiều người dùng; SQLite không phù hợp khóa dòng khi nhiều giao dịch đồng thời.
- Mẫu giao diện chat “Hồng” không nằm trong ZIP được cung cấp nên không thể xác nhận độ giống từng pixel.

## 5. Cách chạy lại

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test apps.accounts apps.pronunciation
python manage.py test apps.care
python manage.py test apps.crm apps.learning
python manage.py test apps.training
python manage.py test apps.students
python manage.py test apps.portal
python manage.py test apps.feedback
```

Tổng số test theo từng nhóm: 98.
