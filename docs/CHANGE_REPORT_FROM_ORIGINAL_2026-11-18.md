# BÁO CÁO ĐỐI CHIẾU ZIP GỐC – PHIÊN BẢN CẬP NHẬT 18/11/2026

## 1. Phạm vi và nguyên tắc đối chiếu

- **ZIP gốc:** `PHAT_AM_HAY_CRM_DONG_BO (2)(1).zip`.
- **Bản nền gần nhất:** `PHAT_AM_HAY_CRM_FINAL_2026-11-17.zip`.
- **Bản bàn giao hiện tại:** `PHAT_AM_HAY_CRM_FINAL_2026-11-18.zip`.
- Giữ nguyên cấu trúc 11 Django apps; không viết lại dự án.
- So sánh theo nội dung file trong thư mục dự án; loại trừ `.venv/`, `.git/`, `__pycache__/`, `.pyc`, `.pyo` khỏi phép đếm mã nguồn.
- Không xóa file dự án gốc. Database được migrate trên bản sao làm việc; không tạo dữ liệu bài học mẫu.

**Kết quả so với ZIP gốc:** 39 file được chỉnh sửa, 13 file được thêm mới, 0 file mã nguồn/tài liệu gốc bị xóa. `db.sqlite3` là một trong các file được chỉnh sửa do đã áp dụng migration mới. Các thư mục môi trường `.venv` và lịch sử `.git` không được đóng gói trong ZIP bàn giao.

## 2. Hai nhóm nghiệp vụ đã sửa ở phiên bản trước và tiếp tục được giữ lại

### 2.1. Quyền quyết định mở lớp thuộc Quản lý

- `ADMIN/Quản lý` là vai trò duy nhất được quyết định mở lớp.
- Quản lý quản lý việc tạo/sửa lớp, phân công Giáo viên/Trợ giảng, lập lịch buổi học, mở lớp và thay đổi trạng thái vận hành.
- CSKH tiếp nhận đăng ký, cập nhật tình trạng đăng ký, xếp học viên vào lớp hoặc danh sách chờ; không có quyền tự mở lớp.
- Kiểm soát được thực hiện ở cả View và Service, không chỉ ẩn nút trên giao diện.
- Các bài kiểm thử chặn CSKH gửi POST trực tiếp để mở lớp vẫn được giữ.

### 2.2. Phân định Conversation – Care Ticket – Care Activity

**Conversation – Hội thoại**
- Học viên bắt đầu trao đổi thông thường với CSKH trong hội thoại dịch vụ.
- CSKH giải đáp các nội dung thuộc phạm vi dịch vụ như đăng ký, học phí, lịch học và thông tin khóa học.
- Không tạo Ticket cho mọi tin nhắn thông thường.

**Care Ticket – Yêu cầu hỗ trợ**
- Khi có vấn đề cần theo dõi, phân công hoặc chuyển bộ phận, CSKH tạo Ticket từ hội thoại hiện có.
- Ticket học tập được chuyển cho Trợ giảng phù hợp với lớp/học viên.
- Trợ giảng được giao Ticket tiếp tục trao đổi trong chính hội thoại nguồn, giữ nguyên ngữ cảnh; Ticket quản lý người phụ trách, trạng thái và lịch sử xử lý.
- Ticket là hồ sơ theo dõi vấn đề, không phải một hệ thống chat thứ hai.

**Care Activity – Nhật ký chăm sóc**
- Dùng để ghi nhận cuộc gọi, tư vấn, nhắc lịch, hỏi thăm hoặc chăm sóc chủ động ngoài hội thoại CRM.
- Không yêu cầu nhân viên ghi lại từng tin nhắn đã có trong Conversation.
- Lịch sử xử lý/bàn giao Ticket được theo dõi bằng Ticket History và Conversation, không tạo Activity trùng lặp.
- Không bổ sung Notification model; chỉ báo tin nhắn chưa đọc dựa trên read cursor hiện có.

## 3. Cải tiến mới trong phiên bản 18/11/2026

### 3.1. Bổ sung bảng LESSON – chương trình bài học theo từng khóa học

Bản trước có `Session.lesson_content`, nhưng đây chỉ là nội dung ghi trực tiếp ở từng buổi học của một lớp. Chưa có thực thể riêng để quản lý lộ trình/chương trình bài học chuẩn của khóa học.

Bản mới bổ sung model và bảng `LESSON` trong app `training` với các trường:

| Trường | Ý nghĩa |
|---|---|
| `lesson_id` | Khóa chính bài học |
| `course_id` | Khóa học sở hữu bài học |
| `lesson_number` | Thứ tự bài học trong khóa |
| `title` | Tên bài học |
| `objectives` | Mục tiêu/đầu ra cần đạt |
| `content` | Nội dung kiến thức, kỹ năng của bài học |
| `preparation` | Nội dung học viên cần chuẩn bị |
| `material_url` | Link tài liệu tham khảo |
| `estimated_minutes` | Thời lượng dự kiến của bài học |
| `lesson_status` | Đang sử dụng / Ngừng sử dụng |
| `created_at`, `updated_at` | Thời điểm tạo/cập nhật |

**Quan hệ dữ liệu mới:**

- `COURSE (1) — (N) LESSON`: một khóa học có nhiều bài học; `lesson_number` không trùng trong cùng khóa.
- `LESSON (1) — (N) SESSION`: mỗi buổi học thực tế có thể chọn một bài học chuẩn thuộc khóa học của lớp.
- `LESSON (1) — (N) ASSIGNMENT`: bài tập có thể gắn với bài học mà bài tập củng cố.

**Cách sử dụng:**

1. Quản lý mở chi tiết khóa học và nhập chương trình bài học theo thứ tự.
2. Khi lập lịch buổi học cho lớp thuộc khóa đó, Quản lý chọn bài học tương ứng.
3. Giáo viên xem lộ trình khóa học và gắn bài tập với bài học liên quan.
4. Học viên xem chương trình bài học trong danh mục khóa học, xem bài học được triển khai ở từng buổi trong trang Lớp của tôi.

Không tự động tạo nội dung mẫu cho các khóa học cũ. Quản lý cần nhập nội dung chương trình thực tế của từng khóa.

### 3.2. Giữ `Session.lesson_content` để bảo toàn dữ liệu cũ

- Không xóa cột `session.lesson_content`.
- Đổi nhãn hiển thị thành **Ghi chú/điều chỉnh riêng của buổi học** để phân biệt với nội dung chuẩn của `LESSON.content`.
- `Session.lesson` là liên kết đến bài học chuẩn; `Session.lesson_content` vẫn lưu phần điều chỉnh, ghi chú hoặc nội dung riêng của buổi đó.
- Các Session cũ không có `lesson_id` vẫn xem/sửa được như trước.

### 3.3. Làm rõ cấu trúc bài tập

Giữ nguyên luồng `Assignment → AssignmentRecipient → Submission`, bổ sung khả năng mô tả bài tập rõ ràng hơn:

| Thành phần | Trường | Mục đích |
|---|---|---|
| Bài học liên quan | `lesson_id` | Cho biết bài tập củng cố bài học nào |
| Yêu cầu ngắn gọn | `description` | Tóm tắt học viên phải làm gì |
| Hướng dẫn chi tiết | `instructions` | Nêu từng bước và lưu ý khi thực hiện |
| Sản phẩm cần nộp | `expected_output` | Nêu rõ file/link/nội dung học viên phải nộp |
| Tiêu chí đánh giá | `grading_criteria` | Cho học viên biết tiêu chí giáo viên dùng để nhận xét/chấm |
| Tài liệu hướng dẫn/mẫu | `attachment_url` | Link tài liệu tham khảo hoặc file mẫu |
| Hạn nộp và số lần nộp | `due_at`, `allow_resubmission`, `max_attempts` | Tiếp tục kiểm soát thời hạn và số lần nộp |

Các trường mới được phép NULL để bài tập cũ không bị lỗi hoặc mất nội dung. Không thay đổi cơ chế người nhận, lịch sử nộp, đánh dấu lần nộp cuối và giới hạn nộp lại.

### 3.4. Cập nhật giao diện và phân quyền liên quan

- Trang chi tiết khóa học hiển thị lộ trình theo thứ tự và tóm tắt mục tiêu/nội dung; mở từng Lesson để xem đầy đủ mục tiêu, nội dung giảng dạy, phần chuẩn bị và tài liệu.
- Quản lý có nút thêm/sửa bài học; Giáo viên/Trợ giảng xem được trang chi tiết bài học.
- Form tạo/sửa lịch buổi học có trường chọn Lesson thuộc đúng khóa học của lớp.
- Trang chi tiết lớp hiển thị tên bài học được lên lịch và ghi chú riêng của buổi học.
- Form giao bài có thể chọn Lesson thuộc khóa học của lớp; không cho gắn nhầm Lesson từ khóa khác.
- Trang chi tiết bài tập của nhân viên và học viên tách rõ yêu cầu, hướng dẫn, sản phẩm cần nộp, tiêu chí đánh giá và tài liệu.
- Danh mục khóa học trên cổng học viên hiển thị chương trình bài học; trang Lớp của tôi hiển thị bài học được gắn với từng buổi.

## 4. Các nhóm cải tiến từ 17/11 được giữ nguyên

Ngoài hai nhóm nghiệp vụ tại mục 2 và phần bài học/bài tập mới tại mục 3, bản hiện tại tiếp tục giữ các cải tiến trước đó:

1. Khóa học – lớp – học viên – Enrollment được liên kết và có trang chi tiết.
2. Feedback gắn được với Submission cụ thể hoặc là Feedback tổng quan.
3. Facebook inbound gom theo PSID, lưu lịch sử, chống trùng `external_message_id` và giữ liên kết Lead/Student đã xác minh.
4. Hai luồng tiếp nhận Lead và Student được phân biệt; không tự động gán sai nhóm CSKH/Trợ giảng.
5. Student 360 hiển thị thông tin học tập, lớp, lịch, điểm danh, bài tập, bài nộp, Feedback, phát âm và Care theo quyền.
6. Giao diện hội thoại và cổng học viên đã được cải tiến theo cấu trúc hiện có.

## 5. Migration và bảo toàn dữ liệu

Migration mới so với ZIP gốc:

- `training.0004_alter_session_lesson_content_lesson_session_lesson_and_more.py`: tạo bảng `lesson`, thêm `session.lesson_id`, đổi nhãn `lesson_content`.
- `learning.0003_assignment_expected_output_and_more.py`: thêm `assignment.lesson_id`, `expected_output`, `grading_criteria`; đổi nhãn `attachment_url`.
- Giữ `learning.0002_assignment_instructions.py` từ đợt trước.

Các liên kết `Session.lesson` và `Assignment.lesson` đều nullable; khi Lesson bị xóa thì FK được đặt NULL, không xóa Session/Assignment. Ràng buộc ở Model kiểm tra Lesson phải thuộc cùng khóa học với Class của Session/Assignment.

**Đối chiếu số bản ghi DB đi kèm trước/sau migration:**

| Bảng | Trước | Sau |
|---|---:|---:|
| COURSE | 2 | 2 |
| CLASS | 2 | 2 |
| SESSION | 7 | 7 |
| ASSIGNMENT | 3 | 3 |
| ASSIGNMENT_RECIPIENT | 10 | 10 |
| SUBMISSION | 2 | 2 |
| CARE_TICKET | 2 | 2 |
| CONVERSATION | 1 | 1 |
| MESSAGE | 2 | 2 |
| LESSON | Chưa có bảng | 0 bản ghi mới |

Không tạo Lesson mẫu để tránh đưa dữ liệu giả vào CRM. `PRAGMA integrity_check` trả về `ok`; `PRAGMA foreign_key_check` không có vi phạm.

## 6. Danh sách file thay đổi so với ZIP gốc

### 6.1. Backend và kiểm thử

| File | Thay đổi |
|---|---|
| `apps/care/services.py` | Phân quyền Ticket, bàn giao hội thoại và Activity theo quy trình Care đã chốt. |
| `apps/care/views.py` | Luồng nhận hội thoại/Ticket và giới hạn Activity theo vai trò. |
| `apps/care/tests.py` | Kiểm thử quyền và quy trình Conversation–Ticket–Activity. |
| `apps/crm/services.py` | Sửa luồng chuyển đổi Lead và liên kết hồ sơ. |
| `apps/crm/views.py` | Hoàn thiện hộp thư Facebook theo PSID và lịch sử. |
| `apps/crm/tests.py` | Kiểm thử chuyển đổi Lead/Facebook. |
| `apps/learning/models.py` | Bổ sung `instructions`, `expected_output`, `grading_criteria`, FK `lesson`. |
| `apps/learning/views.py` | Form bài tập có cấu trúc; lọc Lesson theo khóa của lớp; hiển thị thông tin liên quan. |
| `apps/learning/tests.py` | Kiểm thử liên kết Lesson, kiểm tra không gắn nhầm khóa và hiển thị đề bài. |
| `apps/learning/admin.py` | Hiển thị Lesson liên quan trong quản trị Assignment. |
| `apps/portal/views.py` | Cổng học viên lấy chương trình bài học và Lesson của từng buổi. |
| `apps/portal/tests.py` | Kiểm thử học viên xem lộ trình khóa học và đề bài có sản phẩm/tiêu chí đánh giá. |
| `apps/students/views.py` | Bổ sung dữ liệu Student 360 đã triển khai trong đợt trước. |
| `apps/training/models.py` | Tạo model `Lesson`; thêm FK `Session.lesson`; giữ `Session.lesson_content`. |
| `apps/training/views.py` | Quản lý CRUD bài học; lọc Lesson theo khóa trong form Session; hiển thị lộ trình khóa học. |
| `apps/training/urls.py` | Thêm URL danh sách khóa học, tạo/sửa và xem chi tiết Lesson; tạo/sửa Lesson chỉ Quản lý truy cập. |
| `apps/training/admin.py` | Đăng ký Lesson trong Django Admin và hiển thị Lesson trên Session. |
| `apps/training/tests.py` | Kiểm thử thứ tự Lesson, phân quyền quản lý và ràng buộc cùng khóa học. |

### 6.2. Giao diện

- `templates/base.html`
- `templates/care/conversation_detail.html`
- `templates/care/ticket_detail.html`
- `templates/crm/facebook_detail.html`
- `templates/feedback/feedback_detail.html`
- `templates/learning/assignment_detail.html`
- `templates/portal/assignment_detail.html`
- `templates/portal/classes.html`
- `templates/portal/conversation_create.html`
- `templates/portal/courses.html`
- `templates/portal/feedback.html`
- `templates/portal/support.html`
- `templates/students/student_360.html`
- `templates/training/class_detail.html`
- `templates/training/course_detail.html`

Trong đó, đợt thiết kế lại giao diện sau phản hồi tập trung tại `training/course_detail.html`, `training/class_detail.html`, `learning/assignment_detail.html`, `portal/assignment_detail.html`; bổ sung ba trang mới `training/lesson_detail.html`, `training/lesson_form.html`, `learning/assignment_form.html`.

### 6.3. Database và tài liệu

- `db.sqlite3` – áp dụng migration mới; số bản ghi nghiệp vụ hiện có được bảo toàn.
- `database/schema.sql` – bổ sung DDL cho Lesson và các cột liên kết/bài tập.
- `database/constraints.md` – ghi nhận quan hệ và quy tắc toàn vẹn mới.
- `docs/ERD_v2.docx` – thêm phụ lục ERD cho Lesson và các liên kết Session/Assignment.
- `docs/CHANGE_REPORT.md` – cập nhật chỉ dẫn tới báo cáo hiện hành.
- `README.md` – bổ sung hướng dẫn chương trình bài học và cấu trúc bài tập.

### 6.4. File thêm mới so với ZIP gốc

1. `apps/learning/migrations/0002_assignment_instructions.py`
2. `apps/learning/migrations/0003_assignment_expected_output_and_more.py`
3. `apps/training/migrations/0004_alter_session_lesson_content_lesson_session_lesson_and_more.py`
4. `docs/CHANGE_REPORT_FROM_ORIGINAL_2026-11-17.md`
5. `docs/IMPROVEMENT_REPORT_2026-11-17.md`
6. `docs/TEST_REPORT_2026-11-17_FINAL.md`
7. `docs/CHANGE_REPORT_FROM_ORIGINAL_2026-11-18.md`
8. `docs/IMPROVEMENT_REPORT_2026-11-18.md`
9. `docs/TEST_REPORT_2026-11-18.md`
10. `templates/learning/assignment_form.html`
11. `templates/training/lesson_detail.html`
12. `templates/training/lesson_form.html`
13. `docs/UI_REDESIGN_LESSON_ASSIGNMENT_2026-11-18.md`

## 7. Kiểm thử và xác minh

### 7.1. Kiểm thử các phân hệ bị ảnh hưởng

| Phân hệ | Số test | Kết quả |
|---|---:|---|
| `apps.training` | 26 | PASS |
| `apps.learning` | 11 | PASS |
| `apps.portal` | 12 | PASS |
| **Tổng kiểm thử tập trung** | **49** | **49 PASS** |

Các test Training được chạy thành các nhóm test class riêng; Learning và Portal chạy theo từng app. Tất cả 49 test trong các nhóm mục tiêu đều hoàn tất và PASS.

### 7.2. Kiểm tra kỹ thuật

- `python manage.py check`: PASS, không có lỗi hệ thống.
- `python manage.py makemigrations --check --dry-run`: PASS, không còn thay đổi model chưa có migration.
- `python manage.py migrate --noinput`: áp dụng thành công hai migration mới trên DB làm việc.
- `PRAGMA integrity_check`: `ok`.
- `PRAGMA foreign_key_check`: không có vi phạm.
- Các test liên quan đến phân quyền mở lớp và Care tiếp tục nằm trong bộ test của bản trước; mã nguồn của các phần này được giữ nguyên trong bản hiện tại.

**Giới hạn:** chưa chạy E2E trên Facebook Page thật vì cần Meta App/Page, HTTPS công khai và quyền truy cập tài khoản Page. Các trang mới đã được render qua Django test client nhưng chưa xác nhận trực quan trên mọi trình duyệt/kích thước màn hình. Nội dung Lesson không được tự sinh; trung tâm cần nhập chương trình học thực tế. Chi tiết thiết kế UI xem `docs/UI_REDESIGN_LESSON_ASSIGNMENT_2026-11-18.md`.

## 8. Cách cập nhật trên máy Windows

1. Sao lưu `db.sqlite3` đang sử dụng; không ghi đè bằng DB trong ZIP nếu máy có dữ liệu mới.
2. Giải nén ZIP mới và mở thư mục `PHAT_AM_HAY_CRM_DONG_BO/PHAT_AM_HAY_CRM`.
3. Cài dependencies bằng:

   ```powershell
   python -m pip install -r requirements.txt
   ```

4. Chạy kiểm tra và migration:

   ```powershell
   python manage.py check
   python manage.py migrate
   python manage.py runserver
   ```

5. Sau khi đăng nhập bằng tài khoản Quản lý, vào **Đào tạo → Khóa học → Chi tiết khóa học → Lộ trình bài học** để nhập Lesson cho từng khóa. Khi lập lịch Session, chọn Lesson phù hợp. Giáo viên gắn bài tập vào Lesson và điền sản phẩm cần nộp/tiêu chí đánh giá.

Không chạy `seed_demo` nếu đang làm việc với dữ liệu thật.
