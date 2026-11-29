# Báo cáo chỉnh sửa cổng học viên – 20/11/2026

## 1. Hồ sơ học viên 360°
- Chuyển các danh sách mở rộng trong Hành trình cải thiện phát âm, Thống kê chuyên cần và Kết quả bài tập từ lưới nhiều cột thành các hàng ngang toàn chiều rộng.
- Thanh tiêu đề của từng danh sách hiển thị ngang, có dấu `+`/`−` để mở rộng/thu gọn.
- Giữ nguyên số liệu, truy vấn, biểu đồ và quyền truy cập hiện có.

## 2. Hội thoại nội bộ
- `/hoc-vien/tin-nhan/` trở thành điểm truy cập duy nhất và render thẳng giao diện chat.
- Nếu học viên đã có Conversation CRM, view mở ngay tin nhắn của hội thoại đó.
- Nếu chưa có, view hiển thị ô gửi tin nhắn đầu tiên; Conversation được tạo/tái sử dụng qua service hiện hữu.
- POST tin nhắn tiếp theo dùng `care_services.send_message`; khi mở trang đánh dấu đã đọc bằng service hiện hữu.
- `/hoc-vien/tin-nhan/<id>/` vẫn được giữ để tương thích bookmark/liên kết cũ, kiểm tra Conversation thuộc học viên đăng nhập rồi chuyển về `/hoc-vien/tin-nhan/`.
- `/hoc-vien/tin-nhan/tao-moi/` tiếp tục chuyển về điểm truy cập duy nhất.
- Không thêm model, migration hoặc cơ chế phân công mới.

## 3. Phân loại khóa học
- Bỏ phân loại suy đoán theo tên khóa học.
- Lọc bằng trường `Course.category` hiện có: `ADULT` và `CHILDREN`.
- Bộ lọc chỉ còn Tất cả / Người lớn / Thiếu nhi.
- Khóa học dữ liệu cũ có `category=NULL` chỉ xuất hiện ở Tất cả và được ghi nhãn “Chưa phân loại”; không hiển thị ký hiệu `?` và không tự gán nhóm sai.
- Nhân sự cần chọn nhóm khóa học cho các bản ghi cũ trong màn hình quản lý khóa học trước khi chúng xuất hiện trong bộ lọc Người lớn/Thiếu nhi.

## 4. File thay đổi
- `apps/portal/views.py`
- `apps/portal/tests.py`
- `templates/portal/profile.html`
- `templates/portal/conversation.html`
- `templates/portal/courses.html`
- Tài liệu báo cáo này.

`apps/portal/urls.py` giữ nguyên tên route để không phá vỡ các liên kết cũ; hành vi route chi tiết được hợp nhất tại view `conversation()` để redirect về route chat duy nhất.

## 5. Kiểm tra
- `python -m compileall -q apps`: PASS.
- Đã cập nhật test kỳ vọng URL sau khi gửi tin nhắn đầu tiên và kiểm tra URL chi tiết cũ chuyển về URL chat duy nhất.
- Chưa chạy Django tests / `manage.py check`: môi trường đóng gói không có Django (`ModuleNotFoundError: django`). Cần chạy trong `.venv` dự án.
- Không sửa model, migration hoặc dữ liệu SQLite.
