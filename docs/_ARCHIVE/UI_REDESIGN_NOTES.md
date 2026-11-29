# Ghi chú tái thiết kế giao diện – Phát Âm Hay CRM

## Mục tiêu
- Chuyển từ thanh điều hướng ngang sang sidebar cố định, nhóm menu theo hành trình và nghiệp vụ.
- Thiết lập visual system đỏ Phát Âm Hay – trắng – xám nhạt; dùng DM Sans/Manrope với fallback hệ thống.
- Tạo topbar có tìm kiếm, trạng thái hệ thống và nhận diện tài khoản.
- Dashboard hiển thị KPI lấy trực tiếp từ database theo vai trò; không thêm số liệu minh họa hoặc báo cáo độc lập.
- Chuẩn hóa nút chính/phụ, thẻ dữ liệu, bảng, bộ lọc, form và trạng thái hover.
- Responsive: sidebar thu gọn trên màn hình nhỏ.

## Phạm vi thay đổi
- `templates/base.html`: shell ứng dụng, sidebar, topbar, footer, icon SVG và menu theo RBAC.
- `static/css/app.css`: design tokens, layout, button, card, table, form, dashboard, login và responsive.
- `templates/registration/login.html`: trang đăng nhập mới.
- `templates/dashboard/home.html`: dashboard mới, giữ nguyên các KPI động từ view.
- `templates/core/skeleton_list.html`: danh sách dùng chung có tìm kiếm, trạng thái rỗng, phân trang và CTA.
- `apps/dashboard/urls.py`, `apps/dashboard/views.py`: chỉ giữ dashboard; bỏ route báo cáo độc lập khỏi MVP.

## Những phần được giữ nguyên
- Các models, migrations, services, nghiệp vụ CRUD và RBAC.
- Các URL Lead, Student 360°, Course/Class, Session/Attendance, Assignment/Submission, Feedback, Pronunciation và Care Ticket.
- Bootstrap được đóng gói cục bộ trong `static/vendor/bootstrap`; Google Fonts có font fallback nếu không có Internet.

## Lưu ý nghiệm thu
- Các nút điều hướng dùng URL Django thật.
- Các form vẫn gửi request Django/CSRF, không thay bằng JavaScript giả lập.
- KPI là số lượng truy vấn từ dữ liệu hiện có.
- Không có menu Báo cáo tổng hợp độc lập trong MVP.
- Môi trường đóng gói hiện tại không có Django cài sẵn nên chưa thể chạy `manage.py check` và bộ test tại thời điểm tạo gói; cần chạy các lệnh này sau khi cài `requirements.txt` trên máy phát triển.
