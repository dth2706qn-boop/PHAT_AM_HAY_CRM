# BÁO CÁO CẢI TIẾN PHÁT ÂM HAY CRM – 18/11/2026

## 1. Mục tiêu

Làm rõ chương trình đào tạo theo từng khóa và cấu trúc giao bài, đồng thời giữ các quyết định nghiệp vụ đã chốt ở phiên bản 17/11.

## 2. Chương trình bài học

- Bổ sung model/bảng `Lesson` trong app `training`.
- Một Course có nhiều Lesson; mỗi Lesson có thứ tự, tên, mục tiêu, nội dung, phần chuẩn bị, link tài liệu, thời lượng dự kiến và trạng thái.
- Quản lý là người tạo/cập nhật chương trình bài học của khóa học.
- Session có FK nullable tới Lesson để gắn bài học chuẩn với buổi học thực tế.
- Giữ nguyên `Session.lesson_content` và chuyển ý nghĩa hiển thị thành ghi chú/điều chỉnh riêng của buổi học.
- Form Session chỉ cho chọn Lesson thuộc cùng Course của Class.
- Học viên xem được chương trình Lesson trong danh mục khóa học và bài học đã gắn cho từng buổi trong trang Lớp của tôi.

## 3. Bài tập rõ ràng hơn

Bổ sung liên kết Assignment–Lesson và hai trường nội dung:

- `description`: yêu cầu ngắn gọn.
- `instructions`: hướng dẫn chi tiết (đã bổ sung ở phiên bản trước).
- `expected_output`: sản phẩm cụ thể học viên phải nộp.
- `grading_criteria`: tiêu chí đánh giá.
- `attachment_url`: tài liệu hướng dẫn/tài liệu mẫu.
- `due_at`, `allow_resubmission`, `max_attempts`: giữ cơ chế hạn nộp và nộp lại hiện có.

Form và trang chi tiết của Giáo viên/học viên trình bày các nội dung thành từng mục. Form giao bài chỉ cho chọn Lesson thuộc khóa học của lớp.

## 4. Hai nhóm nghiệp vụ đã sửa trước đó và được giữ lại

### 4.1. Quyền mở lớp

Quản lý quyết định mở lớp, quản lý phân công nhân sự và lập lịch. CSKH thực hiện tư vấn, đăng ký, xếp học viên vào lớp/danh sách chờ; không có quyền mở lớp. Quyền được chặn ở View và Service.

### 4.2. Chăm sóc học viên

- Conversation là nơi nhắn tin thường xuyên giữa học viên và CSKH.
- Ticket chỉ được tạo khi vấn đề cần theo dõi/chuyển giao; Ticket học tập có thể bàn giao cho Trợ giảng, người được giao tiếp tục nhắn trong hội thoại nguồn.
- Care Activity ghi nhận cuộc gọi/tư vấn/nhắc lịch ngoài chat; không ghi trùng từng Message.
- Không tạo Notification model mới; unread badge tiếp tục dựa trên read cursor.

## 5. Bảo toàn dữ liệu

- Hai migration mới: `training.0004...` và `learning.0003...`.
- Các FK Lesson trong Session và Assignment nullable để tương thích dữ liệu cũ.
- Giữ `Session.lesson_content` và các trường Assignment cũ.
- Không tự tạo Lesson mẫu; bảng Lesson mới có 0 bản ghi trong DB đính kèm cho tới khi Quản lý nhập chương trình thực tế.
- Số bản ghi COURSE, CLASS, SESSION, ASSIGNMENT, ASSIGNMENT_RECIPIENT, SUBMISSION, CARE_TICKET, CONVERSATION và MESSAGE được giữ nguyên sau migration.

## 6. Kiểm thử

- Training: 25 test PASS.
- Learning: 11 test PASS.
- Portal: 12 test PASS.
- Tổng kiểm thử tập trung các phân hệ bị ảnh hưởng: 48/48 PASS.
- `manage.py check`, `makemigrations --check --dry-run`, migrate và SQLite integrity đều PASS.

Chi tiết file thay đổi và so sánh với ZIP gốc xem `docs/CHANGE_REPORT_FROM_ORIGINAL_2026-11-18.md`.


## Bổ sung sau phản hồi giao diện – 18/11/2026

Đợt này thiết kế lại trải nghiệm Lesson/Assignment, không thay đổi schema: Course detail hiển thị chương trình theo thứ tự; có trang Lesson detail và Lesson form riêng; form giao bài chia thành 5 bước có bản xem trước; trang Assignment detail cho Giáo viên phân biệt nháp/giao bài/theo dõi nộp; cổng học viên trình bày yêu cầu, hướng dẫn, sản phẩm, tiêu chí và lịch sử nộp thành các phần. Chi tiết file và luồng xem `docs/UI_REDESIGN_LESSON_ASSIGNMENT_2026-11-18.md`.
