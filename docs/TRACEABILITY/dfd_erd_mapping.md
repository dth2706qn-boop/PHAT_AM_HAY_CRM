# Đối chiếu DFD – ERD – Django (sau đồng bộ 11/2026)

## 1. Kho dữ liệu ↔ 24 bảng ↔ Django

| Kho | Tên kho (DFD) | Bảng ERD | Django model | App |
|---|---|---|---|---|
| D1 | Lead và Nhật ký tư vấn | LEAD, CONSULTATION_LOG, FACEBOOK_INBOUND_MESSAGE | `Lead`, `ConsultationLog`, `FacebookInboundMessage` | `crm` |
| D2 | Hồ sơ học viên | STUDENT | `Student` | `students` |
| D3 | Khóa học và Lớp học | COURSE, CLASS, ENROLLMENT, CLASS_STAFF, SESSION, ATTENDANCE | `Course`, `Class`, `Enrollment`, `ClassStaff`, `Session`, `Attendance` | `training` |
| D4 | Bài tập và Bài nộp | ASSIGNMENT, ASSIGNMENT_RECIPIENT, SUBMISSION | `Assignment`, `AssignmentRecipient`, `Submission` | `learning` |
| D5 | Phản hồi bài tập (Feedback) | FEEDBACK | `Feedback` | `feedback` |
| D6 | Hồ sơ và Danh mục phát âm | PRONUNCIATION_ERROR, STUDENT_PRONUNCIATION_PROFILE, STUDENT_PRONUNCIATION_ERROR, PRONUNCIATION_HISTORY | `PronunciationError`, `StudentPronunciationProfile`, `StudentPronunciationError`, `PronunciationHistory` | `pronunciation` |
| D7 | Chăm sóc học viên | CONVERSATION, MESSAGE, CARE_TICKET, TICKET_HISTORY, CARE_ACTIVITY | `Conversation`, `Message`, `CareTicket`, `TicketHistory`, `CareActivity` | `care` |
| Nền | Nhân sự (dùng chung) | STAFF | `Staff` | `accounts` |
| Hạ tầng | Tài khoản, vai trò | (không thuộc 24 bảng) `auth_user`, `auth_group` | `django.contrib.auth` | — |

Tổng: 3 + 1 + 6 + 3 + 1 + 4 + 5 + 1 = **24 bảng** (kiểm tra tự động: `apps.accounts.tests.SchemaTests.test_exactly_24_business_tables_with_pk`).
Student 360° là màn hình tổng hợp D1–D7, không phải kho riêng.

## 2. Tiến trình ↔ đọc/ghi ↔ hiện thực

| Tiến trình | Đọc | Ghi | Service | Người thực hiện |
|---|---|---|---|---|
| 1.1 Tiếp nhận & tạo Lead | D1, D2 (kiểm tra trùng) | D1: LEAD, FACEBOOK_INBOUND_MESSAGE | `save_lead`, `find_duplicates`, webhook, `link_message_to_lead/student`, `ignore_message` | CSKH, Quản lý; Facebook (tự động) |
| 1.2 Tư vấn | D1, D3 (COURSE) | D1: CONSULTATION_LOG, LEAD.lead_status | `log_consultation` | CSKH |
| 1.3 Đánh giá đầu vào | D1 | D1: LEAD.initial_assessment, CONSULTATION_LOG (PLACEMENT_TEST) | `record_initial_assessment` | Giáo viên |
| 1.4 Xác nhận thanh toán & chuyển đổi | D1 | D1: CONSULTATION_LOG (REGISTRATION_CONFIRMED), LEAD → REGISTERED → CONVERTED | `confirm_registration`, `convert_lead` | CSKH, Quản lý |
| 2.1 Thiết lập chương trình & lớp | — | D3: COURSE, CLASS, SESSION | Form khóa học/lớp, `save_session` | Quản lý |
| 2.2 Xếp lớp & lập lịch | D2, D3 | D2: STUDENT (từ 1.4); D3: ENROLLMENT, CLASS.class_status | `admit_converted_lead`, `create_enrollment`, `confirm_payment`, `confirm_enrollment`, `place_in_class`, `open_class`, `change_class_status` | CSKH (xếp lớp), Quản lý (mở lớp) |
| 2.3 Phân công giảng dạy | D3 | D3: CLASS_STAFF | `assign_staff`, `end_staff_assignment` | Quản lý |
| 2.4 Điểm danh | D3 | D3: ATTENDANCE | `record_attendance` | Trợ giảng, Giáo viên được phân công |
| 3.1 Giao bài | D3 | D4: ASSIGNMENT, ASSIGNMENT_RECIPIENT | `save_assignment`, `publish_assignment` | Giáo viên được phân công |
| 3.2 Bài nộp | D4 | D4: SUBMISSION | `submit` | Học viên |
| 3.3 Đánh giá & lỗi phát âm | D4, D6 (danh mục) | D5: FEEDBACK; D4: SUBMISSION.status; D6: hồ sơ, lỗi, lịch sử | `create_feedback`, `approve_feedback`, `record_student_error`, `change_error_status` | Giáo viên (duyệt, lỗi phát âm), Trợ giảng (soạn nháp) |
| 3.4 Phản hồi kết quả | D5 (APPROVED), D6 | — | Cổng học viên | Học viên |
| 4.1 Student 360° | D1–D7 | — | `student_360` | CSKH, Quản lý; GV/TA theo lớp |
| 4.2 Tiếp nhận & phân loại | D2, D7 | D7: CARE_TICKET, TICKET_HISTORY, CONVERSATION, MESSAGE | `create_ticket`, `assign_ticket`, `open_conversation`, `send_message` | Học viên, CSKH, Trợ giảng |
| 4.3 Xử lý & chăm sóc | D7 | D7: CARE_TICKET, TICKET_HISTORY, CARE_ACTIVITY | `change_ticket_status`, `log_activity`, `close_conversation` | CSKH (dịch vụ), Trợ giảng (học tập) |
| EE-05 Báo cáo | D1–D7 | — | `dashboard.reports` | Quản lý |

## 3. Luồng ngoài (External Entities)

| EE | Vai trò hệ thống | Group | Hồ sơ |
|---|---|---|---|
| EE-01 Học viên | Cổng `/hoc-vien/` | STUDENT | STUDENT.user_id (nullable – HV chưa cấp tài khoản vẫn được quản lý) |
| EE-02 CSKH | Giao diện quản lý | CSKH | STAFF (staff_type CSKH) |
| EE-03 Giáo viên | Giao diện quản lý | TEACHER | STAFF (TEACHER) |
| EE-04 Trợ giảng | Giao diện quản lý | TA | STAFF (TEACHING_ASSISTANT) |
| EE-05 Quản lý trung tâm | Giao diện quản lý + Django Admin | ADMIN | STAFF (MANAGER) |
| EE-06 Facebook Page Messenger | Webhook inbound | — | FACEBOOK_INBOUND_MESSAGE |
