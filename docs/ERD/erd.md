# ERD – Phát Âm Hay CRM (bản triển khai, đồng bộ 11/2026)

- Sơ đồ: [`erd.mmd`](erd.mmd) (**nguồn chuẩn**, sinh từ Models bằng `python manage.py export_schema`, đã gồm các bảng bổ sung 11/2026) · [`erd.png`](erd.png) · [`erd.svg`](erd.svg) (ảnh của phiên bản 24 bảng trước đó – xuất lại bằng cách dán `erd.mmd` vào https://mermaid.live hoặc chạy Mermaid CLI)
- Từ điển dữ liệu: [`data_dictionary.md`](data_dictionary.md) · Quan hệ: [`relationship_mapping.md`](relationship_mapping.md)
- DDL thực tế: [`../../database/schema.sql`](../../database/schema.sql) · Ràng buộc: [`../../database/constraints.md`](../../database/constraints.md)
- Tài liệu ERD gốc đã chú thích đồng bộ: [`../ERD_v2.docx`](../ERD_v2.docx)

## 1. Phạm vi

Đúng **24 bảng nghiệp vụ**, giữ nguyên tên bảng và tên cột theo ERD (khai báo `db_table`/`db_column`). Không thêm, không bớt, không đổi tên.
Cột của 24 bảng đã được đối chiếu tự động với tài liệu ERD (212 thuộc tính) – không lệch.

| Kho | Bảng |
|---|---|
| D1 | 1 LEAD · 2 CONSULTATION_LOG · 3 FACEBOOK_INBOUND_MESSAGE |
| D2 | 4 STUDENT |
| D3 | 5 COURSE · 6 CLASS · 7 ENROLLMENT · 8 CLASS_STAFF · 9 SESSION · 10 ATTENDANCE |
| D4 | 11 ASSIGNMENT · 12 ASSIGNMENT_RECIPIENT · 13 SUBMISSION |
| D5 | 14 FEEDBACK |
| D6 | 15 PRONUNCIATION_ERROR · 16 STUDENT_PRONUNCIATION_PROFILE · 17 STUDENT_PRONUNCIATION_ERROR · 18 PRONUNCIATION_HISTORY |
| D7 | 19 CONVERSATION · 20 MESSAGE · 21 CARE_TICKET · 22 TICKET_HISTORY · 23 CARE_ACTIVITY |
| Nền | 24 STAFF |

Bảng hạ tầng Django (`auth_user`, `auth_group`, `django_session`, …) không tính vào 24 bảng.

## 2. Quyết định triển khai

| # | Nội dung | Quyết định |
|---|---|---|
| Q1 | `AUTH_USER_MODEL` | Dùng `django.contrib.auth.User` mặc định (chủ dự án chọn). Vai trò = Group `ADMIN`, `CSKH`, `TEACHER`, `TA`, `STUDENT` tạo bằng migration. Không có ROLE/USER_ROLE |
| Q2 | Migration | Làm lại từ đầu (`0001_initial` mỗi app) – không có dữ liệu thật cần giữ |
| Q3 | Danh sách chờ | Xếp vào lớp chưa mở: gán `class_id`, giữ `WAITLISTED`. Mở lớp (OPEN) → các đăng ký giữ chỗ thành `ACTIVE`. Lớp đủ `max_capacity` → từ chối |
| Q4 | AI | Không triển khai |
| Q5 | `COURSE.duration` | Số buổi học |
| Q6 | `PRONUNCIATION_ERROR.error_category` | Danh sách giá trị cố định (VOWEL, CONSONANT, FINAL_SOUND, STRESS, INTONATION, CONNECTED_SPEECH, OTHER), cho phép NULL như ERD |
| Q7 | Số lần nộp | Không lưu cột riêng; tính từ số SUBMISSION của lượt nhận (`Submission.attempt_number`) |
| Q8 | Xác nhận đăng ký | `ENROLLMENT` chỉ được xác nhận (WAITLISTED) khi `payment_status = PAID` |
| Q9 | Liên kết Lead với học viên đã có | Ghi vào CONSULTATION_LOG; `STUDENT.converted_from_lead` chỉ đặt khi tạo học viên mới (LEAD không có cột học viên chuyển đổi) |
| Q10 | Ticket do học viên tự tạo | Không ghi TICKET_HISTORY ban đầu (`changed_by` NN → STAFF); lịch sử bắt đầu từ thao tác đầu tiên của nhân sự |
| Q11 | CONVERSATION | Chỉ nhân sự mở (`created_by` NN → STAFF); học viên nhắn trong hội thoại đã mở, gửi yêu cầu mới qua ticket |
| Q12 | CARE_ACTIVITY | Không có cột kênh → ghi kênh trong nội dung; loại hoạt động phân theo vai trò |
| Q13 | `select_for_update` | Có tác dụng trên PostgreSQL; trên SQLite (dev) là no-op – SQLite khóa ghi toàn DB nên vẫn tuần tự |

## 3. Trạng thái (CHECK trong DB)

| Bảng | Trường | Giá trị |
|---|---|---|
| LEAD | lead_status | NEW, CONSULTING, REGISTERED, CONVERTED, NOT_CONTINUING |
| STUDENT | student_status | ACTIVE, INACTIVE |
| ENROLLMENT | enrollment_status / payment_status | PENDING, WAITLISTED, ACTIVE, COMPLETED, CANCELLED / UNPAID, PAID |
| COURSE | course_status | ACTIVE, INACTIVE |
| CLASS | class_status | PLANNED, WAITING, OPEN, IN_PROGRESS, COMPLETED, CANCELLED |
| CLASS_STAFF | assignment_status | ACTIVE, INACTIVE |
| SESSION | session_status | SCHEDULED, COMPLETED, CANCELLED |
| ATTENDANCE | attendance_status | PRESENT, ABSENT, LATE, EXCUSED |
| ASSIGNMENT | assignment_status | DRAFT, PUBLISHED, CLOSED, CANCELLED |
| ASSIGNMENT_RECIPIENT | recipient_status | ASSIGNED, CANCELLED |
| SUBMISSION | submission_status | SUBMITTED, LATE, UNDER_REVIEW, REVIEWED, CANCELLED |
| FEEDBACK | feedback_status | DRAFT, PENDING_REVIEW, APPROVED, REJECTED |
| PRONUNCIATION_ERROR | error_status | ACTIVE, INACTIVE |
| STUDENT_PRONUNCIATION_ERROR | current_status | NEW, IMPROVING, IMPROVED |
| CONVERSATION | conversation_status | OPEN, CLOSED |
| CARE_TICKET | ticket_status | NEW, IN_PROGRESS, WAITING_RESPONSE, RESOLVED, CLOSED |
| STAFF | staff_status | ACTIVE, INACTIVE |
| auth_user | is_active | TRUE, FALSE (độc lập với staff_status) |

## 4. Ràng buộc DB-01 … DB-30: nơi kiểm soát và kiểm thử

| Mã | Ràng buộc | Kiểm soát | Kiểm thử tự động |
|---|---|---|---|
| DB-01 | 1 Lead → tối đa 1 Student | UNIQUE `student.converted_from_lead_id` | crm `test_one_lead_max_one_student` |
| DB-02 | REGISTERED chỉ khi đã xác nhận ĐK + thanh toán | `crm.services.confirm_registration` (bắt buộc tích xác nhận thanh toán; tạo log REGISTRATION_CONFIRMED); `save_lead` cấm đặt tay | crm `test_registered_requires_payment_confirmation`, `test_cannot_set_registered_by_hand` |
| DB-03 | CONVERTED sau khi tạo/liên kết Student | `convert_lead` + `admit_converted_lead`, một transaction | crm `test_full_conversion_…`, `test_conversion_rolls_back_on_error` |
| DB-04 | Course của Enrollment = Course của Class | `Enrollment.clean`, `place_in_class` | training `test_course_must_match_class` |
| DB-05 | ≤ 1 Enrollment ACTIVE / học viên | UNIQUE có điều kiện + service | training `test_one_active_enrollment_per_student` |
| DB-06 | Không vượt sức chứa | `place_in_class` (đếm WAITLISTED giữ chỗ + ACTIVE) | training `test_capacity_max_rejected` |
| DB-07 | 1 Attendance / Session / Enrollment | UNIQUE(session_id, enrollment_id); service cập nhật bản ghi cũ | training `test_ta_records_attendance_once_per_session` |
| DB-08 | Enrollment điểm danh cùng Class với Session | `record_attendance` | training `test_attendance_enrollment_must_belong_to_class` |
| DB-09 | Recipient thuộc Class của Assignment | `publish_assignment`/`sync_recipients` chỉ lấy Enrollment ACTIVE của lớp | learning `test_publish_creates_recipient_per_active_enrollment` |
| DB-10 | Giao 1 lần / Enrollment | UNIQUE(assignment_id, enrollment_id); `get_or_create` | (ràng buộc DB – kiểm tra trong constraints.md) |
| DB-11 | Số lần nộp ≤ giới hạn | `learning.services.submit` | learning `test_resubmission_limits_and_single_final`, `test_no_resubmission_when_not_allowed` |
| DB-12 | ≤ 1 bài is_final / recipient | UNIQUE có điều kiện | learning `test_resubmission_limits_and_single_final` |
| DB-13 | Submission của Feedback đúng Enrollment | `create_feedback` | feedback `test_submission_must_match_enrollment` |
| DB-14 | Tin Facebook không cùng lúc Lead & Student | CHECK | crm `test_cannot_link_both_lead_and_student` |
| DB-15 | Mỗi tin gốc đồng bộ 1 lần | UNIQUE `external_message_id` | crm `test_inbound_stored_once_…` |
| DB-16 | Ticket & Conversation cùng Student | `create_ticket` | care `test_ticket_conversation_same_student` |
| DB-17 | Care Activity & Ticket cùng Student | `log_activity` | care `test_activity_ticket_same_student` |
| DB-18 | 1 hồ sơ phát âm / học viên | OneToOne | (ràng buộc DB) |
| DB-19 | Lịch sử thuộc 1 lỗi cụ thể | FK NN | pronunciation `test_record_no_duplicate_open_error_and_history` |
| DB-20 | Chuyển trạng thái hợp lệ | `change_error_status` + CHECK cặp (old,new) | pronunciation `test_status_flow_…`, `test_invalid_transition_rejected_by_db` |
| DB-21 | Thao tác theo quyền | Group + `role_required` / `require_staff` | portal `test_role_based_staff_pages`, `test_student_blocked_from_staff_ui`, `test_staff_cannot_use_portal` |
| DB-22 | Chỉ thao tác lớp được phân công | `is_class_staff` (CLASS_STAFF ACTIVE) | training `test_unassigned_staff_cannot_record`; students `test_teacher_limited_to_assigned_classes` |
| DB-23 | Tin Facebook ↔ Conversation cùng Student | `link_message_to_student` + CHECK | crm `test_student_link_conversation_must_match` |
| DB-24 | Người giao bài là GV được phân công | `_require_class_teacher` | learning `test_only_assigned_teacher_creates` |
| DB-25 | Chỉ người có thẩm quyền xác nhận lỗi phát âm | `_require_teacher_of`; danh mục chỉ ADMIN | pronunciation `test_ta_and_cskh_cannot_record`, `test_catalog_admin_only_code_upper` |
| DB-26 | Lưu người phụ trách cũ/mới | `assign_ticket` ghi TICKET_HISTORY cùng transaction | care `test_scope_routing_…` |
| DB-27 | Người thực hiện → STAFF | FK → `staff` | accounts `test_business_actor_fields_reference_staff` |
| DB-28 | 1 tài khoản ↔ ≤ 1 STAFF | OneToOne | accounts `test_one_staff_per_account_and_unique_code` |
| DB-29 | 1 học viên ↔ ≤ 1 tài khoản | OneToOne nullable | accounts `test_one_account_per_student` |
| DB-30 | Khóa tài khoản ≠ nghỉ việc | `is_active` và `staff_status` độc lập | accounts `test_locked_account_vs_staff_status_independent` |


## 5. Cập nhật 22/11/2026 – bảng và trường bổ sung

Mục tiêu: hiện thực các nghiệp vụ mới (đánh giá đầu vào, gửi tin Facebook, lịch sử sửa nhật ký tư vấn) với thay đổi tối thiểu. Mọi trường thêm vào bảng cũ đều **NULL được** hoặc có mặc định nên migration không phá dữ liệu.

| Kho | Bảng / trường | Loại thay đổi | Lý do |
|---|---|---|---|
| D1 | `PLACEMENT_ASSESSMENT` | Bảng mới | Yêu cầu đánh giá đầu vào CSKH → Giáo viên: tệp ghi âm/tài liệu, trạng thái, điểm, trình độ/khóa đề xuất, người & thời điểm đánh giá, gửi kết quả. Trường cũ `LEAD.initial_assessment` chỉ chứa văn bản, không đủ cho quy trình. |
| D1 | `PLACEMENT_ASSESSMENT_HISTORY` | Bảng mới | Lịch sử xử lý (chỉ thêm), lưu ảnh chụp kết quả cũ khi Quản lý mở lại. |
| D1 | `CONSULTATION_LOG_REVISION` | Bảng mới | Cho phép sửa nhật ký tư vấn mà không mất nội dung trước/sau. |
| D1 | `CONSULTATION_LOG.updated_at`, `updated_by` | Trường mới (NULL) | Người/thời điểm sửa gần nhất. |
| D1 | `FACEBOOK_INBOUND_MESSAGE.attachment_type`, `inquiry_type`, `acknowledged_at`, `acknowledged_by`, `is_demo` | Trường mới | Loại tệp (ảnh/tệp), nhóm nội dung (xác nhận đăng ký, học phí, lịch học…), đánh dấu CSKH đã tiếp nhận, tách dữ liệu DEMO. |
| D1 | `FACEBOOK_OUTBOUND_MESSAGE` | Bảng mới | Tin trả lời gửi qua Graph API: trạng thái gửi (PENDING/SENT/FAILED/BLOCKED), trạng thái nhận (DELIVERED/READ), `external_message_id` UNIQUE, mã lỗi Meta. CHECK: SENT bắt buộc có message_id (trừ DEMO). |
| D1 | `FACEBOOK_WEBHOOK_EVENT` | Bảng mới | Nhật ký webhook; `event_key` UNIQUE để không xử lý trùng khi Meta gửi lại; lưu lỗi xử lý. |
| D3 | `SESSION.session_status` | Đổi nhãn | Sắp diễn ra / Đã học / Đã hủy (giá trị lưu trữ không đổi). |
| D4 | `ASSIGNMENT.session_id` | FK mới (NULL) | Quan hệ Class → Session → Assignment → Submission. Migration tự gắn bài tập cũ vào buổi cùng lớp có cùng bài học nếu xác định được duy nhất. |
| D5 | `FEEDBACK.score` | Trường mới (NULL, CHECK 0–10) | Giáo viên nhập điểm khi chấm bài. |
| D7 | `CARE_TICKET.due_at` | Trường mới (NULL) | Hạn xử lý yêu cầu. |
| D7 | `CARE_ACTIVITY` | **Legacy** – giữ nguyên | Không còn màn hình tạo/sửa; giữ bảng để bảo toàn lịch sử. Chỉ đề xuất xóa sau khi xuất lưu trữ dữ liệu cũ. |

Quan hệ mới: `LEAD 1–N PLACEMENT_ASSESSMENT 1–N PLACEMENT_ASSESSMENT_HISTORY`; `STAFF 1–N PLACEMENT_ASSESSMENT` (requested_by, assigned_teacher, evaluated_by); `COURSE 1–N PLACEMENT_ASSESSMENT` (recommended_course); `CONSULTATION_LOG 1–N CONSULTATION_LOG_REVISION`; `FACEBOOK_INBOUND_MESSAGE 1–N FACEBOOK_OUTBOUND_MESSAGE` (reply_to); `LEAD/STUDENT 1–N FACEBOOK_OUTBOUND_MESSAGE`; `SESSION 1–N ASSIGNMENT`.

Ràng buộc chính bổ sung: `uq_assess_open_per_lead_teacher` (một yêu cầu đang mở cho mỗi cặp Lead–Giáo viên), `ck_assess_completed_has_result`, `ck_assess_*_score_range`, `ck_fb_out_sent_has_mid`, `ck_fb_out_not_both_lead_student`, `ck_feedback_score_range`; `facebook_webhook_event.event_key` UNIQUE; `facebook_outbound_message.external_message_id` UNIQUE.
