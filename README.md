# Hệ thống CRM quản lý Hành trình Khách hàng và Học viên – Phát Âm Hay

Ứng dụng Web CRM tự phát triển bằng **Python 3.13 + Django 5.2 LTS + SQLite + Bootstrap 5** (không dùng CRM có sẵn).
Phiên bản **22/11/2026** (nâng cấp trên bản đồng bộ 11/2026, không viết lại):

- Tài khoản dùng `django.contrib.auth.User`; vai trò là Django Group `ADMIN`, `CSKH`, `TEACHER`, `TA`, `STUDENT`; hồ sơ nhân sự ở bảng `STAFF`.
- Hai giao diện: **Giao diện Quản lý** (menu theo vai trò) và **Cổng Học viên** `/hoc-vien/`.
- Mới: **Đánh giá đầu vào** CSKH ↔ Giáo viên (file ghi âm/tài liệu, kết quả, lịch sử); **Facebook Messenger hai chiều** qua Graph API (nhận webhook chống trùng, trả lời trực tiếp từ CRM, trạng thái gửi/nhận, kiểm tra cửa sổ 24 giờ); **sửa nhật ký tư vấn có lịch sử**; buổi học do Giáo viên phụ trách quản lý, link phòng riêng từng buổi, **bài tập gắn đúng buổi**, chấm điểm; bảng 10 dòng/trang, sắp xếp tăng/giảm theo cột.
- Care gồm **Hội thoại** và **Yêu cầu hỗ trợ (Ticket)**; `CARE_ACTIVITY` là bảng lưu trữ cũ (legacy), không còn màn hình.

Phạm vi: CRM (không phải LMS) · không AI · không thanh toán trực tuyến · không chấm điểm tự động · bài nộp học viên lưu link Google Drive/Cloud; file đánh giá đầu vào lưu trong `media/` và chỉ tải qua trang có kiểm tra quyền.

Tài liệu: `docs/AUDIT_REPORT_2026-11-22.md` (kiểm toán & thay đổi) · `docs/TEST_REPORT_2026-11-22.md` (kiểm thử) · `FACEBOOK_META_SETUP_GUIDE.md` (kết nối Fanpage) · `docs/ERD/` · `docs/DFD/` · `docs/UI/` · `docs/TRACEABILITY/` · `docs/DATA_FLOW_DIAGRAM_v2.docx`, `docs/ERD_v2.docx`.

---

## 1. Cần cài trước

| Phần mềm | Phiên bản | Kiểm tra |
|---|---|---|
| Python | 3.10 trở lên (đã chạy thử với 3.13) | `python --version` (Windows) / `python3 --version` (macOS) |
| Git | bất kỳ | `git --version` |
| Visual Studio Code | bản mới | Cài extension **Python** (Microsoft) |

> Windows: khi cài Python nhớ tích **"Add python.exe to PATH"**.

---

## 2. Cách chạy cụ thể (từng bước)

### Bước 1 – Mở project trong VS Code
Giải nén `PHAT_AM_HAY_CRM.zip` (hoặc `git clone <link-repo>`), rồi: **VS Code → File → Open Folder… → chọn thư mục `PHAT_AM_HAY_CRM`**.
Mở Terminal trong VS Code: menu **Terminal → New Terminal**. Mọi lệnh bên dưới gõ trong terminal này.

### Bước 2 – Tạo môi trường ảo (Virtual Environment)

**Windows (PowerShell):**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```
> Nếu báo lỗi "running scripts is disabled": chạy `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` (chọn Y), rồi chạy lại dòng Activate.
> Dùng Command Prompt (cmd) thì gõ `.venv\Scripts\activate.bat`.

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

Kích hoạt thành công thì đầu dòng lệnh có chữ `(.venv)`.
Trong VS Code: `Ctrl+Shift+P` → **Python: Select Interpreter** → chọn interpreter có `.venv`.

### Bước 3 – Cài thư viện
```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### Bước 4 – Kiểm tra cấu hình Django
```bash
python manage.py check
```
Kết quả đúng: `System check identified no issues (0 silenced).`

### Bước 5 – Chuẩn bị database
ZIP có sẵn `db.sqlite3` đã `migrate` và nạp dữ liệu demo. Khi nhận bản cập nhật sau này, **sao lưu `db.sqlite3` trước**, rồi chạy:
```bash
python manage.py migrate
python manage.py showmigrations   # tất cả có dấu [X]
```
Các migration mới chỉ thêm bảng/cột (cột cũ giữ nguyên dữ liệu). Muốn dùng database khác: đặt biến `DJANGO_SQLITE_NAME` (ví dụ `$env:DJANGO_SQLITE_NAME = "db_test.sqlite3"` trên PowerShell, `export DJANGO_SQLITE_NAME=db_test.sqlite3` trên macOS/Linux).

### Bước 6 – Nạp dữ liệu demo (khuyến nghị)
```bash
python manage.py seed_demo
```
Lệnh có thể chạy lại: nếu bộ tài khoản DEMO đã tồn tại, lệnh sẽ đồng bộ bổ sung danh mục khóa học/lộ trình còn thiếu thay vì thoát ngay; các lớp, học viên, bài tập và bài nộp demo đã có sẽ được tái sử dụng để tránh tạo trùng. Dữ liệu học viên/lớp/bài tập có tiền tố `[DEMO]`; tên khóa học giữ nguyên tên công bố trên website Phát Âm Hay.

Danh mục được nạp gồm 8 khóa: Phát Âm Nền Tảng, Phát Âm Trung Cấp, Phát Âm Cao Cấp, Nói Tự Nhiên và Lưu Loát, Luyện CAMBRIDGE và Phát Âm cho bé, Phát Âm Level A1, A2 và B1. Chương trình bài học lưu theo các giai đoạn/module mà website công bố; không tự tạo chi tiết cho các buổi mà nguồn chưa công bố. Với ba khóa người lớn có thông tin 60 giờ nhưng không nêu số buổi, dữ liệu demo quy đổi tạm 40 buổi x 90 phút; khóa Nói Lưu Loát cũng tạm dùng quy đổi này vì website không nêu thời lượng. Đây là giả định demo, không phải lịch chính thức. Cambridge 156 buổi là phép tính từ 3 buổi/tuần trong 52 tuần. Học phí để 0 khi website không công bố mức cố định; riêng Junior B1 dùng giá ưu đãi 8.900.000đ đang hiển thị tại thời điểm đối chiếu. Giá 0 được hiểu là chưa có giá cố định được công bố, không có nghĩa là miễn phí.
Nguồn danh mục và lộ trình: [Nhóm người lớn](https://phatamhay.com/khoa-hoc-phat-am-nguoi-lon/), [Nền tảng](https://phatamhay.com/khoa-hoc-phat-am-nen-tang/), [Trung cấp](https://phatamhay.com/khoa-hoc-phat-am-trung-cap/), [Cao cấp](https://phatamhay.com/khoa-hoc-phat-am-cao-cap/), [Nói lưu loát](https://phatamhay.com/khoa-luyen-noi-luu-loat/), [Cambridge](https://phatamhay.com/luyen-thi-movers-flyers/), [Junior A1](https://phatamhay.com/khoa-thieu-nhi-junior-pronunciation-a1/), [Junior A2](https://phatamhay.com/khoa-thieu-nhi-junior-pronunciation-a2/), [Junior B1](https://phatamhay.com/khoa-thieu-nhi-junior-pronunciation-b1/). Học phí `0` trong dữ liệu demo được hiểu là chưa có giá cố định được công bố, không có nghĩa là khóa học miễn phí; trang chi tiết khóa học hiển thị “Chưa công bố – liên hệ tư vấn”.

| Tài khoản | Mật khẩu | Vai trò | Vào trang |
|---|---|---|---|
| `demo_admin` | `Demo@12345` | Quản lý trung tâm (superuser) | `/dashboard/`, Django Admin tại `/admin/` (gõ trực tiếp, không có trên menu) |
| `demo_cskh` | `Demo@12345` | CSKH | `/dashboard/` |
| `demo_gv` | `Demo@12345` | Giáo viên | `/dashboard/` |
| `demo_ta` | `Demo@12345` | Trợ giảng | `/dashboard/` |
| `demo_gv2` | `Demo@12345` | Giáo viên **không** được phân công (kiểm tra phân quyền) | `/dashboard/` |
| `demo_nghiviec` | `Demo@12345` | Nhân sự đã nghỉ – **không đăng nhập được** (kiểm tra phân quyền) | – |
| `demo_hv` | `Demo@12345` | Học viên demo khóa Phát Âm Nền Tảng | `/hoc-vien/` |
| `demo_hv_adult_a1` | `Demo@12345` | Học viên demo Phát Âm Nền Tảng (bổ sung) | `/hoc-vien/` |
| `demo_hv_adult_a2b1` | `Demo@12345` | Học viên demo Phát Âm Trung Cấp | `/hoc-vien/` |
| `demo_hv_adult_b1b2` | `Demo@12345` | Học viên demo Phát Âm Cao Cấp | `/hoc-vien/` |
| `demo_hv_adult_b2c1` | `Demo@12345` | Học viên demo Nói Tự Nhiên và Lưu Loát | `/hoc-vien/` |
| `demo_hv_kids_cambridge` | `Demo@12345` | Học viên demo Cambridge | `/hoc-vien/` |
| `demo_hv_kids_a1` | `Demo@12345` | Học viên demo Junior A1 | `/hoc-vien/` |
| `demo_hv_kids_a2` | `Demo@12345` | Học viên demo Junior A2 | `/hoc-vien/` |
| `demo_hv_kids_b1` | `Demo@12345` | Học viên demo Junior B1 | `/hoc-vien/` |

### Bước 7 – (Không dùng demo) Tạo tài khoản quản trị đầu tiên
```bash
python manage.py createsuperuser
```
Sau đó đăng nhập `/admin/`: tạo **Staff** (nhân sự) gắn với tài khoản và thêm tài khoản vào Group `ADMIN`. Các nhân sự khác tạo tại **Nhân sự & tài khoản** (`/staff/new/`, chỉ Quản lý).

### Bước 8 – Chạy server
```bash
python manage.py runserver
```
Mở trình duyệt:

| Địa chỉ | Nội dung |
|---|---|
| http://127.0.0.1:8000/ | Đăng nhập → nhân sự vào Tổng quan theo vai trò, học viên vào Cổng Học viên |
| http://127.0.0.1:8000/hoc-vien/ | Cổng Học viên |
| http://127.0.0.1:8000/admin/ | Django Admin (Quản lý: nhập liệu, Group, tài khoản) |

Dừng server: `Ctrl + C`. Lần sau chỉ cần: mở terminal → kích hoạt `.venv` (Bước 2, dòng thứ 2) → `python manage.py runserver`.

Màn hình nghiệp vụ (menu hiện theo vai trò): Lead `/crm/`, Đánh giá đầu vào `/crm/assessments/`, Tin nhắn Facebook `/crm/facebook/`, Học viên 360° `/students/`, Khóa học `/training/courses/`, Lớp học `/training/`, Đăng ký & danh sách chờ `/training/enrollments/`, Bài tập `/learning/`, Chấm bài `/feedback/`, Danh mục lỗi `/pronunciation/`, Yêu cầu hỗ trợ `/care/`, Hội thoại `/care/conversations/`, Báo cáo `/dashboard/reports/`, Nhân sự `/staff/`. Xem ảnh từng màn hình ở `docs/UI/README.md`.

Trong VS Code cũng có thể bấm **Run and Debug (Ctrl+Shift+D) → "Django: runserver"**.

### Bước 9 – Chạy kiểm thử
```bash
python manage.py test
```
Kết quả ngày 22/11/2026: **136 test, tất cả đạt** (khoảng 2–3 phút). Chi tiết và bằng chứng: `docs/TEST_REPORT_2026-11-22.md`, `docs/EVIDENCE/`.
Kiểm tra mọi URL theo vai trò: `cp db.sqlite3 /tmp/audit.sqlite3` rồi `DJANGO_SQLITE_NAME=/tmp/audit.sqlite3 python tools/e2e/url_audit.py`.

### Bước 10 – Kết nối Facebook Fanpage (tùy chọn)
Làm theo `FACEBOOK_META_SETUP_GUIDE.md`. Khi chưa cấu hình, trang **Tin nhắn Facebook** hiển thị “Chưa cấu hình” và liệt kê biến môi trường còn thiếu; CRM không giả lập gửi thành công.

---

## 3. Tài khoản, vai trò và hồ sơ nhân sự

| Khái niệm | Lưu ở đâu | Ý nghĩa |
|---|---|---|
| Tài khoản đăng nhập | `auth_user` (Django) | `is_active = False` → không đăng nhập được |
| Vai trò | Group `ADMIN`, `CSKH`, `TEACHER`, `TA`, `STUDENT` | Quyết định menu và quyền thao tác |
| Hồ sơ nhân sự | `STAFF` (1–1 với tài khoản) | `staff_status` (ACTIVE/INACTIVE) độc lập với khóa tài khoản |
| Hồ sơ học viên | `STUDENT.user_id` (có thể để trống) | Cấp tài khoản tại màn Học viên 360° (Quản lý/CSKH) |

Phạm vi lớp: Giáo viên/Trợ giảng chỉ thao tác trên lớp được phân công (`CLASS_STAFF` ACTIVE).

## 4. Facebook Page Messenger (nhận và trả lời trong CRM)

1. Đặt biến môi trường `FACEBOOK_VERIFY_TOKEN`, `FACEBOOK_APP_SECRET`, `FACEBOOK_PAGE_ID`, `FACEBOOK_PAGE_ACCESS_TOKEN` (xem `.env.example`). Không ghi token vào code.
2. Webhook: `https://<ten-mien>/crm/facebook/webhook/` (HTTPS công khai), đăng ký `messages`, `message_echoes`, `message_deliveries`, `message_reads`.
3. Tin đến được lưu theo từng khách (PSID), chống trùng khi Meta gửi lại; khách đã liên kết Lead/Học viên thì tin mới tự gắn hồ sơ.
4. CSKH mở hội thoại, đánh dấu đã tiếp nhận, phân nhóm nội dung, liên kết/tạo Lead và **trả lời trực tiếp** – tin được gửi thật qua Graph API, chỉ báo “Đã gửi” khi Meta trả mã tin nhắn; ngoài 24 giờ kể từ tin cuối của khách thì không gửi.
5. Chi tiết từng bước trên Meta, cách test và xử lý lỗi: **`FACEBOOK_META_SETUP_GUIDE.md`**.

Dữ liệu demo có các hội thoại Facebook gắn nhãn DEMO (không gửi được vì không có người nhận thật).

## 5. Lệnh hữu ích

| Lệnh | Tác dụng |
|---|---|
| `python manage.py seed_demo` | Nạp dữ liệu demo (idempotent) |
| `python manage.py test` | Chạy 98 kiểm thử tự động |
| `python tools/e2e/check_pages.py` / `business_flow.py` / `capture_screens.py` | E2E bằng Playwright (server phải đang chạy ở cổng 8765 với dữ liệu demo mới) |
| `python manage.py export_schema` | Sinh lại `data_dictionary.md`, `erd.mmd`, `database/schema.sql`, `constraints.md` từ Models |
| `python manage.py makemigrations` | Tạo migration khi sửa models (sau đó `migrate`) |
| `python manage.py makemigrations --check --dry-run` | Kiểm tra models và migration đã đồng bộ |
| `python manage.py dbshell` | Mở SQLite (cần cài `sqlite3`) |
| Xóa `db.sqlite3` rồi `migrate` | Làm lại database trống (mất toàn bộ dữ liệu) |

---

## 6. Đưa lên GitHub

```bash
git remote add origin https://github.com/<tai-khoan>/PHAT_AM_HAY_CRM.git
git branch -M main
git push -u origin main
```
`db.sqlite3`, `.env`, `.venv/` đã nằm trong `.gitignore` nên dữ liệu cá nhân không bị đẩy lên.

## 7. Triển khai lên hosting miễn phí (tóm tắt – thực hiện ở Sprint triển khai)

Đặt biến môi trường theo `.env.example` (`DJANGO_SECRET_KEY`, `DJANGO_DEBUG=False`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `FACEBOOK_*`), chạy `python -m pip install -r requirements.txt`, `python manage.py migrate`, `python manage.py collectstatic`, cấu hình WSGI trỏ tới `config.wsgi`. Với SQLite nên chọn nền tảng có ổ đĩa lưu bền (VD PythonAnywhere); nền tảng có ổ đĩa tạm sẽ mất dữ liệu khi khởi động lại.

## 8. Lỗi thường gặp

| Lỗi | Cách xử lý |
|---|---|
| `'python' is not recognized` | Cài lại Python, tích "Add to PATH"; hoặc dùng `py` thay `python` |
| `No module named django` | Chưa kích hoạt `.venv` hoặc chưa `python -m pip install -r requirements.txt` |
| `no such table: ...` | Chưa chạy `python manage.py migrate` |
| `That port is already in use` | `python manage.py runserver 8001` |
| Đăng nhập được nhưng báo 403 ở mọi trang | Tài khoản chưa thuộc Group nào hoặc nhân sự chưa có hồ sơ STAFF – gán trong Admin |
| Học viên đăng nhập bị chuyển về `/hoc-vien/` | Đúng thiết kế – học viên chỉ dùng Cổng Học viên |
| Trang báo 403 | Vai trò hiện tại không có quyền với chức năng đó (đúng thiết kế RBAC) |


## Chương trình bài học và cấu trúc bài tập (cập nhật 18/11/2026)

- `training.Lesson` quản lý chương trình bài học theo thứ tự trong từng khóa học.
- `training.Session.lesson` liên kết buổi học thực tế với bài học trong chương trình; `Session.lesson_content` tiếp tục lưu ghi chú riêng của buổi học cũ.
- `learning.Assignment.lesson` gắn bài tập với bài học liên quan; bài tập được trình bày thành yêu cầu ngắn, hướng dẫn chi tiết, sản phẩm cần nộp, tiêu chí đánh giá và tài liệu tham khảo.
- Quản lý trung tâm tạo/cập nhật chương trình bài học; Giáo viên được phân công giao bài và liên kết bài tập với Lesson. Học viên xem lộ trình khóa học, bài học gắn với buổi học và hướng dẫn bài tập trên cổng học viên.
- Các trường liên kết mới đều cho phép NULL để tương thích dữ liệu cũ; không tự tạo dữ liệu bài học mẫu cho khóa học hiện hữu.

### Luồng sử dụng giao diện Lesson và Assignment

1. Quản lý mở **Đào tạo → Khóa học → Chi tiết khóa học** để xem chương trình bài học theo thứ tự; chọn **Thêm bài học** để nhập thông tin theo các nhóm mục tiêu, nội dung giảng dạy, chuẩn bị, tài liệu và thời lượng.
2. Mở từng bài học để xem nội dung đầy đủ, các buổi học đã sử dụng và các bài tập liên quan. Giáo viên/Trợ giảng xem được nội dung bài học; chỉ Quản lý quản lý chương trình chuẩn.
3. Giáo viên vào **Bài tập → Tạo bài tập**, chọn lớp và bài học tương ứng, điền yêu cầu, hướng dẫn, tài liệu, sản phẩm cần nộp, tiêu chí đánh giá, hạn nộp và số lần nộp.
4. Lưu bài tập ở trạng thái **Nháp**, kiểm tra trang chi tiết; khi sẵn sàng mới chọn **Giao bài cho học viên**. Hệ thống tạo người nhận cho học viên đang theo học trong lớp theo service hiện có.
5. Học viên mở bài tập trong Cổng học viên, đọc từng phần hướng dẫn, gửi link file ghi âm/video (Google Drive/Cloud được cấu hình) và/hoặc nội dung bài làm; lịch sử nộp và phản hồi được hiển thị bên dưới.
