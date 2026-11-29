# Điều chỉnh nghiệp vụ Conversation và Care Ticket – 19/11/2026

## Quy tắc đã áp dụng
- Conversation là kênh nhắn tin liên tục giữa học viên và trung tâm; không có thao tác tiếp nhận, phân công, đóng/mở lại.
- Các trạng thái/assigned_to/closed_at cũ trong schema được giữ nguyên để tương thích dữ liệu, nhưng không còn được dùng để điều khiển gửi tin hoặc quyền chat.
- CSKH và Admin có thể xem hội thoại; học viên chỉ xem hội thoại của mình.
- Trợ giảng chỉ được xem hội thoại có Care Ticket thuộc nhóm học tập đang/đã được giao cho chính Trợ giảng. Quyền này không phụ thuộc trạng thái Ticket để việc hoàn tất Ticket không làm mất lịch sử chat.
- Gửi tin nhắn không phụ thuộc trạng thái Conversation hoặc nhân viên nào đang phụ trách; vẫn phải kiểm tra quyền truy cập và kênh CRM_CHAT.
- Ticket tiếp tục quản lý người phụ trách, trạng thái, tiến độ và TicketHistory. Ticket liên kết Conversation là căn cứ mở quyền cho Trợ giảng.
- Không xóa cột hoặc migration; giữ nguyên dữ liệu lịch sử.

## Thay đổi chính
- `apps/care/services.py`: sửa `can_view_conversation` và `send_message`; vô hiệu hóa nghiệp vụ accept/assign/close/reopen Conversation.
- `apps/care/views.py`: bỏ lọc theo người phụ trách/trạng thái Conversation; TA xem hội thoại qua Ticket được giao; bỏ POST tiếp nhận/đóng/phân công.
- `templates/care/conversation_detail.html`: bỏ nút và trạng thái quản lý hội thoại; giữ chat, Ticket liên quan và nút tạo Ticket của CSKH.
- `templates/portal/conversation.html`, `messages.html`: luôn cho phép tiếp tục nhắn tin, không hiển thị trạng thái xử lý.
- `templates/care/ticket_detail.html`: làm rõ Ticket assignment mở quyền chat cho TA.

- Chỉ CSKH tạo Ticket; Trợ giảng nhận Ticket được giao và cập nhật tiến độ/kết quả.
- Chỉ CSKH có thể chủ động mở hội thoại từ Student 360; Trợ giảng không tự tạo/nhận phân công Conversation.
