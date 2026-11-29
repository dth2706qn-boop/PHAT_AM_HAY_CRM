# Ma trận truy xuất yêu cầu (RTM) – bản đồng bộ 11/2026

Chuỗi truy xuất: **Yêu cầu → Tiến trình DFD → Kho/Bảng ERD → Service (backend) → Màn hình → Kiểm thử**.
Tên test: `<app>.tests.<Class>.<test>`; E2E: `tools/e2e/*.py`.

## 1. Chức năng

| Yêu cầu | DFD | Bảng | Service | Màn hình | Kiểm thử |
|---|---|---|---|---|---|
| Đăng nhập & phân quyền 5 vai trò | toàn hệ thống | auth_user, auth_group, STAFF, STUDENT.user | `core.rbac`, `require_staff` | Đăng nhập, menu theo vai trò, 403 | accounts `test_roles_from_groups`, `test_locked_account_vs_staff_status_independent`; portal `AccessTests.*`; E2E `check_pages.py` |
| Quản lý Lead, chống trùng | 1.1 | LEAD | `save_lead`, `find_duplicates` | Lead list/form/detail | crm `test_phone_normalized_duplicate_warning`; E2E `business_flow.py` (CSKH tạo Lead, trùng SĐT khác định dạng) |
| Nhật ký tư vấn | 1.2 | CONSULTATION_LOG | `log_consultation` | Lead detail | crm `test_log_moves_new_to_consulting` |
| Đánh giá đầu vào | 1.3 | LEAD, CONSULTATION_LOG | `record_initial_assessment` | Lead detail (Giáo viên) | crm `test_teacher_records_assessment_but_cannot_convert` |
| Xác nhận ĐK + thanh toán → chuyển đổi | 1.4 → 2.2 | LEAD, CONSULTATION_LOG, STUDENT, ENROLLMENT | `confirm_registration`, `convert_lead`, `admit_converted_lead` | Lead detail | crm `test_registered_requires_payment_confirmation`, `test_full_conversion_…`, `test_conversion_rolls_back_on_error`, `test_link_existing_student_…`, `test_one_lead_max_one_student` |
| Hồ sơ học viên, Student 360° | 4.1 | STUDENT + D1–D7 | `save_student`, `student_360` | Học viên list/form/360 | students `Student360Tests.*` |
| Khóa học, lớp học, buổi học | 2.1 | COURSE, CLASS, SESSION | form + `save_session` | Khóa học, Lớp, Chi tiết lớp | training `test_session_time_and_number` |
| Đăng ký, thanh toán, danh sách chờ, xếp lớp, mở lớp | 2.2 | ENROLLMENT, CLASS | `create_enrollment`, `confirm_payment`, `confirm_enrollment`, `place_in_class`, `open_class`, `change_class_status` | Đăng ký & danh sách chờ, Chi tiết đăng ký, Chi tiết lớp | training `EnrollmentTests.*` (8 test) |
| Phân công nhân sự | 2.3 | CLASS_STAFF | `assign_staff`, `end_staff_assignment` | Chi tiết lớp | training `test_assign_role_must_match_staff_type`, `test_duplicate_active_assignment_rejected` |
| Điểm danh | 2.4 | ATTENDANCE | `record_attendance` | Điểm danh | training `test_ta_records_attendance_once_per_session`, `test_attendance_enrollment_must_belong_to_class`, `test_unassigned_staff_cannot_record` |
| Giao bài | 3.1 | ASSIGNMENT, ASSIGNMENT_RECIPIENT | `save_assignment`, `publish_assignment` | Bài tập | learning `test_only_assigned_teacher_creates`, `test_publish_creates_recipient_per_active_enrollment` |
| Nộp bài (link Drive/Cloud) | 3.2 | SUBMISSION | `submit` | Cổng HV – Bài tập | learning `test_submit_own_only_and_file_host_check`, `test_resubmission_limits_and_single_final`, `test_no_resubmission_when_not_allowed`, `test_late_submission_marked_late`; E2E (HV nộp bài, link sai tên miền bị từ chối) |
| Feedback (TA soạn, GV duyệt, HV xem bản đã duyệt) | 3.3–3.4 | FEEDBACK | `create_feedback`, `submit_for_review`, `approve_feedback`, `reject_feedback`, `update_feedback` | Hàng chờ chấm, Chấm bài, Chi tiết feedback, Cổng HV – Feedback | feedback `FeedbackTests.*`; E2E (TA gửi duyệt → GV duyệt → HV thấy) |
| Danh mục & hồ sơ lỗi phát âm | 3.3 | PRONUNCIATION_ERROR, STUDENT_PRONUNCIATION_PROFILE/ERROR, PRONUNCIATION_HISTORY | `save_catalog_error`, `record_student_error`, `change_error_status`, `confirm_profile` | Danh mục lỗi, Chấm bài, Hồ sơ phát âm, Cổng HV – Tiến độ phát âm | pronunciation `PronunciationTests.*` |
| Yêu cầu hỗ trợ (phân phạm vi CSKH/TA) | 4.2–4.3 | CARE_TICKET, TICKET_HISTORY | `create_ticket`, `assign_ticket`, `change_ticket_status` | Ticket list/detail, Cổng HV – Hỗ trợ | care `TicketTests.*`, `CrossStudentTests.*`; E2E (HV gửi yêu cầu) |
| Hội thoại nội bộ | 4.2 | CONVERSATION, MESSAGE | `open_conversation`, `send_message`, `close_conversation` | Hội thoại, Cổng HV – Tin nhắn | care `ConversationTests.*` |
| Nhật ký chăm sóc | 4.3 | CARE_ACTIVITY | `log_activity` | Nhật ký chăm sóc | care `test_activity_type_by_role`, `test_activity_ticket_same_student` |
| Facebook Messenger (chỉ nhận) | 1.1, EE-06 | FACEBOOK_INBOUND_MESSAGE | webhook, `link_message_to_lead/student`, `ignore_message` | Tin nhắn Facebook | crm `FacebookTests.*` |
| Báo cáo tổng hợp | EE-05 | đọc D1–D7 | `dashboard.reports` | Báo cáo | students `ReportTests.test_reports_admin_with_real_counts`; portal `test_role_based_staff_pages` |
| Nhân sự & tài khoản | — | STAFF, auth_user | `create_staff_account`, `set_staff_status`, `provision_student_account` | Nhân sự, Học viên 360° (cấp tài khoản) | accounts `StaffAccountTests.*` |
| Giao diện học viên riêng theo mẫu | EE-01 | — | `apps.portal` | 10 màn hình `/hoc-vien/` | portal `test_student_portal_pages_render`; E2E responsive |

## 2. Nguyên tắc nghiệp vụ

| Nguyên tắc | Hiện thực | Kiểm thử |
|---|---|---|
| CRM, không phải LMS | Không có bảng bài giảng/tài liệu; bài nộp chỉ lưu link | learning `test_submit_own_only_and_file_host_check` |
| Chuyển đổi Lead cần xác nhận ĐK + thanh toán | `confirm_registration` + `convert_lead` | crm `LeadFlowTests.*` |
| TA: học tập/phát âm/bài tập/kỹ thuật; CSKH: dịch vụ/đăng ký/lịch/học phí | Phạm vi ticket + loại CARE_ACTIVITY + loại hội thoại | care `test_scope_routing_…`, `test_activity_type_by_role`, `test_ta_cannot_open_service_conversation` |
| Không AI | Không có mã/tác vụ AI | — |
| Facebook chỉ nhận vào, CSKH trả lời trên Facebook | Không có API gửi; hội thoại kênh FACEBOOK không cho gửi tin trong CRM | crm `FacebookTests.*`; care `test_closed_conversation_and_facebook_channel_read_only` |
| Không thanh toán trực tuyến, không chấm điểm tự động | Thanh toán = CSKH xác nhận; Feedback do người viết và duyệt | training `test_payment_and_enrollment_status_are_separate` |
| Trạng thái tách biệt | Lead/Enrollment; enrollment/payment; class/enrollment; feedback/lỗi phát âm; staff_status/is_active | training, accounts tests |


## 3. Bổ sung 22/11/2026

| Yêu cầu | Hiện thực | Kiểm thử |
|---|---|---|
| Đánh giá đầu vào CSKH ↔ GV | `apps/crm/services.py` (create/accept/start/save_result/reopen/cancel/reassign), `/crm/assessments/` | `apps/crm/tests_features.py::PlacementAssessmentTests` |
| File ghi âm/tài liệu được bảo vệ | `assessment_file` view (kiểm tra quyền, `nosniff`, không public `/media/`) | `test_upload_validation_and_protected_download` |
| Facebook nhận tin, chống trùng | `ingest_webhook_payload` + `FACEBOOK_WEBHOOK_EVENT` | `FacebookIntegrationTests` (resent, image, receipts) |
| Facebook gửi tin thật qua Graph API | `facebook_api.send_text`, `send_facebook_reply` | `test_send_reply_success…`, `test_failed_api…`, `test_outside_24h…`, `test_missing_token…` |
| Sửa nhật ký tư vấn có lịch sử | `edit_consultation_log`, `CONSULTATION_LOG_REVISION`, `/crm/consultations/<id>/edit/` | `ConsultationEditTests` |
| Buổi học do GV phụ trách quản lý; bài tập gắn buổi | `save_session`, `Assignment.session` | `apps/training/tests_features.py` |
| Bảng 10 dòng/trang, sắp xếp tăng/giảm ở QuerySet | `apps/core/views.py::SkeletonListView` | `ListSortingPaginationTests` |
| Trạng thái nộp bài (đúng hạn/trễ/chờ chấm/đã chấm/điểm) | `learning.services.submission_state` | `test_submission_state_on_time_late_and_overdue` |
| Ảnh khóa học theo tên | `training.models.course_image_url` | `test_course_image_matches_by_name_not_id` |
