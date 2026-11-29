# Điều chỉnh Conversation / Ticket và giao diện học viên

Ngày cập nhật: 2026-11-20

## Quy tắc nghiệp vụ

- Học viên dùng một Conversation CRM lâu dài với trung tâm; tin nhắn tiếp theo tái sử dụng Conversation CRM gần nhất, không tạo hội thoại mới.
- Conversation không hiển thị chủ đề, trạng thái tiếp nhận, trạng thái đóng, người được phân công hoặc thao tác đóng/mở.
- CSKH không tạo Conversation mới thay học viên. URL cũ được giữ để tương thích và chuyển về danh sách hội thoại.
- CSKH tạo Care Ticket khi cần quản lý một công việc cụ thể. Ticket được tạo chưa tự gán nhân sự.
- CSKH chủ động chọn người phụ trách trên Ticket. Với Ticket học tập, danh sách lựa chọn chỉ gồm Trợ giảng đang được phân công vào lớp của học viên; hệ thống không tự chọn Trợ giảng.
- Trợ giảng chỉ xem được Conversation liên quan khi có Ticket học tập được giao cho mình. Trợ giảng trao đổi trong Conversation gốc; tiến độ vẫn cập nhật trên Ticket.
- Hoàn tất Ticket không đóng Conversation.

## Giao diện học viên

- Bỏ trường Chủ đề và nút Tạo hội thoại mới.
- Danh sách hội thoại hiển thị tên trung tâm, bản xem trước tin nhắn và số chưa đọc.
- Khi chưa có hội thoại, học viên gửi tin nhắn đầu tiên ngay trên trang danh sách. Các lần gửi sau dùng lại hội thoại hiện có.
- Khung chat được rút gọn chiều cao, phần nhập tin nhắn gọn hơn; vẫn hỗ trợ link tệp.
- Bỏ nhóm bốn liên kết nhanh khỏi sidebar phải (Hội thoại, Ticket, Khóa học, Hồ sơ); giữ các nội dung lịch học/buổi học/bài tập của sidebar.

## Kiểm tra

- `py_compile` đạt với các file Python đã sửa.
- Đã rà soát template để loại tham chiếu subject/status/đóng hội thoại và nút tạo hội thoại mới khỏi giao diện học viên.
- Chưa chạy được `manage.py check` và Django tests trong môi trường đóng gói do không có Django (`ModuleNotFoundError`). Cần chạy lại trong `.venv` của dự án.
