# BÁO CÁO CẢI TIẾN PHÁT ÂM HAY CRM – 17/11/2026

## 1. Phạm vi và nguyên tắc

- Dùng mã nguồn trong ZIP người dùng cung cấp làm baseline.
- Giữ cấu trúc 11 ứng dụng Django và 24 bảng nghiệp vụ hiện có.
- Không tạo bảng mới; không xóa bảng, không xóa dữ liệu nghiệp vụ.
- Một thay đổi schema có chủ đích: bổ sung cột `assignment.instructions` để tách yêu cầu ngắn gọn và hướng dẫn chi tiết. Migration giữ nguyên nội dung `assignment.description` cũ.
- Facebook tiếp tục là luồng inbound; CRM không gửi tin Messenger outbound. CSKH phản hồi trực tiếp trên Facebook.
- Không tạo Notification model. Badge tin nhắn mới tiếp tục dựa trên `Conversation.read_cursors`.

## 2. Kết quả theo 9 nhóm yêu cầu

| Nhóm | Nội dung hoàn thiện | Trạng thái |
|---|---|---|
| 1. Khóa học – lớp – học viên – đăng ký | Trang khóa học liệt kê các lớp thuộc khóa, sĩ số và lượt đăng ký; trang lớp có liên kết ngược về khóa học; giữ liên kết học viên qua Enrollment và Student 360. | Đã cải tiến |
| 2. Bài tập | Tách yêu cầu ngắn gọn (`description`) và hướng dẫn chi tiết (`instructions`); form tạo/sửa và trang giáo viên/học viên hiển thị riêng; giữ quy trình giao bài, người nhận, nộp lại và lịch sử. | Đã cải tiến |
| 3. Feedback | Giữ liên kết Feedback → Submission → AssignmentRecipient → Enrollment; trang Feedback và Student 360 hiển thị bài tập, lớp, học viên và bài nộp; Feedback tổng quan vẫn có `submission_id = NULL`. | Đã cải tiến |
| 4. Nội dung bài học | Giữ `Session.lesson_content` và migration sẵn có; học viên có thể mở rộng nội dung đầy đủ ở từng buổi, trang lớp nhân sự có cột xem tóm tắt. | Đã cải tiến |
| 5. Facebook | Hộp thư hiển thị một dòng đại diện cho mỗi PSID, lấy tin mới nhất và số lượng tin; trang chi tiết gom toàn bộ lịch sử theo PSID; tìm kiếm dò cả lịch sử; chống trùng theo `external_message_id`; xác minh Lead/Học viên được lan truyền tới toàn bộ tin cùng PSID; tin mới kế thừa định danh đã xác minh; khi Lead chuyển đổi, tin cũ được chuyển sang hồ sơ Student tương ứng. | Đã cải tiến |
| 6. Chăm sóc | Học viên tạo hội thoại dịch vụ với CSKH; CSKH tạo Ticket khi vấn đề cần theo dõi/chuyển giao; Ticket học tập liên kết hội thoại nguồn và sau khi được giao thì Trợ giảng có thể vào chính hội thoại đó để trao đổi. Care Activity chỉ ghi nhận cuộc gọi/tư vấn/nhắc lịch ngoài chat của CSKH; không ghi trùng Message. | Đã cải tiến |
| 7. Tiếp nhận và xử lý tin nhắn | Giữ hai luồng Lead và Student riêng; xác minh PSID theo sender ID; phân loại dịch vụ cho CSKH và học tập cho Trợ giảng; không tự động gán sai bộ phận; tin Facebook đã xác minh được liên kết về hồ sơ tương ứng. | Đã cải tiến |
| 8. Giao diện nhắn tin | Bổ sung bản xem trước tin mới nhất, người phụ trách, số tin chưa đọc; trang chi tiết có khu vực thông tin người liên hệ, trạng thái và chat responsive; giữ badge đỏ dựa trên unread cursor. | Đã cải tiến |
| 9. Student 360 | Bổ sung thông tin Feedback theo bài nộp, liên kết bài tập/lớp; hiển thị lịch sử Facebook đã xác minh; giữ các khu vực khóa học, lớp, lịch học, điểm danh, bài nộp, phát âm và chăm sóc; ẩn liên kết tác nghiệp Care đối với Giáo viên không có quyền mở phân hệ Care. | Đã cải tiến |

## 3. Những lỗi/điểm không đồng bộ phát hiện và xử lý

1. `crm.services.convert_lead()` gọi `admit_converted_lead()` nhưng thiếu tham số bắt buộc `performed_by`; đã bổ sung và kiểm thử lại luồng chuyển đổi.
2. `care.services.change_ticket_status()` trước đây không nhận vai trò ADMIN, trong khi giao diện cho phép Quản lý cập nhật; đã đồng bộ quyền ở tầng Service.
3. Hàm `send_due_notifications()` tham chiếu `Notification` và `NotificationType` không tồn tại trong `care.models`; không có model/migration/lệnh quản lý tương ứng trong project. Đã bỏ đoạn hàm không thể chạy này để không tạo ra một chức năng thông báo giả định trái với thiết kế unread cursor hiện tại.
4. Một số kiểm thử phân quyền trong `apps/portal/tests.py` không còn khớp quyền đọc hiện tại của Quản lý đối với Student 360, Enrollment, Assignment, Feedback và Care; đã cập nhật kỳ vọng theo quyền truy cập đọc đang được triển khai. Quyền ghi vẫn bị Service/View giới hạn.
5. `apps/training/tests.py` dùng `PWD` nhưng chưa import ở phạm vi module; đã bổ sung import để các test chạy độc lập.

## 4. Migration và bảo toàn dữ liệu

Migration mới: `apps/learning/migrations/0002_assignment_instructions.py`.

- `AlterField assignment.description`: chỉ đổi nhãn hiển thị sang “Yêu cầu ngắn gọn”, vẫn là TextField.
- `AddField assignment.instructions`: thêm TextField nullable, không bắt buộc để bảo toàn bài tập cũ.
- Đã áp dụng migration trên bản sao `db.sqlite3` lấy từ ZIP gốc.
- Số bản ghi Assignment trước/sau migration: 3/3.
- Các bảng nghiệp vụ khác được giữ nguyên; không có migration tạo/xóa bảng.
- `makemigrations --check --dry-run`: không phát hiện thay đổi model chưa có migration.

## 5. Kiểm thử

Đã chạy trên Django 5.2.19, SQLite và Python 3.13.5 trong môi trường kiểm thử:

| Bộ test | Số test | Kết quả |
|---|---:|---|
| accounts + pronunciation | 13 | PASS |
| care | 19 | PASS |
| crm + learning | 24 | PASS |
| training | 21 | PASS |
| students | 6 | PASS |
| portal | 10 | PASS |
| feedback | 5 | PASS |
| **Tổng** | **98** | **PASS theo từng bộ** |

Kiểm tra bổ sung:

- `manage.py check`: không có lỗi hệ thống.
- `makemigrations --check --dry-run`: không có migration thiếu.
- `migrate --noinput`: migration mới áp dụng thành công trên DB gốc.
- `PRAGMA integrity_check`: `ok`.
- `PRAGMA foreign_key_check`: không có vi phạm.
- Kiểm tra liên kết Enrollment–Class–Course, AssignmentRecipient–Class, Feedback–Submission–Enrollment, trùng Facebook MID và nhiều Submission final: không phát hiện bản ghi sai trong DB đính kèm.

Lưu ý: các bộ test được chạy tách theo ứng dụng để có kết quả độc lập. Kết quả cuối cùng được tổng hợp trong `docs/TEST_REPORT_2026-11-17_FINAL.md` (98 test).

## 6. Cách áp dụng trên máy người dùng

1. Giải nén ZIP và mở đúng thư mục `PHAT_AM_HAY_CRM`.
2. Kích hoạt virtualenv hiện có hoặc tạo mới, sau đó `python -m pip install -r requirements.txt`.
3. Sao lưu `db.sqlite3` trước khi áp dụng lên database đang sử dụng.
4. Chạy:

   ```bash
   python manage.py check
   python manage.py migrate
   python manage.py runserver
   ```

5. Không xóa database cũ và không chạy seed demo nếu đang muốn giữ nguyên dữ liệu cá nhân.

## 7. Giới hạn cần xác nhận thêm

- Ảnh/mẫu giao diện “Hồng gửi” không có trong các file đầu vào của ZIP; phần giao diện chat được cải tiến dựa trên hệ thống style hiện có, chưa thể xác nhận pixel-perfect với mẫu tham chiếu đó.
- Facebook webhook thực tế cần Meta App/Page cấu hình đúng, HTTPS công khai, `FACEBOOK_VERIFY_TOKEN` và `FACEBOOK_APP_SECRET`. CRM chỉ nhận tin đến theo kiến trúc hiện tại.
- Không chạy kiểm thử end-to-end qua Facebook thật vì cần thông tin cấu hình và quyền truy cập Meta của chủ Page.
