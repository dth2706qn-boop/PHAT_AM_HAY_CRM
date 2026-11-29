# Cấu trúc module & ánh xạ DFD → Django apps

```
PHAT_AM_HAY_CRM/
├── config/            settings, urls (webhook Facebook, cổng học viên, admin)
├── apps/
│   ├── core/          RBAC, services dùng chung, crud helpers, template tags, seed_demo, export_schema
│   ├── accounts/      STAFF + tạo tài khoản nhân sự/học viên, seed Group
│   ├── crm/           D1 – LEAD, CONSULTATION_LOG, FACEBOOK_INBOUND_MESSAGE (tiến trình 1.1–1.4, EE-06)
│   ├── students/      D2 – STUDENT, Student 360° (selectors)
│   ├── training/      D3 – COURSE, CLASS, ENROLLMENT, CLASS_STAFF, SESSION, ATTENDANCE (2.1–2.4)
│   ├── learning/      D4 – ASSIGNMENT, ASSIGNMENT_RECIPIENT, SUBMISSION (3.1–3.2)
│   ├── feedback/      D5 – FEEDBACK (3.3–3.4)
│   ├── pronunciation/ D6 – PRONUNCIATION_ERROR, STUDENT_PRONUNCIATION_PROFILE/ERROR, PRONUNCIATION_HISTORY (3.3–3.4)
│   ├── care/          D7 – CONVERSATION, MESSAGE, CARE_TICKET, TICKET_HISTORY, CARE_ACTIVITY (4.1–4.3)
│   ├── portal/        Cổng học viên (không có model)
│   └── dashboard/     Tổng quan theo vai trò + báo cáo EE-05 (không có model)
├── templates/  (base.html, portal/, <app>/, core/)   static/ (css/app.css, css/portal.css, vendor/bootstrap)
├── database/   schema.sql, constraints.md (tự sinh)   docs/   tools/e2e/
```

| Tiến trình DFD | Service chính | Màn hình |
|---|---|---|
| 1.1 Tiếp nhận & tạo Lead | `crm.services.save_lead`, `find_duplicates`, `ingest_webhook_payload`, `link_message_to_lead/student`, `ignore_message` | Lead list/form, Facebook inbox/detail |
| 1.2 Tư vấn | `log_consultation` | Lead detail |
| 1.3 Đánh giá đầu vào | `record_initial_assessment` (Giáo viên) | Lead detail |
| 1.4 Xác nhận thanh toán & chuyển đổi | `confirm_registration`, `convert_lead` | Lead detail |
| 2.1 Thiết lập khóa/lớp | Course/Class form (Quản lý), `save_session` | Khóa học, Lớp học |
| 2.2 Xếp lớp & lịch học | `admit_converted_lead`, `create_enrollment`, `confirm_payment`, `confirm_enrollment`, `place_in_class`, `remove_from_class`, `open_class`, `change_class_status` | Đăng ký & danh sách chờ, Chi tiết lớp |
| 2.3 Phân công giảng dạy | `assign_staff`, `end_staff_assignment` | Chi tiết lớp |
| 2.4 Điểm danh | `record_attendance` | Điểm danh |
| 3.1 Giao bài | `save_assignment`, `publish_assignment`, `sync_recipients`, `set_assignment_status` | Bài tập |
| 3.2 Bài nộp | `learning.services.submit` | Cổng HV – Bài tập |
| 3.3 Đánh giá & lỗi phát âm | `create_feedback`, `submit_for_review`, `approve_feedback`, `reject_feedback`, `record_student_error`, `change_error_status` | Hàng chờ chấm, Chấm bài, Hồ sơ phát âm |
| 3.4 Phản hồi kết quả | (đọc) chỉ Feedback APPROVED | Cổng HV – Feedback, Tiến độ phát âm |
| 4.1 Student 360° | `students.selectors.student_360` | Học viên 360° |
| 4.2 Tiếp nhận & phân loại | `create_ticket`, `assign_ticket`, `open_conversation`, `send_message` | Ticket, Hội thoại, Cổng HV – Hỗ trợ/Tin nhắn |
| 4.3 Xử lý & chăm sóc | `change_ticket_status`, `log_activity`, `close_conversation` | Ticket detail, Nhật ký chăm sóc |
| EE-05 Báo cáo | `dashboard.views.reports` | Báo cáo |
