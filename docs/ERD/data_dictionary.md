# Data Dictionary – Phát Âm Hay CRM

> Tự sinh từ Django Models bằng `python manage.py export_schema` – không sửa tay.
> NN = NOT NULL; NULL = cho phép rỗng; PK/FK/UQ = khóa chính/khóa ngoại/duy nhất.

## 1. LEAD (D1) – Khách hàng tiềm năng (Lead)

_Bảng 1. LEAD._  ·  Model Django: `apps.crm.models.Lead`

| Cột (DB) | Kiểu SQLite | NULL | Khóa | Mặc định | Giá trị cho phép | Ý nghĩa |
|---|---|---|---|---|---|---|
| `lead_id` | integer | NN | PK |  |  | Mã khách hàng tiềm năng (lead) (khóa chính, tự tăng) |
| `full_name` | varchar(150) | NN |  |  |  | Họ và tên |
| `phone` | varchar(20) | NN |  |  |  | Số điện thoại |
| `email` | varchar(254) | NULL |  |  |  | Email |
| `lead_source` | varchar(50) | NN |  |  | FACEBOOK, ZALO, WEBSITE, PHONE, WALK_IN, REFERRAL, OTHER | Nguồn Lead |
| `learning_need` | text | NULL |  |  |  | Nhu cầu học tập |
| `initial_assessment` | text | NULL |  |  |  | Đánh giá đầu vào |
| `lead_status` | varchar(30) | NN |  | NEW | NEW, CONSULTING, REGISTERED, CONVERTED, NOT_CONTINUING | Trạng thái Lead |
| `assigned_to` | bigint | NULL | FK → STAFF.staff_id |  |  | CSKH phụ trách |
| `created_at` | datetime | NN |  | now() |  | Thời điểm tạo |
| `updated_at` | datetime | NN |  | now() (tự động) |  | Cập nhật gần nhất |

**Ràng buộc:** `ck_lead_lead_status_valid`, `ck_lead_lead_source_valid`

## 2. CONSULTATION_LOG (D1) – Nhật ký tư vấn

_Bảng 2. CONSULTATION_LOG – mỗi lần tư vấn là một bản ghi mới (không ghi đè)._  ·  Model Django: `apps.crm.models.ConsultationLog`

| Cột (DB) | Kiểu SQLite | NULL | Khóa | Mặc định | Giá trị cho phép | Ý nghĩa |
|---|---|---|---|---|---|---|
| `consultation_log_id` | integer | NN | PK |  |  | Mã nhật ký tư vấn (khóa chính, tự tăng) |
| `lead_id` | bigint | NN | FK → LEAD.lead_id |  |  | Lead |
| `performed_by` | bigint | NN | FK → STAFF.staff_id |  |  | Nhân viên thực hiện |
| `interaction_type` | varchar(50) | NN |  |  | CONSULTATION, FOLLOW_UP, PLACEMENT_TEST, REGISTRATION_CONFIRMED, OTHER | Loại tương tác |
| `channel` | varchar(30) | NN |  |  | PHONE, ZALO, FACEBOOK, EMAIL, IN_PERSON, OTHER | Kênh tương tác |
| `content` | text | NN |  |  |  | Nội dung trao đổi |
| `result` | text | NULL |  |  |  | Kết quả tư vấn |
| `next_follow_up_at` | datetime | NULL |  |  |  | Dự kiến liên hệ tiếp |
| `interaction_at` | datetime | NN |  | now() |  | Thời điểm tương tác |
| `updated_at` | datetime | NULL |  |  |  | Thời điểm chỉnh sửa gần nhất |
| `updated_by` | bigint | NULL | FK → STAFF.staff_id |  |  | Người chỉnh sửa gần nhất |

**Ràng buộc:** `ck_consultation_log_interaction_type_valid`, `ck_consultation_log_channel_valid`

## 3. FACEBOOK_INBOUND_MESSAGE (D1) – Tin nhắn Facebook đến

_Bảng 3. FACEBOOK_INBOUND_MESSAGE – chỉ lưu tin nhắn ĐẾN (không gửi từ CRM)._  ·  Model Django: `apps.crm.models.FacebookInboundMessage`

| Cột (DB) | Kiểu SQLite | NULL | Khóa | Mặc định | Giá trị cho phép | Ý nghĩa |
|---|---|---|---|---|---|---|
| `facebook_message_id` | integer | NN | PK |  |  | Mã tin nhắn facebook đến (khóa chính, tự tăng) |
| `external_message_id` | varchar(255) | NN | UQ |  |  | Mã tin nhắn gốc (mid) |
| `sender_id` | varchar(255) | NN |  |  |  | ID người gửi (PSID) |
| `sender_name` | varchar(150) | NULL |  |  |  | Tên người gửi |
| `content` | text | NULL |  |  |  | Nội dung |
| `attachment_url` | varchar(1000) | NULL |  |  |  | Tệp đính kèm |
| `received_at` | datetime | NN |  | now() |  | Thời điểm nhận |
| `verification_status` | varchar(30) | NN |  | UNVERIFIED | UNVERIFIED, LEAD, STUDENT, IGNORED | Trạng thái xác minh |
| `linked_lead_id` | bigint | NULL | FK → LEAD.lead_id |  |  | Lead liên kết |
| `linked_student_id` | bigint | NULL | FK → STUDENT.student_id |  |  | Học viên liên kết |
| `conversation_id` | bigint | NULL | FK → CONVERSATION.conversation_id |  |  | Hội thoại nội bộ liên kết |
| `attachment_type` | varchar(30) | NULL |  |  |  | Loại tệp đính kèm |
| `inquiry_type` | varchar(30) | NULL |  |  | REGISTRATION_CONFIRM, INFO_CONFIRM, COURSE_CONSULT, TUITION, SCHEDULE, CURRICULUM, OTHER | Nhóm nội dung |
| `acknowledged_at` | datetime | NULL |  |  |  | Thời điểm CSKH tiếp nhận |
| `acknowledged_by` | bigint | NULL | FK → STAFF.staff_id |  |  | CSKH tiếp nhận |
| `is_demo` | bool | NN |  | False |  | Dữ liệu DEMO |

**Ràng buộc:** `ck_facebook_inbound_message_verification_status_valid`, `ck_fb_msg_inquiry_type_valid`, `ck_fb_msg_not_both_lead_student`, `ck_fb_msg_conversation_requires_student`, `ck_fb_msg_status_matches_link`

## 4. CONSULTATION_LOG_REVISION (D1) – Lịch sử chỉnh sửa nhật ký tư vấn

_Ảnh chụp nội dung TRƯỚC và SAU mỗi lần CSKH sửa một dòng Nhật ký tư vấn (chỉ thêm mới)._  ·  Model Django: `apps.crm.models.ConsultationLogRevision`

| Cột (DB) | Kiểu SQLite | NULL | Khóa | Mặc định | Giá trị cho phép | Ý nghĩa |
|---|---|---|---|---|---|---|
| `revision_id` | integer | NN | PK |  |  | Mã lịch sử chỉnh sửa nhật ký tư vấn (khóa chính, tự tăng) |
| `consultation_log_id` | bigint | NN | FK → CONSULTATION_LOG.consultation_log_id |  |  | Nhật ký tư vấn |
| `edited_by` | bigint | NN | FK → STAFF.staff_id |  |  | Người chỉnh sửa |
| `edited_at` | datetime | NN |  | now() |  | Thời điểm chỉnh sửa |
| `old_content` | text | NN |  |  |  | Nội dung trước |
| `old_result` | text | NULL |  |  |  | Kết quả trước |
| `old_next_follow_up_at` | datetime | NULL |  |  |  | Hẹn liên hệ trước |
| `new_content` | text | NN |  |  |  | Nội dung sau |
| `new_result` | text | NULL |  |  |  | Kết quả sau |
| `new_next_follow_up_at` | datetime | NULL |  |  |  | Hẹn liên hệ sau |
| `edit_reason` | varchar(255) | NULL |  |  |  | Lý do chỉnh sửa |

## 5. PLACEMENT_ASSESSMENT (D1) – Yêu cầu đánh giá đầu vào

_Yêu cầu đánh giá đầu vào: CSKH gửi bài làm/ghi âm của Lead, Giáo viên được phân công đánh giá._  ·  Model Django: `apps.crm.models.PlacementAssessment`

| Cột (DB) | Kiểu SQLite | NULL | Khóa | Mặc định | Giá trị cho phép | Ý nghĩa |
|---|---|---|---|---|---|---|
| `assessment_id` | integer | NN | PK |  |  | Mã yêu cầu đánh giá đầu vào (khóa chính, tự tăng) |
| `lead_id` | bigint | NN | FK → LEAD.lead_id |  |  | Lead |
| `requested_by` | bigint | NN | FK → STAFF.staff_id |  |  | CSKH gửi yêu cầu |
| `assigned_teacher` | bigint | NN | FK → STAFF.staff_id |  |  | Giáo viên phụ trách |
| `request_note` | text | NN |  |  |  | Nội dung cần đánh giá |
| `candidate_work` | text | NULL |  |  |  | Bài làm của ứng viên (văn bản) |
| `audio_file` | varchar(255) | NULL |  |  |  | File ghi âm |
| `audio_url` | varchar(1000) | NULL |  |  |  | Link ghi âm (Drive/Cloud) |
| `attachment_file` | varchar(255) | NULL |  |  |  | Tài liệu đính kèm |
| `attachment_url` | varchar(1000) | NULL |  |  |  | Link tài liệu (Drive/Cloud) |
| `assessment_status` | varchar(20) | NN |  | PENDING | PENDING, ACCEPTED, IN_PROGRESS, COMPLETED, CANCELLED | Trạng thái |
| `requested_at` | datetime | NN |  | now() |  | Thời điểm gửi yêu cầu |
| `accepted_at` | datetime | NULL |  |  |  | Thời điểm tiếp nhận |
| `started_at` | datetime | NULL |  |  |  | Thời điểm bắt đầu đánh giá |
| `evaluated_at` | datetime | NULL |  |  |  | Thời điểm đánh giá |
| `result_sent_at` | datetime | NULL |  |  |  | Thời điểm gửi kết quả |
| `cancelled_at` | datetime | NULL |  |  |  | Thời điểm hủy |
| `cancel_reason` | varchar(255) | NULL |  |  |  | Lý do hủy |
| `evaluated_by` | bigint | NULL | FK → STAFF.staff_id |  |  | Người đánh giá |
| `pronunciation_score` | decimal | NULL |  |  |  | Điểm phát âm (0–10) |
| `english_score` | decimal | NULL |  |  |  | Điểm năng lực tiếng Anh (0–10) |
| `pronunciation_result` | text | NULL |  |  |  | Nhận xét phát âm |
| `english_result` | text | NULL |  |  |  | Nhận xét năng lực tiếng Anh |
| `recommended_level` | varchar(50) | NULL |  |  |  | Trình độ đề xuất |
| `recommended_course_id` | bigint | NULL | FK → COURSE.course_id |  |  | Khóa học đề xuất |
| `teacher_comment` | text | NULL |  |  |  | Nhận xét chung của Giáo viên |
| `updated_at` | datetime | NN |  | now() (tự động) |  | Cập nhật gần nhất |

**Ràng buộc:** `ck_placement_assessment_assessment_status_valid`, `ck_assess_pron_score_range`, `ck_assess_english_score_range`, `ck_assess_completed_has_result`, `ck_assess_cancelled_has_time`, `uq_assess_open_per_lead_teacher`

## 6. PLACEMENT_ASSESSMENT_HISTORY (D1) – Lịch sử đánh giá đầu vào

_Lịch sử xử lý yêu cầu đánh giá đầu vào – chỉ thêm mới, kèm ảnh chụp kết quả trước khi sửa._  ·  Model Django: `apps.crm.models.PlacementAssessmentHistory`

| Cột (DB) | Kiểu SQLite | NULL | Khóa | Mặc định | Giá trị cho phép | Ý nghĩa |
|---|---|---|---|---|---|---|
| `history_id` | integer | NN | PK |  |  | Mã lịch sử đánh giá đầu vào (khóa chính, tự tăng) |
| `assessment_id` | bigint | NN | FK → PLACEMENT_ASSESSMENT.assessment_id |  |  | Yêu cầu đánh giá |
| `action` | varchar(20) | NN |  |  | CREATED, ACCEPTED, STARTED, DRAFT_SAVED, RESULT_SENT, REOPENED, REASSIGNED, CANCELLED | Thao tác |
| `old_status` | varchar(20) | NULL |  |  | PENDING, ACCEPTED, IN_PROGRESS, COMPLETED, CANCELLED | Trạng thái trước |
| `new_status` | varchar(20) | NN |  |  | PENDING, ACCEPTED, IN_PROGRESS, COMPLETED, CANCELLED | Trạng thái sau |
| `performed_by` | bigint | NN | FK → STAFF.staff_id |  |  | Người thực hiện |
| `note` | text | NULL |  |  |  | Ghi chú |
| `snapshot` | text | NULL |  |  |  | Kết quả trước khi thay đổi |
| `created_at` | datetime | NN |  | now() |  | Thời điểm |

**Ràng buộc:** `ck_placement_assessment_history_action_valid`

## 7. FACEBOOK_OUTBOUND_MESSAGE (D1) – Tin nhắn Facebook gửi đi

_Tin nhắn trả lời gửi tới khách qua Graph API (Send API). Chỉ SENT khi Meta trả message_id._  ·  Model Django: `apps.crm.models.FacebookOutboundMessage`

| Cột (DB) | Kiểu SQLite | NULL | Khóa | Mặc định | Giá trị cho phép | Ý nghĩa |
|---|---|---|---|---|---|---|
| `outbound_id` | integer | NN | PK |  |  | Mã tin nhắn facebook gửi đi (khóa chính, tự tăng) |
| `recipient_psid` | varchar(255) | NN |  |  |  | PSID người nhận |
| `content` | text | NN |  |  |  | Nội dung |
| `source` | varchar(20) | NN |  | CRM | CRM, PAGE_ECHO | Nguồn |
| `sent_by` | bigint | NULL | FK → STAFF.staff_id |  |  | CSKH gửi |
| `reply_to_id` | bigint | NULL | FK → FACEBOOK_INBOUND_MESSAGE.facebook_message_id |  |  | Trả lời tin |
| `linked_lead_id` | bigint | NULL | FK → LEAD.lead_id |  |  | Lead liên kết |
| `linked_student_id` | bigint | NULL | FK → STUDENT.student_id |  |  | Học viên liên kết |
| `messaging_type` | varchar(20) | NN |  | RESPONSE |  | Loại gửi (messaging_type) |
| `message_tag` | varchar(40) | NULL |  |  |  | Message tag |
| `send_status` | varchar(20) | NN |  | PENDING | PENDING, SENT, FAILED, BLOCKED | Trạng thái gửi |
| `delivery_status` | varchar(20) | NN |  | UNKNOWN | UNKNOWN, DELIVERED, READ | Trạng thái nhận |
| `external_message_id` | varchar(255) | NULL | UQ |  |  | Message ID do Meta trả về |
| `error_code` | varchar(30) | NULL |  |  |  | Mã lỗi |
| `error_message` | text | NULL |  |  |  | Chi tiết lỗi |
| `created_at` | datetime | NN |  | now() |  | Thời điểm tạo |
| `sent_at` | datetime | NULL |  |  |  | Thời điểm gửi thành công |
| `delivered_at` | datetime | NULL |  |  |  | Thời điểm khách nhận |
| `read_at` | datetime | NULL |  |  |  | Thời điểm khách xem |
| `is_demo` | bool | NN |  | False |  | Dữ liệu DEMO |

**Ràng buộc:** `ck_facebook_outbound_message_source_valid`, `ck_facebook_outbound_message_send_status_valid`, `ck_facebook_outbound_message_delivery_status_valid`, `ck_fb_out_sent_has_mid`, `ck_fb_out_not_both_lead_student`

## 8. FACEBOOK_WEBHOOK_EVENT (D1) – Sự kiện webhook Facebook

_Nhật ký sự kiện webhook Meta – khóa duy nhất theo sự kiện để không xử lý trùng khi Meta gửi lại._  ·  Model Django: `apps.crm.models.FacebookWebhookEvent`

| Cột (DB) | Kiểu SQLite | NULL | Khóa | Mặc định | Giá trị cho phép | Ý nghĩa |
|---|---|---|---|---|---|---|
| `webhook_event_id` | integer | NN | PK |  |  | Mã sự kiện webhook facebook (khóa chính, tự tăng) |
| `event_key` | varchar(128) | NN | UQ |  |  | Khóa sự kiện |
| `event_type` | varchar(30) | NN |  |  |  | Loại sự kiện |
| `sender_psid` | varchar(255) | NULL |  |  |  | PSID |
| `payload` | text | NN |  |  |  | Nội dung sự kiện |
| `process_status` | varchar(20) | NN |  | PROCESSED | PROCESSED, IGNORED, FAILED | Kết quả xử lý |
| `error_message` | text | NULL |  |  |  | Lỗi |
| `delivery_count` | integer | NN |  | 1 |  | Số lần Meta gửi |
| `received_at` | datetime | NN |  | now() |  | Nhận lần đầu |
| `last_received_at` | datetime | NN |  | now() |  | Nhận gần nhất |

**Ràng buộc:** `ck_facebook_webhook_event_process_status_valid`

## 9. STUDENT (D2) – Học viên

_Bảng 4. STUDENT – một hồ sơ duy nhất / học viên._  ·  Model Django: `apps.students.models.Student`

| Cột (DB) | Kiểu SQLite | NULL | Khóa | Mặc định | Giá trị cho phép | Ý nghĩa |
|---|---|---|---|---|---|---|
| `student_id` | integer | NN | PK |  |  | Mã học viên (khóa chính, tự tăng) |
| `converted_from_lead_id` | bigint | NULL | FK → LEAD.lead_id, UQ |  |  | Lead tạo ra hồ sơ |
| `full_name` | varchar(150) | NN |  |  |  | Họ và tên |
| `phone` | varchar(20) | NN |  |  |  | Số điện thoại |
| `email` | varchar(254) | NULL |  |  |  | Email |
| `date_of_birth` | date | NULL |  |  |  | Ngày sinh |
| `contact_preference` | varchar(30) | NULL |  |  | PHONE, ZALO, FACEBOOK, EMAIL, CRM_CHAT | Kênh liên hệ ưu tiên |
| `student_status` | varchar(20) | NN |  | ACTIVE | ACTIVE, INACTIVE | Trạng thái học viên |
| `created_at` | datetime | NN |  | now() |  | Ngày tạo hồ sơ |
| `updated_at` | datetime | NN |  | now() (tự động) |  | Ngày cập nhật |
| `user_id` | bigint | NULL | FK → AUTH_USER.id, UQ |  |  | Tài khoản đăng nhập |

**Ràng buộc:** `ck_student_student_status_valid`, `ck_student_contact_preference_valid`

## 10. COURSE (D3) – Khóa học

_Bảng 5. COURSE._  ·  Model Django: `apps.training.models.Course`

| Cột (DB) | Kiểu SQLite | NULL | Khóa | Mặc định | Giá trị cho phép | Ý nghĩa |
|---|---|---|---|---|---|---|
| `course_id` | integer | NN | PK |  |  | Mã khóa học (khóa chính, tự tăng) |
| `course_name` | varchar(150) | NN |  |  |  | Tên khóa học |
| `category` | varchar(12) | NULL |  |  | ADULT, CHILDREN | Nhóm khóa học |
| `description` | text | NULL |  |  |  | Mô tả |
| `level` | varchar(50) | NULL |  |  |  | Trình độ |
| `duration` | integer | NN |  |  |  | Thời lượng (số buổi) |
| `tuition_fee` | decimal | NN |  |  |  | Học phí niêm yết (VNĐ) |
| `course_status` | varchar(20) | NN |  | ACTIVE | ACTIVE, INACTIVE | Trạng thái khóa học |
| `created_at` | datetime | NN |  | now() |  | Ngày tạo |
| `updated_at` | datetime | NN |  | now() (tự động) |  | Ngày cập nhật |

**Ràng buộc:** `ck_course_course_status_valid`, `ck_course_category_valid_or_legacy_null`, `ck_course_tuition_non_negative`, `ck_course_duration_positive`

## 11. LESSON (D3) – Bài học

_Một nội dung/bài học trong chương trình chuẩn của một khóa học._  ·  Model Django: `apps.training.models.Lesson`

| Cột (DB) | Kiểu SQLite | NULL | Khóa | Mặc định | Giá trị cho phép | Ý nghĩa |
|---|---|---|---|---|---|---|
| `lesson_id` | integer | NN | PK |  |  | Mã bài học (khóa chính, tự tăng) |
| `course_id` | bigint | NN | FK → COURSE.course_id |  |  | Khóa học |
| `lesson_number` | integer | NN |  |  |  | Thứ tự bài học |
| `title` | varchar(200) | NN |  |  |  | Tên bài học |
| `objectives` | text | NULL |  |  |  | Mục tiêu bài học |
| `content` | text | NULL |  |  |  | Nội dung bài học |
| `preparation` | text | NULL |  |  |  | Nội dung cần chuẩn bị |
| `material_url` | varchar(1000) | NULL |  |  |  | Link tài liệu học tập |
| `estimated_minutes` | integer | NULL |  |  |  | Thời lượng dự kiến (phút) |
| `lesson_status` | varchar(12) | NN |  | ACTIVE | ACTIVE, INACTIVE | Trạng thái bài học |
| `created_at` | datetime | NN |  | now() |  | Ngày tạo |
| `updated_at` | datetime | NN |  | now() (tự động) |  | Ngày cập nhật |

**Ràng buộc:** `uq_lesson_course_number`, `ck_lesson_number_positive`, `ck_lesson_estimated_minutes_positive`, `ck_lesson_lesson_status_valid`

## 12. CLASS (D3) – Lớp học

_Bảng 6. CLASS._  ·  Model Django: `apps.training.models.Class`

| Cột (DB) | Kiểu SQLite | NULL | Khóa | Mặc định | Giá trị cho phép | Ý nghĩa |
|---|---|---|---|---|---|---|
| `class_id` | integer | NN | PK |  |  | Mã lớp học (khóa chính, tự tăng) |
| `course_id` | bigint | NN | FK → COURSE.course_id |  |  | Khóa học |
| `class_name` | varchar(150) | NN |  |  |  | Tên lớp |
| `start_date` | date | NULL |  |  |  | Ngày bắt đầu |
| `end_date` | date | NULL |  |  |  | Ngày kết thúc dự kiến |
| `min_capacity` | integer | NN |  | 5 |  | Sĩ số tối thiểu |
| `max_capacity` | integer | NN |  | 10 |  | Sĩ số tối đa |
| `class_status` | varchar(20) | NN |  | PLANNED | PLANNED, WAITING, OPEN, IN_PROGRESS, COMPLETED, CANCELLED | Trạng thái lớp |
| `created_at` | datetime | NN |  | now() |  | Ngày tạo |
| `updated_at` | datetime | NN |  | now() (tự động) |  | Ngày cập nhật |

**Ràng buộc:** `ck_class_class_status_valid`, `ck_class_min_capacity_at_least_5`, `ck_class_max_capacity_at_most_10`, `ck_class_min_le_max`, `ck_class_end_after_start`

## 13. ENROLLMENT (D3) – Đăng ký khóa học

_Bảng 7. ENROLLMENT – một lượt đăng ký khóa học._  ·  Model Django: `apps.training.models.Enrollment`

| Cột (DB) | Kiểu SQLite | NULL | Khóa | Mặc định | Giá trị cho phép | Ý nghĩa |
|---|---|---|---|---|---|---|
| `enrollment_id` | integer | NN | PK |  |  | Mã đăng ký khóa học (khóa chính, tự tăng) |
| `student_id` | bigint | NN | FK → STUDENT.student_id |  |  | Học viên |
| `course_id` | bigint | NN | FK → COURSE.course_id |  |  | Khóa học |
| `class_id` | bigint | NULL | FK → CLASS.class_id |  |  | Lớp được xếp |
| `registration_date` | date | NN |  | now() |  | Ngày đăng ký |
| `tuition_fee` | decimal | NN |  |  |  | Học phí áp dụng (VNĐ) |
| `payment_status` | varchar(20) | NN |  | UNPAID | UNPAID, PAID | Trạng thái thanh toán |
| `enrollment_status` | varchar(20) | NN |  | PENDING | PENDING, WAITLISTED, ACTIVE, COMPLETED, CANCELLED | Trạng thái đăng ký |
| `confirmed_by` | bigint | NULL | FK → STAFF.staff_id |  |  | Nhân viên xác nhận |
| `confirmed_at` | datetime | NULL |  |  |  | Thời điểm xác nhận |
| `created_at` | datetime | NN |  | now() |  | Ngày tạo |
| `updated_at` | datetime | NN |  | now() (tự động) |  | Ngày cập nhật |

**Ràng buộc:** `ck_enrollment_enrollment_status_valid`, `ck_enrollment_payment_status_valid`, `ck_enrollment_tuition_non_negative`, `uq_enrollment_one_active_per_student`, `ck_enrollment_active_requires_class`, `ck_enrollment_confirmed_has_confirmer`, `uq_enrollment_student_class_not_cancelled`

## 14. CLASS_STAFF (D3) – Phân công nhân sự lớp

_Bảng 8. CLASS_STAFF._  ·  Model Django: `apps.training.models.ClassStaff`

| Cột (DB) | Kiểu SQLite | NULL | Khóa | Mặc định | Giá trị cho phép | Ý nghĩa |
|---|---|---|---|---|---|---|
| `class_staff_id` | integer | NN | PK |  |  | Mã phân công nhân sự lớp (khóa chính, tự tăng) |
| `class_id` | bigint | NN | FK → CLASS.class_id |  |  | Lớp |
| `staff_id` | bigint | NN | FK → STAFF.staff_id |  |  | Nhân sự |
| `assignment_role` | varchar(30) | NN |  |  | TEACHER, TEACHING_ASSISTANT | Vai trò trong lớp |
| `assigned_at` | datetime | NN |  | now() |  | Thời điểm phân công |
| `assigned_by` | bigint | NULL | FK → STAFF.staff_id |  |  | Người phân công |
| `assignment_status` | varchar(20) | NN |  | ACTIVE | ACTIVE, INACTIVE | Trạng thái phân công |

**Ràng buộc:** `ck_class_staff_assignment_role_valid`, `ck_class_staff_assignment_status_valid`, `uq_class_staff_active_assignment`

## 15. SESSION (D3) – Buổi học

_Bảng 9. SESSION._  ·  Model Django: `apps.training.models.Session`

| Cột (DB) | Kiểu SQLite | NULL | Khóa | Mặc định | Giá trị cho phép | Ý nghĩa |
|---|---|---|---|---|---|---|
| `session_id` | integer | NN | PK |  |  | Mã buổi học (khóa chính, tự tăng) |
| `class_id` | bigint | NN | FK → CLASS.class_id |  |  | Lớp |
| `session_number` | integer | NN |  |  |  | Buổi số |
| `session_date` | date | NN |  |  |  | Ngày học |
| `start_time` | time | NN |  |  |  | Giờ bắt đầu |
| `end_time` | time | NN |  |  |  | Giờ kết thúc |
| `meeting_link` | varchar(500) | NULL |  |  |  | Link phòng học trực tuyến |
| `session_status` | varchar(20) | NN |  | SCHEDULED | SCHEDULED, COMPLETED, CANCELLED | Trạng thái buổi học |
| `notes` | text | NULL |  |  |  | Ghi chú |
| `lesson_id` | bigint | NULL | FK → LESSON.lesson_id |  |  | Bài học |
| `lesson_content` | text | NULL |  |  |  | Ghi chú nội dung riêng của buổi học |
| `created_at` | datetime | NN |  | now() |  | Ngày tạo |

**Ràng buộc:** `ck_session_session_status_valid`, `uq_session_class_number`, `ck_session_number_positive`, `ck_session_end_after_start`

## 16. ATTENDANCE (D3) – Điểm danh

_Bảng 10. ATTENDANCE – điểm danh theo Enrollment._  ·  Model Django: `apps.training.models.Attendance`

| Cột (DB) | Kiểu SQLite | NULL | Khóa | Mặc định | Giá trị cho phép | Ý nghĩa |
|---|---|---|---|---|---|---|
| `attendance_id` | integer | NN | PK |  |  | Mã điểm danh (khóa chính, tự tăng) |
| `session_id` | bigint | NN | FK → SESSION.session_id |  |  | Buổi học |
| `enrollment_id` | bigint | NN | FK → ENROLLMENT.enrollment_id |  |  | Lượt đăng ký |
| `attendance_status` | varchar(20) | NN |  |  | PRESENT, ABSENT, LATE, EXCUSED | Trạng thái điểm danh |
| `recorded_by` | bigint | NN | FK → STAFF.staff_id |  |  | Người ghi nhận |
| `recorded_at` | datetime | NN |  | now() |  | Thời điểm ghi nhận |
| `notes` | text | NULL |  |  |  | Ghi chú |

**Ràng buộc:** `ck_attendance_attendance_status_valid`, `uq_attendance_session_enrollment`

## 17. ASSIGNMENT (D4) – Bài tập

_Bảng 11. ASSIGNMENT._  ·  Model Django: `apps.learning.models.Assignment`

| Cột (DB) | Kiểu SQLite | NULL | Khóa | Mặc định | Giá trị cho phép | Ý nghĩa |
|---|---|---|---|---|---|---|
| `assignment_id` | integer | NN | PK |  |  | Mã bài tập (khóa chính, tự tăng) |
| `class_id` | bigint | NN | FK → CLASS.class_id |  |  | Lớp |
| `lesson_id` | bigint | NULL | FK → LESSON.lesson_id |  |  | Bài học liên quan |
| `session_id` | bigint | NULL | FK → SESSION.session_id |  |  | Buổi học |
| `created_by` | bigint | NN | FK → STAFF.staff_id |  |  | Giáo viên giao bài |
| `title` | varchar(200) | NN |  |  |  | Tên bài tập |
| `description` | text | NULL |  |  |  | Yêu cầu ngắn gọn |
| `instructions` | text | NULL |  |  |  | Hướng dẫn chi tiết |
| `expected_output` | text | NULL |  |  |  | Sản phẩm cần nộp |
| `grading_criteria` | text | NULL |  |  |  | Tiêu chí đánh giá |
| `attachment_url` | varchar(1000) | NULL |  |  |  | Tài liệu hướng dẫn / tài liệu mẫu |
| `assigned_at` | datetime | NN |  | now() |  | Thời điểm giao |
| `due_at` | datetime | NULL |  |  |  | Hạn nộp |
| `assignment_status` | varchar(20) | NN |  | DRAFT | DRAFT, PUBLISHED, CLOSED, CANCELLED | Trạng thái bài tập |
| `allow_resubmission` | bool | NN |  | False |  | Cho phép nộp lại |
| `max_attempts` | integer | NULL |  |  |  | Số lần nộp tối đa |
| `created_at` | datetime | NN |  | now() |  | Ngày tạo |
| `updated_at` | datetime | NN |  | now() (tự động) |  | Ngày cập nhật |

**Ràng buộc:** `ck_assignment_assignment_status_valid`, `ck_assignment_max_attempts_positive`, `ck_assignment_due_after_assigned`

## 18. ASSIGNMENT_RECIPIENT (D4) – Lượt nhận bài

_Bảng 12. ASSIGNMENT_RECIPIENT._  ·  Model Django: `apps.learning.models.AssignmentRecipient`

| Cột (DB) | Kiểu SQLite | NULL | Khóa | Mặc định | Giá trị cho phép | Ý nghĩa |
|---|---|---|---|---|---|---|
| `recipient_id` | integer | NN | PK |  |  | Mã lượt nhận bài (khóa chính, tự tăng) |
| `assignment_id` | bigint | NN | FK → ASSIGNMENT.assignment_id |  |  | Bài tập |
| `enrollment_id` | bigint | NN | FK → ENROLLMENT.enrollment_id |  |  | Lượt đăng ký |
| `assigned_at` | datetime | NN |  | now() |  | Thời điểm giao |
| `recipient_status` | varchar(20) | NN |  | ASSIGNED | ASSIGNED, CANCELLED | Trạng thái nhận bài |

**Ràng buộc:** `ck_assignment_recipient_recipient_status_valid`, `uq_recipient_assignment_enrollment`

## 19. SUBMISSION (D4) – Bài nộp

_Bảng 13. SUBMISSION – mỗi lần nộp là một bản ghi; chỉ một bản is_final._  ·  Model Django: `apps.learning.models.Submission`

| Cột (DB) | Kiểu SQLite | NULL | Khóa | Mặc định | Giá trị cho phép | Ý nghĩa |
|---|---|---|---|---|---|---|
| `submission_id` | integer | NN | PK |  |  | Mã bài nộp (khóa chính, tự tăng) |
| `recipient_id` | bigint | NN | FK → ASSIGNMENT_RECIPIENT.recipient_id |  |  | Lượt nhận bài |
| `file_url` | varchar(1000) | NULL |  |  |  | Link tệp bài nộp |
| `submission_content` | text | NULL |  |  |  | Nội dung bổ sung |
| `submitted_at` | datetime | NN |  | now() |  | Thời điểm nộp |
| `submission_status` | varchar(20) | NN |  | SUBMITTED | SUBMITTED, LATE, UNDER_REVIEW, REVIEWED, CANCELLED | Trạng thái bài nộp |
| `is_final` | bool | NN |  | True |  | Là lần nộp cuối |
| `feedback_note` | text | NULL |  |  |  | Ghi chú nội bộ |
| `created_at` | datetime | NN |  | now() |  | Ngày tạo |

**Ràng buộc:** `ck_submission_submission_status_valid`, `ck_submission_has_content`, `uq_submission_one_final_per_recipient`

## 20. FEEDBACK (D5) – Phản hồi / đánh giá

_Bảng 14. FEEDBACK – gắn với một Enrollment; submission_id NULL = nhận xét tổng quan._  ·  Model Django: `apps.feedback.models.Feedback`

| Cột (DB) | Kiểu SQLite | NULL | Khóa | Mặc định | Giá trị cho phép | Ý nghĩa |
|---|---|---|---|---|---|---|
| `feedback_id` | integer | NN | PK |  |  | Mã phản hồi / đánh giá (khóa chính, tự tăng) |
| `enrollment_id` | bigint | NN | FK → ENROLLMENT.enrollment_id |  |  | Lượt đăng ký được đánh giá |
| `created_by` | bigint | NN | FK → STAFF.staff_id |  |  | Người soạn |
| `reviewed_by` | bigint | NULL | FK → STAFF.staff_id |  |  | Giáo viên duyệt |
| `feedback_type` | varchar(30) | NN |  |  | SUBMISSION, PROGRESS | Loại phản hồi |
| `content` | text | NN |  |  |  | Nội dung đánh giá |
| `learning_progress` | text | NULL |  |  |  | Nhận xét tiến độ học tập |
| `score` | decimal | NULL |  |  |  | Điểm (thang 10) |
| `feedback_status` | varchar(20) | NN |  | DRAFT | DRAFT, PENDING_REVIEW, APPROVED, REJECTED | Trạng thái phản hồi |
| `reviewed_at` | datetime | NULL |  |  |  | Thời điểm duyệt |
| `student_read_at` | datetime | NULL |  |  |  | Thời điểm học viên xem feedback |
| `created_at` | datetime | NN |  | now() |  | Thời điểm tạo |
| `updated_at` | datetime | NN |  | now() (tự động) |  | Thời điểm cập nhật |
| `submission_id` | bigint | NULL | FK → SUBMISSION.submission_id |  |  | Bài nộp được đánh giá |

**Ràng buộc:** `ck_feedback_feedback_type_valid`, `ck_feedback_feedback_status_valid`, `ck_feedback_score_range`, `ck_feedback_reviewed_has_reviewer`, `ck_feedback_type_matches_submission`

## 21. PRONUNCIATION_ERROR (D6) – Danh mục lỗi phát âm

_Bảng 15. PRONUNCIATION_ERROR – danh mục lỗi chuẩn hóa._  ·  Model Django: `apps.pronunciation.models.PronunciationError`

| Cột (DB) | Kiểu SQLite | NULL | Khóa | Mặc định | Giá trị cho phép | Ý nghĩa |
|---|---|---|---|---|---|---|
| `pronunciation_error_id` | integer | NN | PK |  |  | Mã danh mục lỗi phát âm (khóa chính, tự tăng) |
| `error_code` | varchar(30) | NN | UQ |  |  | Mã lỗi |
| `error_category` | varchar(50) | NULL |  |  | VOWEL, CONSONANT, FINAL_SOUND, STRESS, INTONATION, CONNECTED_SPEECH, OTHER | Nhóm lỗi |
| `error_name` | varchar(200) | NN |  |  |  | Tên lỗi |
| `description` | text | NULL |  |  |  | Mô tả |
| `example` | text | NULL |  |  |  | Ví dụ minh họa |
| `suggested_correction` | text | NULL |  |  |  | Hướng dẫn sửa lỗi |
| `error_status` | varchar(20) | NN |  | ACTIVE | ACTIVE, INACTIVE | Trạng thái sử dụng |
| `created_by` | bigint | NN | FK → STAFF.staff_id |  |  | Người tạo |
| `created_at` | datetime | NN |  | now() |  | Ngày tạo |
| `updated_at` | datetime | NN |  | now() (tự động) |  | Ngày cập nhật |

**Ràng buộc:** `ck_pronunciation_error_error_status_valid`, `ck_pronunciation_error_category_valid`

## 22. STUDENT_PRONUNCIATION_PROFILE (D6) – Hồ sơ phát âm học viên

_Bảng 16. STUDENT_PRONUNCIATION_PROFILE – một hồ sơ / học viên._  ·  Model Django: `apps.pronunciation.models.StudentPronunciationProfile`

| Cột (DB) | Kiểu SQLite | NULL | Khóa | Mặc định | Giá trị cho phép | Ý nghĩa |
|---|---|---|---|---|---|---|
| `pronunciation_profile_id` | integer | NN | PK |  |  | Mã hồ sơ phát âm học viên (khóa chính, tự tăng) |
| `student_id` | bigint | NN | FK → STUDENT.student_id, UQ |  |  | Học viên |
| `summary` | text | NULL |  |  |  | Nhận xét tổng quan |
| `confirmed_by` | bigint | NULL | FK → STAFF.staff_id |  |  | Giáo viên xác nhận |
| `confirmed_at` | datetime | NULL |  |  |  | Thời điểm xác nhận |
| `last_reviewed_at` | datetime | NULL |  |  |  | Đánh giá gần nhất |
| `created_at` | datetime | NN |  | now() |  | Ngày tạo |
| `updated_at` | datetime | NN |  | now() (tự động) |  | Ngày cập nhật |

**Ràng buộc:** `ck_pron_profile_confirmation_consistent`

## 23. STUDENT_PRONUNCIATION_ERROR (D6) – Lỗi phát âm của học viên

_Bảng 17. STUDENT_PRONUNCIATION_ERROR – một lỗi cụ thể của một học viên._  ·  Model Django: `apps.pronunciation.models.StudentPronunciationError`

| Cột (DB) | Kiểu SQLite | NULL | Khóa | Mặc định | Giá trị cho phép | Ý nghĩa |
|---|---|---|---|---|---|---|
| `student_pronunciation_error_id` | integer | NN | PK |  |  | Mã lỗi phát âm của học viên (khóa chính, tự tăng) |
| `pronunciation_profile_id` | bigint | NN | FK → STUDENT_PRONUNCIATION_PROFILE.pronunciation_profile_id |  |  | Hồ sơ phát âm |
| `pronunciation_error_id` | bigint | NN | FK → PRONUNCIATION_ERROR.pronunciation_error_id |  |  | Lỗi trong danh mục |
| `current_status` | varchar(20) | NN |  | NEW | NEW, IMPROVING, IMPROVED | Trạng thái cải thiện |
| `note` | text | NULL |  |  |  | Ghi chú |
| `source_submission_id` | bigint | NULL | FK → SUBMISSION.submission_id |  |  | Bài nộp làm căn cứ |
| `identified_by` | bigint | NN | FK → STAFF.staff_id |  |  | Giáo viên ghi nhận |
| `identified_at` | datetime | NN |  | now() |  | Thời điểm ghi nhận |
| `last_reviewed_at` | datetime | NULL |  |  |  | Đánh giá gần nhất |
| `created_at` | datetime | NN |  | now() |  | Ngày tạo |
| `updated_at` | datetime | NN |  | now() (tự động) |  | Ngày cập nhật |

**Ràng buộc:** `ck_student_pronunciation_error_current_status_valid`, `uq_student_pron_error_one_open`

## 24. PRONUNCIATION_HISTORY (D6) – Lịch sử lỗi phát âm

_Bảng 18. PRONUNCIATION_HISTORY – chỉ thêm, không sửa/xóa._  ·  Model Django: `apps.pronunciation.models.PronunciationHistory`

| Cột (DB) | Kiểu SQLite | NULL | Khóa | Mặc định | Giá trị cho phép | Ý nghĩa |
|---|---|---|---|---|---|---|
| `pronunciation_history_id` | integer | NN | PK |  |  | Mã lịch sử lỗi phát âm (khóa chính, tự tăng) |
| `student_pronunciation_error_id` | bigint | NN | FK → STUDENT_PRONUNCIATION_ERROR.student_pronunciation_error_id |  |  | Lỗi của học viên |
| `old_status` | varchar(20) | NULL |  |  | NEW, IMPROVING, IMPROVED | Trạng thái trước |
| `new_status` | varchar(20) | NN |  |  | NEW, IMPROVING, IMPROVED | Trạng thái sau |
| `note` | text | NULL |  |  |  | Ghi chú |
| `updated_by` | bigint | NN | FK → STAFF.staff_id |  |  | Người cập nhật |
| `updated_at` | datetime | NN |  | now() |  | Thời điểm cập nhật |

**Ràng buộc:** `ck_pronunciation_history_new_status_valid`, `ck_pron_history_valid_transition`

## 25. CONVERSATION (D7) – Hội thoại

_Bảng 19. CONVERSATION._  ·  Model Django: `apps.care.models.Conversation`

| Cột (DB) | Kiểu SQLite | NULL | Khóa | Mặc định | Giá trị cho phép | Ý nghĩa |
|---|---|---|---|---|---|---|
| `conversation_id` | integer | NN | PK |  |  | Mã hội thoại (khóa chính, tự tăng) |
| `student_id` | bigint | NN | FK → STUDENT.student_id |  |  | Học viên |
| `conversation_type` | varchar(30) | NN |  |  | SERVICE_SUPPORT, LEARNING_SUPPORT | Loại hội thoại |
| `subject` | varchar(200) | NULL |  |  |  | Chủ đề |
| `channel` | varchar(30) | NN |  | CRM_CHAT | CRM_CHAT, FACEBOOK, ZALO, PHONE | Kênh trao đổi |
| `created_by` | bigint | NULL | FK → STAFF.staff_id |  |  | Nhân viên tạo (nếu có) |
| `assigned_to` | bigint | NULL | FK → STAFF.staff_id |  |  | Nhân viên phụ trách |
| `read_cursors` | text | NN |  | now() |  | Mốc đã đọc theo người dùng |
| `conversation_status` | varchar(20) | NN |  | PENDING | PENDING, IN_PROGRESS, CLOSED | Trạng thái |
| `started_at` | datetime | NN |  | now() |  | Bắt đầu |
| `closed_at` | datetime | NULL |  |  |  | Kết thúc |

**Ràng buộc:** `ck_conversation_conversation_type_valid`, `ck_conversation_channel_valid`, `ck_conversation_conversation_status_valid`, `ck_conversation_closed_at_consistent`

## 26. MESSAGE (D7) – Tin nhắn nội bộ

_Bảng 20. MESSAGE – sender là tài khoản Django (nhân viên hoặc học viên)._  ·  Model Django: `apps.care.models.Message`

| Cột (DB) | Kiểu SQLite | NULL | Khóa | Mặc định | Giá trị cho phép | Ý nghĩa |
|---|---|---|---|---|---|---|
| `message_id` | integer | NN | PK |  |  | Mã tin nhắn nội bộ (khóa chính, tự tăng) |
| `conversation_id` | bigint | NN | FK → CONVERSATION.conversation_id |  |  | Hội thoại |
| `sender_id` | bigint | NN | FK → AUTH_USER.id |  |  | Người gửi |
| `message_type` | varchar(30) | NN |  | TEXT | TEXT, ATTACHMENT | Loại tin nhắn |
| `content` | text | NULL |  |  |  | Nội dung |
| `attachment_url` | varchar(1000) | NULL |  |  |  | Tệp đính kèm (link) |
| `sent_at` | datetime | NN |  | now() |  | Thời điểm gửi |
| `message_status` | varchar(20) | NN |  | SENT | SENT, READ | Trạng thái |

**Ràng buộc:** `ck_message_message_type_valid`, `ck_message_message_status_valid`, `ck_message_has_content_or_attachment`

## 27. CARE_TICKET (D7) – Yêu cầu hỗ trợ (Care Ticket)

_Bảng 21. CARE_TICKET._  ·  Model Django: `apps.care.models.CareTicket`

| Cột (DB) | Kiểu SQLite | NULL | Khóa | Mặc định | Giá trị cho phép | Ý nghĩa |
|---|---|---|---|---|---|---|
| `care_ticket_id` | integer | NN | PK |  |  | Mã yêu cầu hỗ trợ (care ticket) (khóa chính, tự tăng) |
| `student_id` | bigint | NN | FK → STUDENT.student_id |  |  | Học viên |
| `conversation_id` | bigint | NULL | FK → CONVERSATION.conversation_id |  |  | Hội thoại liên quan |
| `ticket_category` | varchar(50) | NN |  |  | REGISTRATION, TUITION, SCHEDULE, CLASS_TRANSFER, MAKEUP_CLASS, SERVICE_FEEDBACK, LESSON_QUESTION, ASSIGNMENT_HELP, PRONUNCIATION_PRACTICE, TECHNICAL | Nhóm yêu cầu |
| `title` | varchar(200) | NN |  |  |  | Tiêu đề |
| `description` | text | NN |  |  |  | Nội dung yêu cầu |
| `priority` | varchar(20) | NN |  | MEDIUM | LOW, MEDIUM, HIGH | Mức ưu tiên |
| `assigned_to` | bigint | NULL | FK → STAFF.staff_id |  |  | Nhân viên phụ trách |
| `ticket_status` | varchar(30) | NN |  | NEW | NEW, IN_PROGRESS, WAITING_RESPONSE, RESOLVED, CLOSED | Trạng thái xử lý |
| `created_at` | datetime | NN |  | now() |  | Thời điểm tạo |
| `updated_at` | datetime | NN |  | now() (tự động) |  | Thời điểm cập nhật |
| `resolved_at` | datetime | NULL |  |  |  | Thời điểm hoàn tất |
| `due_at` | datetime | NULL |  |  |  | Hạn xử lý |

**Ràng buộc:** `ck_care_ticket_ticket_category_valid`, `ck_care_ticket_priority_valid`, `ck_care_ticket_ticket_status_valid`, `ck_care_ticket_resolved_at_consistent`

## 28. TICKET_HISTORY (D7) – Lịch sử xử lý ticket

_Bảng 22. TICKET_HISTORY – chỉ thêm, ghi cùng transaction với CARE_TICKET._  ·  Model Django: `apps.care.models.TicketHistory`

| Cột (DB) | Kiểu SQLite | NULL | Khóa | Mặc định | Giá trị cho phép | Ý nghĩa |
|---|---|---|---|---|---|---|
| `ticket_history_id` | integer | NN | PK |  |  | Mã lịch sử xử lý ticket (khóa chính, tự tăng) |
| `care_ticket_id` | bigint | NN | FK → CARE_TICKET.care_ticket_id |  |  | Ticket |
| `old_status` | varchar(30) | NULL |  |  | NEW, IN_PROGRESS, WAITING_RESPONSE, RESOLVED, CLOSED | Trạng thái trước |
| `new_status` | varchar(30) | NN |  |  | NEW, IN_PROGRESS, WAITING_RESPONSE, RESOLVED, CLOSED | Trạng thái sau |
| `changed_by` | bigint | NN | FK → STAFF.staff_id |  |  | Người thực hiện |
| `change_note` | text | NULL |  |  |  | Ghi chú |
| `changed_at` | datetime | NN |  | now() |  | Thời điểm |
| `old_assigned_to` | bigint | NULL | FK → STAFF.staff_id |  |  | Phụ trách cũ |
| `new_assigned_to` | bigint | NULL | FK → STAFF.staff_id |  |  | Phụ trách mới |

**Ràng buộc:** `ck_ticket_history_new_status_valid`

## 29. CARE_ACTIVITY (D7) – Hoạt động chăm sóc

_Bảng 23. CARE_ACTIVITY – BẢNG LEGACY (chỉ lưu trữ)._  ·  Model Django: `apps.care.models.CareActivity`

| Cột (DB) | Kiểu SQLite | NULL | Khóa | Mặc định | Giá trị cho phép | Ý nghĩa |
|---|---|---|---|---|---|---|
| `care_activity_id` | integer | NN | PK |  |  | Mã hoạt động chăm sóc (khóa chính, tự tăng) |
| `student_id` | bigint | NN | FK → STUDENT.student_id |  |  | Học viên |
| `care_ticket_id` | bigint | NULL | FK → CARE_TICKET.care_ticket_id |  |  | Ticket liên quan |
| `conversation_id` | bigint | NULL | FK → CONVERSATION.conversation_id |  |  | Hội thoại liên quan |
| `performed_by` | bigint | NN | FK → STAFF.staff_id |  |  | Người thực hiện |
| `activity_type` | varchar(50) | NN |  |  | PERIODIC_CARE, SERVICE_SUPPORT, SCHEDULE_REMINDER, RE_ENROLLMENT_CARE, LEARNING_SUPPORT, PRONUNCIATION_SUPPORT, TECHNICAL_SUPPORT | Loại hoạt động |
| `content` | text | NN |  |  |  | Nội dung chăm sóc |
| `result` | text | NULL |  |  |  | Kết quả |
| `next_action_at` | datetime | NULL |  |  |  | Dự kiến thực hiện tiếp |
| `activity_at` | datetime | NN |  | now() |  | Thời điểm thực hiện |

**Ràng buộc:** `ck_care_activity_activity_type_valid`

## 30. STAFF (Dữ liệu nền) – Nhân sự

_Staff(staff_id, user, staff_code, staff_name, staff_type, department, hire_date, staff_status, created_at, updated_at)_  ·  Model Django: `apps.accounts.models.Staff`

| Cột (DB) | Kiểu SQLite | NULL | Khóa | Mặc định | Giá trị cho phép | Ý nghĩa |
|---|---|---|---|---|---|---|
| `staff_id` | integer | NN | PK |  |  | Mã nhân sự (khóa chính, tự tăng) |
| `user_id` | bigint | NN | FK → AUTH_USER.id, UQ |  |  | Tài khoản đăng nhập |
| `staff_code` | varchar(30) | NN | UQ |  |  | Mã nhân viên |
| `staff_name` | varchar(150) | NN |  |  |  | Họ và tên nhân sự |
| `staff_type` | varchar(30) | NN |  |  | MANAGER, CSKH, TEACHER, TEACHING_ASSISTANT | Loại nhân sự |
| `department` | varchar(100) | NULL |  |  |  | Bộ phận |
| `hire_date` | date | NULL |  |  |  | Ngày bắt đầu làm việc |
| `staff_status` | varchar(20) | NN |  | ACTIVE | ACTIVE, INACTIVE | Trạng thái nhân sự |
| `created_at` | datetime | NN |  | now() |  | Ngày tạo hồ sơ |
| `updated_at` | datetime | NN |  | now() (tự động) |  | Ngày cập nhật |

**Ràng buộc:** `ck_staff_staff_type_valid`, `ck_staff_staff_status_valid`
