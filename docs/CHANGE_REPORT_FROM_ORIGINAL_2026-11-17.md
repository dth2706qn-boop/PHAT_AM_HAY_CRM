# BÁO CÁO ĐỐI CHIẾU MÃ NGUỒN – ZIP GỐC VÀ PHIÊN BẢN CUỐI 17/11/2026

## 1. Phạm vi đối chiếu

- ZIP gốc: `PHAT_AM_HAY_CRM_DONG_BO (2)(1).zip`.
- Bản cải tiến trung gian: `PHAT_AM_HAY_CRM_IMPROVED_2026-11-17.zip`.
- Bản cuối: `PHAT_AM_HAY_CRM_FINAL_2026-11-17.zip`.
- Đối chiếu theo nội dung file trong thư mục dự án; loại trừ `.venv/`, `.git/`, `__pycache__/` và file bytecode vì đây không phải mã nguồn cần phân phối.
- Không xây dựng lại dự án. Giữ nguyên 11 Django apps và toàn bộ file dự án gốc.

**Kết quả đối chiếu ZIP gốc → bản cuối:** 32 file được chỉnh sửa, 4 file được thêm mới, không xóa file dự án gốc. Trong 30 file thay đổi có `db.sqlite3`; thay đổi schema của DB là migration bài tập đã có trong bản cải tiến trung gian. Đợt cập nhật nghiệp vụ Care mới nhất không thêm bảng hay cột mới.

## 2. Các thay đổi nghiệp vụ chính

### 2.1. Quyền mở lớp

- Quản lý (`ADMIN`) là vai trò duy nhất được tạo/sửa lớp, phân công giáo viên/trợ giảng, lập lịch buổi học và quyết định mở lớp.
- CSKH thực hiện đăng ký, xác nhận nghiệp vụ đăng ký và xếp học viên vào lớp/danh sách chờ; không được tự quyết định mở lớp.
- Quyền được kiểm tra ở cả View và Service (`training.views.class_detail`, `training.services.open_class`), không chỉ ẩn nút trên giao diện.
- Đổi nhãn form tạo lớp từ “Mở lớp học mới” thành “Tạo lớp học” để tránh nhầm với hành động “Quyết định mở lớp”.

### 2.2. Quy trình Conversation – Ticket – Care Activity

**Conversation – Hội thoại**
- Học viên mở hội thoại mới với CSKH; không phải tự chọn bộ phận tiếp nhận.
- CSKH tiếp nhận và trao đổi thông thường trong cùng hội thoại.
- Khi có vấn đề học tập, CSKH tạo Ticket từ hội thoại hiện tại, nhờ đó Ticket giữ liên kết tới đúng học viên và đúng ngữ cảnh trao đổi.

**Care Ticket – Yêu cầu hỗ trợ**
- Ticket do nhân viên CSKH/Trợ giảng tạo trong CRM; học viên không tạo Ticket trực tiếp trên cổng nữa mà gửi tin nhắn cho CSKH trước.
- CSKH phân loại và bàn giao Ticket học tập cho Trợ giảng được phân công lớp của học viên.
- Sau khi Ticket được giao, đúng Trợ giảng phụ trách mới được mở hội thoại nguồn và nhắn tiếp cho học viên. Tin nhắn vẫn nằm trong cùng Conversation; không tạo một cuộc chat rời.
- Trợ giảng chỉ xem Ticket được giao cho mình; không tự phân công Ticket cho nhân viên khác. Trợ giảng chỉ tạo Ticket thuộc nhóm học tập.
- Ticket tiếp tục quản lý người phụ trách, mức ưu tiên, trạng thái, kết quả và lịch sử bàn giao qua `TicketHistory`.

**Care Activity – Nhật ký chăm sóc**
- Chỉ CSKH sử dụng để ghi nhận cuộc gọi, tư vấn, nhắc lịch, hỏi thăm và chăm sóc chủ động ngoài hội thoại CRM.
- Không tạo Activity cho từng tin nhắn đã có trong `Message`; hoạt động xử lý Ticket được theo dõi bằng `TicketHistory` và Conversation.
- Không xóa dữ liệu Activity cũ; loại hoạt động cũ của Trợ giảng vẫn còn trong schema để bảo toàn lịch sử, nhưng không còn được tạo qua luồng mới.
- Không thêm Notification model; dấu tin nhắn chưa đọc vẫn dựa trên `Conversation.read_cursors`.

### 2.3. Các nhóm cải tiến đã có từ bản trung gian và được giữ lại

- Khóa học – lớp – đăng ký – học viên: bổ sung liên kết hai chiều giữa khóa và lớp, thông tin sĩ số/đăng ký và liên kết Student 360.
- Bài tập: bổ sung `Assignment.instructions` cho hướng dẫn chi tiết; giữ `description` cho yêu cầu ngắn gọn; giữ quy trình giao bài, nộp lại và lịch sử Submission.
- Feedback: hiển thị liên kết Feedback với Submission, Assignment, Enrollment, lớp và học viên; vẫn hỗ trợ Feedback tổng quan không gắn bài nộp.
- Buổi học: dùng trường `Session.lesson_content` có sẵn sau migration để giáo viên/Trợ giảng và học viên xem nội dung buổi học.
- Facebook: gom hộp thư theo PSID, xem lịch sử, tìm kiếm trên lịch sử, chống trùng theo `external_message_id`, lan truyền định danh Lead/Học viên đã xác minh; CRM vẫn chỉ nhận tin đến, CSKH trả lời trực tiếp trên Facebook.
- Student 360: bổ sung/ngữ cảnh hóa Feedback, Facebook đã xác minh và các khu vực lớp, lịch, điểm danh, bài tập, bài nộp, phát âm và chăm sóc.
- Các lỗi kỹ thuật được sửa ở chuyển đổi Lead, quyền cập nhật Ticket, đoạn code tham chiếu Notification không tồn tại và import/test độc lập.

## 3. Danh sách file thay đổi so với ZIP gốc

### 3.1. Backend, URL và kiểm thử – 15 file

| File | Nội dung thay đổi chính |
|---|---|
| `apps/care/services.py` | Chốt quyền tạo Ticket; học viên không tạo Ticket trực tiếp; phân quyền TA theo Ticket được giao; mở quyền truy cập hội thoại nguồn cho TA đã nhận Ticket học tập; Care Activity chỉ dành cho CSKH và hoạt động ngoài chat. |
| `apps/care/views.py` | Hộp thư TA gồm hội thoại học tập và hội thoại dịch vụ có Ticket học tập đã giao; giới hạn tạo Ticket/hội thoại theo vai trò; nhật ký chăm sóc chỉ CSKH tạo và Quản lý chỉ xem. |
| `apps/care/tests.py` | Kiểm thử bàn giao Ticket từ hội thoại CSKH sang TA, quyền gửi tin sau bàn giao, không xem Ticket chưa được giao, chặn học viên tạo Ticket, giới hạn Activity và kiểm thử quyền. |
| `apps/crm/services.py` | Sửa lời gọi service tiếp nhận học viên sau chuyển đổi Lead, truyền đúng người thực hiện. |
| `apps/crm/tests.py` | Bổ sung/điều chỉnh kiểm thử chuyển đổi Lead và luồng Facebook. |
| `apps/crm/views.py` | Hoàn thiện hộp thư Facebook theo PSID, lịch sử và hiển thị dữ liệu đã xác minh. |
| `apps/learning/models.py` | Bổ sung trường `Assignment.instructions` cho hướng dẫn chi tiết. |
| `apps/learning/tests.py` | Kiểm thử trường hướng dẫn chi tiết và quy trình bài tập. |
| `apps/learning/views.py` | Hiển thị/nhận hướng dẫn chi tiết khi tạo, sửa và xem bài tập. |
| `apps/portal/tests.py` | Kiểm thử học viên tạo hội thoại CSKH và không tạo Ticket trực tiếp. |
| `apps/portal/views.py` | Luồng tạo hội thoại học viên mặc định về CSKH; trang yêu cầu hỗ trợ chỉ theo dõi Ticket và chuyển học viên về hộp thư khi muốn yêu cầu mới. |
| `apps/students/views.py` | Bổ sung dữ liệu liên kết cho Student 360. |
| `apps/training/tests.py` | Kiểm thử quyền mở lớp của Quản lý và chặn CSKH gọi trực tiếp hành động mở lớp. |
| `apps/training/views.py` | Hoàn thiện trang khóa học/lớp, hiển thị nội dung buổi học và giới hạn tác vụ theo vai trò; CSKH chỉ xếp lớp, Quản lý mới mở lớp. |
| `apps/training/urls.py` | Đổi tiêu đề màn hình tạo lớp thành “Tạo lớp học”, tách nghĩa với thao tác “Quyết định mở lớp”. |

### 3.2. Giao diện – 14 file

| File | Nội dung thay đổi chính |
|---|---|
| `templates/base.html` | Ẩn Nhật ký chăm sóc khỏi menu Trợ giảng; đổi nhãn thành “Nhật ký chăm sóc chủ động”. |
| `templates/care/conversation_detail.html` | Nút tạo Ticket chỉ hiển thị cho CSKH; Trợ giảng đã được bàn giao Ticket có thể tiếp tục nhắn trong hội thoại nguồn. |
| `templates/care/ticket_detail.html` | Phân biệt lịch sử Ticket với hoạt động chăm sóc ngoài hội thoại; chỉ CSKH có form ghi hoạt động chủ động. |
| `templates/crm/facebook_detail.html` | Hiển thị hội thoại Facebook theo PSID và lịch sử liên quan. |
| `templates/feedback/feedback_detail.html` | Hiển thị liên kết Submission/Assignment/Enrollment rõ hơn. |
| `templates/learning/assignment_detail.html` | Tách yêu cầu ngắn gọn và hướng dẫn chi tiết. |
| `templates/portal/assignment_detail.html` | Học viên xem hướng dẫn chi tiết và thông tin bài tập. |
| `templates/portal/classes.html` | Hiển thị nội dung buổi học cho học viên. |
| `templates/portal/conversation_create.html` | Bỏ lựa chọn bộ phận; giải thích học viên nhắn CSKH trước, CSKH chuyển Ticket nếu cần. |
| `templates/portal/feedback.html` | Hiển thị ngữ cảnh bài tập/bài nộp trong Feedback. |
| `templates/portal/support.html` | Thay form tự tạo Ticket bằng hướng dẫn nhắn CSKH và theo dõi Ticket đã được trung tâm tạo. |
| `templates/students/student_360.html` | Bổ sung/hiển thị thông tin chăm sóc, Facebook và Feedback theo bài nộp. |
| `templates/training/class_detail.html` | Tách rõ khu vực “Vận hành lớp (Quản lý)” khỏi thao tác xếp học viên của CSKH. |
| `templates/training/course_detail.html` | Hiển thị các lớp và sĩ số/đăng ký thuộc khóa học. |

### 3.3. Tài liệu, cấu hình dữ liệu – 3 file thay đổi

| File | Nội dung thay đổi chính |
|---|---|
| `README.md` | Cập nhật hướng dẫn cài thư viện bằng `python -m pip`, quy trình Care mới, số test và liên kết báo cáo. |
| `db.sqlite3` | Bản DB đi kèm bản cải tiến có migration `Assignment.instructions`; không có schema change mới trong lần chốt Care này. Sao lưu DB đang sử dụng trước khi thay thế. |

### 3.4. File thêm mới – 4 file

1. `apps/learning/migrations/0002_assignment_instructions.py` – migration bổ sung hướng dẫn chi tiết bài tập, không ghi đè `description` cũ.
2. `docs/IMPROVEMENT_REPORT_2026-11-17.md` – báo cáo cải tiến theo 9 nhóm yêu cầu.
3. `docs/TEST_REPORT_2026-11-17_FINAL.md` – kết quả kiểm thử của phiên bản cuối.
4. `docs/CHANGE_REPORT_FROM_ORIGINAL_2026-11-17.md` – báo cáo đối chiếu này.

**Không có file gốc nào bị xóa.** Không tạo app Django, model, bảng hay service mới.

## 4. Migration và dữ liệu

- Migration mới so với ZIP gốc: `learning.0002_assignment_instructions`.
- `assignment.instructions` là trường nullable, không bắt buộc; nội dung `assignment.description` cũ được giữ nguyên.
- Không có migration mới trong đợt chốt Care; thay đổi luồng Care dùng các bảng hiện có `CONVERSATION`, `MESSAGE`, `CARE_TICKET`, `TICKET_HISTORY`, `CARE_ACTIVITY`.
- Đối chiếu model/migration: `python manage.py makemigrations --check --dry-run` → `No changes detected`.
- Database kèm ZIP: `PRAGMA integrity_check` → `ok`; `PRAGMA foreign_key_check` → không có vi phạm; 3 bản ghi Assignment vẫn tồn tại và cột `instructions` đã có.
- Không chạy `seed_demo` trong quá trình chỉnh sửa cuối; không chủ động ghi dữ liệu demo mới vào DB đính kèm.

## 5. Kiểm thử

Kết quả cuối cùng: **98/98 test đạt**, chạy theo từng nhóm ứng dụng trên Django 5.2.19, Python 3.13 và SQLite.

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

Kiểm tra bổ sung:

- `python manage.py check` → không có lỗi.
- `python manage.py makemigrations --check --dry-run` → không có migration thiếu.
- `python -m compileall` trên `apps/` và `config/` → không có lỗi cú pháp.
- `PRAGMA integrity_check` → `ok`.
- `PRAGMA foreign_key_check` → không có vi phạm.

**Giới hạn kiểm thử:** không chạy lại E2E qua Facebook thật vì cần Meta App/Page, HTTPS và quyền truy cập tài khoản Page; không xác nhận pixel-perfect mẫu chat “Hồng” vì mẫu không có trong ZIP đầu vào. Kết quả E2E ở tài liệu cũ là kết quả của đợt trước, không được tính vào 98 test tự động của phiên bản cuối.

## 6. Cách cập nhật lên máy đang sử dụng

1. Giữ nguyên và sao lưu `db.sqlite3` hiện tại trước khi giải nén/copy mã nguồn.
2. Giải nén ZIP bản cuối; mở thư mục `PHAT_AM_HAY_CRM_DONG_BO/PHAT_AM_HAY_CRM`.
3. Tạo/kích hoạt virtualenv và cài dependencies bằng:

   ```powershell
   python -m pip install -r requirements.txt
   ```

4. Chạy:

   ```powershell
   python manage.py check
   python manage.py migrate
   python manage.py runserver
   ```

5. Không xóa database cũ và không chạy `seed_demo` nếu cần giữ dữ liệu thật.

---

**Lưu ý quan trọng:** ZIP gốc chứa `.venv` và `.git` rất lớn; ZIP cuối chỉ đóng gói mã nguồn, tài liệu, static, templates, migration và DB đi kèm, không đóng gói virtualenv hay lịch sử Git. Các file dự án nguồn bên ngoài hai thư mục môi trường đó được giữ nguyên hoặc cập nhật như danh sách trên.
