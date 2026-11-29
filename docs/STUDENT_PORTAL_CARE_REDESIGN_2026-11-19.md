# GHI CHÚ CẢI TIẾN CỔNG HỌC VIÊN VÀ CARE – 19/11/2026

## 1. Phạm vi

Dùng ZIP dự án ngày 18/11/2026 làm nền, đồng thời áp dụng các file người dùng gửi mới: `views.py`, `urls.py`, `profile.html`, `_shared_sidebar.html`, `conversation.html`. Không thay kiến trúc ứng dụng, không thêm model, không tạo migration.

## 2. Điều hướng học tập theo cấp

- Danh mục khóa học → trang chi tiết khóa học.
- Khóa học → các lớp mà chính học viên có Enrollment hợp lệ.
- Lớp → chương trình bài học và lịch buổi học.
- Bài học → nội dung/mục tiêu/tài liệu và các Assignment đã được giao cho học viên, lọc theo `AssignmentRecipient`.
- Chi tiết Assignment có đường quay lại bài học khi Assignment được gắn Lesson.
- Các trang lớp/bài học kiểm tra Enrollment của học viên đăng nhập; không cho mở lớp/bài học của học viên khác bằng cách đoán ID.

## 3. Hồ sơ học viên và Sidebar

- Dùng hồ sơ 360° từ `profile.html` người dùng gửi, giữ chức năng popup cập nhật thông tin.
- Sidebar dùng `_shared_sidebar.html` người dùng gửi; bổ sung điều hướng nhanh tới Hội thoại nội bộ, Ticket, Khóa học và Hồ sơ.
- Badge đỏ trên Sidebar lấy số hội thoại chưa đọc qua service hiện có; số Ticket đang mở được hiển thị riêng.

## 4. Care theo quy trình mới

- Học viên tạo Conversation với CSKH, không tự chọn Trợ giảng.
- Học viên tiếp tục trao đổi trong Conversation. CSKH xử lý dịch vụ đơn giản; khi cần theo dõi nhiều bước, CSKH tạo Ticket và tự phụ trách.
- Với yêu cầu học tập, CSKH tạo Ticket và giao Trợ giảng; Trợ giảng trao đổi với học viên trong Conversation hiện hữu và cập nhật Ticket.
- Trang `Yêu cầu hỗ trợ` chỉ hiển thị Ticket và `TicketHistory`; không còn form cho học viên tự tạo Ticket.
- Yêu cầu tư vấn/đăng ký khóa học cũng mở Conversation tới CSKH thay vì tự tạo Ticket từ cổng học viên.
- Đã bỏ chức năng Nhật ký chăm sóc khỏi luồng tác nghiệp và giao diện: menu nhân sự, Student 360°, Dashboard, màn hình chi tiết Ticket, URL tạo/xem nhật ký và dữ liệu seed demo mới. Nội dung trao đổi nằm trong `Conversation/Message`; tiến độ/phân công/kết quả xử lý nằm trong `TicketHistory`. Model/bảng `CareActivity` cũ vẫn được giữ nguyên chỉ để bảo toàn dữ liệu lịch sử; đã gỡ màn hình, route, admin đăng ký và service tạo nhật ký, không tạo migration xóa dữ liệu.

## 5. File chính thay đổi

- `apps/portal/views.py`, `apps/portal/urls.py`
- `apps/portal/templatetags/portal_sidebar.py`
- `templates/portal/_shared_sidebar.html`, `base.html`, `profile.html`
- `templates/portal/courses.html`, `classes.html`, `assignment_detail.html`
- `templates/portal/conversation.html`, `support.html`
- Thêm `templates/portal/course_detail.html`, `class_detail.html`, `lesson_detail.html`
- `apps/portal/tests.py`

## 6. Kiểm tra

- Python syntax compile: PASS cho toàn bộ file `.py` trong dự án.
- `python manage.py check` và test Django chưa chạy được trong môi trường đóng gói này vì môi trường hiện tại không có cài Django (`ModuleNotFoundError: django`). Cần chạy lại trong `.venv` của dự án trên máy người dùng.
- Không chỉnh model, migration hoặc dữ liệu demo.


## Đính chính 2026-11-19 (lần 2)

- Gỡ các liên kết và màn hình Nhật ký chăm sóc còn sót ở giao diện nhân sự và Student 360°.
- Xóa route `/care/activities/` và `/care/activities/new/`; truy cập trực tiếp trả về 404. Gỡ luôn service ghi mới và mục đăng ký model trong Django Admin.
- Chi tiết Ticket chỉ còn lịch sử `TicketHistory`; không còn form ghi nhật ký ngoài hội thoại.
- Rà soát các liên kết Hội thoại học viên: route danh sách `/hoc-vien/tin-nhan/`, tạo mới `/hoc-vien/tin-nhan/tao-moi/`, chi tiết `/hoc-vien/tin-nhan/<id>/` đều có khai báo trong `apps/portal/urls.py` và được tham chiếu bằng namespace `portal`.
