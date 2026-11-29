# Ma trận quan hệ (Relationship Mapping)

> Sinh từ Django Models sau khi đồng bộ (11/2026). `AUTH_USER` = `django.contrib.auth.User` (bảng `auth_user`) – bảng hạ tầng Django, không tính trong 24 bảng nghiệp vụ.

Tổng số khóa ngoại: **53**.

| # | Bảng con | Cột FK | Bảng cha | Bản số | NULL | ON DELETE |
|---|---|---|---|---|---|---|
| 1 | LEAD | `assigned_to` | STAFF | N-1 | NULL | PROTECT |
| 2 | CONSULTATION_LOG | `lead_id` | LEAD | N-1 | NN | PROTECT |
| 3 | CONSULTATION_LOG | `performed_by` | STAFF | N-1 | NN | PROTECT |
| 4 | FACEBOOK_INBOUND_MESSAGE | `linked_lead_id` | LEAD | N-1 | NULL | PROTECT |
| 5 | FACEBOOK_INBOUND_MESSAGE | `linked_student_id` | STUDENT | N-1 | NULL | PROTECT |
| 6 | FACEBOOK_INBOUND_MESSAGE | `conversation_id` | CONVERSATION | N-1 | NULL | PROTECT |
| 7 | STUDENT | `converted_from_lead_id` | LEAD | OneToOne | NULL | PROTECT |
| 8 | STUDENT | `user_id` | AUTH_USER (Django) | OneToOne | NULL | PROTECT |
| 9 | CLASS | `course_id` | COURSE | N-1 | NN | PROTECT |
| 10 | ENROLLMENT | `student_id` | STUDENT | N-1 | NN | PROTECT |
| 11 | ENROLLMENT | `course_id` | COURSE | N-1 | NN | PROTECT |
| 12 | ENROLLMENT | `class_id` | CLASS | N-1 | NULL | PROTECT |
| 13 | ENROLLMENT | `confirmed_by` | STAFF | N-1 | NULL | PROTECT |
| 14 | CLASS_STAFF | `class_id` | CLASS | N-1 | NN | PROTECT |
| 15 | CLASS_STAFF | `staff_id` | STAFF | N-1 | NN | PROTECT |
| 16 | CLASS_STAFF | `assigned_by` | STAFF | N-1 | NULL | PROTECT |
| 17 | SESSION | `class_id` | CLASS | N-1 | NN | PROTECT |
| 18 | ATTENDANCE | `session_id` | SESSION | N-1 | NN | PROTECT |
| 19 | ATTENDANCE | `enrollment_id` | ENROLLMENT | N-1 | NN | PROTECT |
| 20 | ATTENDANCE | `recorded_by` | STAFF | N-1 | NN | PROTECT |
| 21 | ASSIGNMENT | `class_id` | CLASS | N-1 | NN | PROTECT |
| 22 | ASSIGNMENT | `created_by` | STAFF | N-1 | NN | PROTECT |
| 23 | ASSIGNMENT_RECIPIENT | `assignment_id` | ASSIGNMENT | N-1 | NN | PROTECT |
| 24 | ASSIGNMENT_RECIPIENT | `enrollment_id` | ENROLLMENT | N-1 | NN | PROTECT |
| 25 | SUBMISSION | `recipient_id` | ASSIGNMENT_RECIPIENT | N-1 | NN | PROTECT |
| 26 | FEEDBACK | `enrollment_id` | ENROLLMENT | N-1 | NN | PROTECT |
| 27 | FEEDBACK | `created_by` | STAFF | N-1 | NN | PROTECT |
| 28 | FEEDBACK | `reviewed_by` | STAFF | N-1 | NULL | PROTECT |
| 29 | FEEDBACK | `submission_id` | SUBMISSION | N-1 | NULL | PROTECT |
| 30 | PRONUNCIATION_ERROR | `created_by` | STAFF | N-1 | NN | PROTECT |
| 31 | STUDENT_PRONUNCIATION_PROFILE | `student_id` | STUDENT | OneToOne | NN | PROTECT |
| 32 | STUDENT_PRONUNCIATION_PROFILE | `confirmed_by` | STAFF | N-1 | NULL | PROTECT |
| 33 | STUDENT_PRONUNCIATION_ERROR | `pronunciation_profile_id` | STUDENT_PRONUNCIATION_PROFILE | N-1 | NN | PROTECT |
| 34 | STUDENT_PRONUNCIATION_ERROR | `pronunciation_error_id` | PRONUNCIATION_ERROR | N-1 | NN | PROTECT |
| 35 | STUDENT_PRONUNCIATION_ERROR | `source_submission_id` | SUBMISSION | N-1 | NULL | PROTECT |
| 36 | STUDENT_PRONUNCIATION_ERROR | `identified_by` | STAFF | N-1 | NN | PROTECT |
| 37 | PRONUNCIATION_HISTORY | `student_pronunciation_error_id` | STUDENT_PRONUNCIATION_ERROR | N-1 | NN | PROTECT |
| 38 | PRONUNCIATION_HISTORY | `updated_by` | STAFF | N-1 | NN | PROTECT |
| 39 | CONVERSATION | `student_id` | STUDENT | N-1 | NN | PROTECT |
| 40 | CONVERSATION | `created_by` | STAFF | N-1 | NN | PROTECT |
| 41 | MESSAGE | `conversation_id` | CONVERSATION | N-1 | NN | PROTECT |
| 42 | MESSAGE | `sender_id` | AUTH_USER (Django) | N-1 | NN | PROTECT |
| 43 | CARE_TICKET | `student_id` | STUDENT | N-1 | NN | PROTECT |
| 44 | CARE_TICKET | `conversation_id` | CONVERSATION | N-1 | NULL | PROTECT |
| 45 | CARE_TICKET | `assigned_to` | STAFF | N-1 | NULL | PROTECT |
| 46 | TICKET_HISTORY | `care_ticket_id` | CARE_TICKET | N-1 | NN | PROTECT |
| 47 | TICKET_HISTORY | `changed_by` | STAFF | N-1 | NN | PROTECT |
| 48 | TICKET_HISTORY | `old_assigned_to` | STAFF | N-1 | NULL | PROTECT |
| 49 | TICKET_HISTORY | `new_assigned_to` | STAFF | N-1 | NULL | PROTECT |
| 50 | CARE_ACTIVITY | `student_id` | STUDENT | N-1 | NN | PROTECT |
| 51 | CARE_ACTIVITY | `care_ticket_id` | CARE_TICKET | N-1 | NULL | PROTECT |
| 52 | CARE_ACTIVITY | `performed_by` | STAFF | N-1 | NN | PROTECT |
| 53 | STAFF | `user_id` | AUTH_USER (Django) | OneToOne | NN | PROTECT |

## Nguyên tắc tham chiếu

- Mọi trường *người thực hiện / phụ trách / duyệt / ghi nhận* tham chiếu `STAFF.staff_id` (DB-27).
- Chỉ `STAFF.user_id`, `STUDENT.user_id` (1–1) và `MESSAGE.sender_id` tham chiếu tài khoản `auth_user`.
- Tất cả khóa ngoại dùng `PROTECT`: không xóa dây chuyền dữ liệu nghiệp vụ; muốn ngừng sử dụng thì chuyển trạng thái (INACTIVE, CANCELLED, CLOSED…).
- Quan hệ chéo bảng không biểu diễn được bằng FK được kiểm tra ở tầng service (xem `docs/ERD/erd.md` mục 4).
