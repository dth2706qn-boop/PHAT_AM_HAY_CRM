# Lịch sử thay đổi

## 22/11/2026 – Kiểm toán & hoàn thiện
Xem `AUDIT_REPORT_2026-11-22.md` (thay đổi, model, migration, phân quyền, hạn chế) và `TEST_REPORT_2026-11-22.md`. Các báo cáo theo ngày 17–21/11 đã được gộp/loại bỏ.

---

> **Ghi chú phiên bản:** Đây là báo cáo lịch sử của các đợt đồng bộ trước. Báo cáo đối chiếu mới nhất so với ZIP gốc là `docs/CHANGE_REPORT_FROM_ORIGINAL_2026-11-18.md`; báo cáo cải tiến là `docs/IMPROVEMENT_REPORT_2026-11-18.md`; kiểm thử mới nhất là `docs/TEST_REPORT_2026-11-18.md`. Khi nội dung khác nhau, ưu tiên các báo cáo ngày 18/11/2026.

# Báo cáo thay đổi – Rà soát, đồng bộ và hoàn thiện CRM Phát Âm Hay (11/2026)

**Đầu vào:** `DATA_FLOW_DIAGRAM.docx` (DFD – nguồn chuẩn cho kho, tiến trình, luồng), `ERD.docx` (24 bảng – nguồn chuẩn cho cấu trúc dữ liệu), `Phát Âm Hay CRM – Demo giao diện.html` (mẫu cho phong cách cổng học viên), `PHAT_AM_HAY_CRM_UI_REDESIGN.zip` (mã nguồn Sprint 4 + giao diện mới, nền để kế thừa).

**Quyết định của chủ dự án trong đợt này:** (1) dùng `auth.User` mặc định, vai trò bằng Group; (2) làm lại migration từ đầu; (3) không triển khai AI; (4) danh sách chờ: xếp vào lớp chưa mở thì giữ chỗ trong lớp, vẫn WAITLISTED.

Nhãn trạng thái: **Đã chỉnh sửa** · **Giữ nguyên** · **Đã loại bỏ** · **Chưa thể thực hiện** · **Cần xác nhận**.

## 1. Tài liệu

| Thành phần | Trước | Sau | Lý do | Trạng thái |
|---|---|---|---|---|
| DFD (docx) | Mô tả 1.0 và 2.0 cùng tạo/liên kết hồ sơ D2; sĩ số “5–10” cố định; quy tắc danh sách chờ chung chung; “danh mục nhóm lỗi”; học viên gửi yêu cầu qua chat | `docs/DATA_FLOW_DIAGRAM_v2.docx`: giữ nguyên văn bản và hình gốc, thêm 6 ghi chú đồng bộ (nền xanh) + phụ lục nhật ký đồng bộ | Làm rõ để DFD, ERD và mã nguồn khớp nhau mà không sửa nội dung gốc | Đã chỉnh sửa |
| Hình DFD (Context, Level 0, Level 1) | 7 hình | Giữ nguyên | Sau khi chỉnh mã (tách bước 2.2 ghi D2), hệ thống bám đúng các luồng/kho trong hình | Giữ nguyên |
| ERD (docx) | 24 bảng; đoạn “AI có thể hỗ trợ…”; duration/error_category chưa rõ | `docs/ERD_v2.docx`: thêm ghi chú (không AI, đơn vị duration, giá trị error_category) + phụ lục quyết định triển khai | Đồng bộ với quyết định của chủ dự án | Đã chỉnh sửa |
| Data dictionary, ERD Mermaid/PNG/SVG, `schema.sql`, `constraints.md` | Sinh từ schema cũ (23 bảng có USER/ROLE/USER_ROLE…) | Sinh lại từ Models mới bằng `export_schema` | Khớp DB thật | Đã chỉnh sửa |
| `docs/ERD/erd.md` | Nhật ký vấn đề Sprint 3 | Phạm vi 24 bảng, 13 quyết định triển khai, bảng trạng thái, DB-01…DB-30 → nơi kiểm soát → test | Truy xuất ràng buộc | Đã chỉnh sửa |
| `relationship_mapping.md` | Quan hệ schema cũ | 55 khóa ngoại sinh từ Models | Khớp DB | Đã chỉnh sửa |
| Quy trình nghiệp vụ | Không có tài liệu riêng | `docs/DFD/business_processes.md`: DFD L0 rút gọn, 6 sơ đồ trạng thái, 3 sơ đồ tuần tự | Bổ sung theo yêu cầu | Đã chỉnh sửa |
| Traceability | Ánh xạ theo bảng cũ (LEAD_INTERACTION, ERROR_CODE…) | `dfd_erd_mapping.md`, `requirement_traceability.md` theo 24 bảng, tiến trình, service, test | Đồng bộ | Đã chỉnh sửa |
| Kiến trúc | Mô tả custom User, `password_hash`, USER_ROLE | `system_architecture.md` (+PNG), `module_mapping.md` | Đồng bộ | Đã chỉnh sửa |
| Wireframe Sprint 4 (15 trang HTML) | Wireframe theo schema/màn hình cũ | Chuyển vào `docs/_ARCHIVE/WIREFRAME_sprint4`; thay bằng `docs/UI/README.md` + 37 ảnh chụp màn hình thật | Wireframe cũ không còn đúng; ảnh thật phản ánh đúng giao diện | Đã loại bỏ (lưu trữ) |
| `SPRINT3_HANDOVER.md`, `SPRINT4_IMPLEMENTATION.md`, `UI_REDESIGN_NOTES.md`, `submit_sequence.png` | Tài liệu hiện hành | Chuyển vào `docs/_ARCHIVE/` kèm ghi chú “đã thay thế” | Không còn mô tả đúng hệ thống | Đã loại bỏ (lưu trữ) |
| Evidence gốc `docs/EVIDENCE/*` | Ảnh + log Sprint 4 | Không sửa | Yêu cầu không thay đổi evidence gốc | Giữ nguyên |
| Evidence mới | — | `docs/EVIDENCE/2026-11_dong_bo/` (log test, log E2E, kết quả JSON, ảnh responsive) | Bằng chứng kiểm thử thật của đợt này | Đã chỉnh sửa |
| README, `.env.example`, `requirements.txt` | README nói “không có màn hình báo cáo độc lập”, tài khoản demo cũ | README mới (demo 5 vai trò, Group/STAFF, Facebook webhook, E2E); `.env.example` thêm `FACEBOOK_*`; requirements giữ `Django>=5.2,<5.3` | Hướng dẫn chạy đúng phiên bản mới | Đã chỉnh sửa |

## 2. Cơ sở dữ liệu

| Thành phần | Trước | Sau | Lý do | Trạng thái |
|---|---|---|---|---|
| Danh sách bảng | 23 bảng, gồm `user`, `role`, `user_role`, `lead_interaction`, `care_interaction`, `error_category`, `error_code`, `pronunciation_profile`, `error_status_history`; thiếu 11 bảng của ERD | Đúng 24 bảng ERD (xem `docs/ERD/erd.md`), tên bảng/cột khớp 100% (212 thuộc tính đối chiếu tự động) | ERD là chuẩn cấu trúc | Đã chỉnh sửa |
| Bảng `user`, `role`, `user_role` (custom) | `AUTH_USER_MODEL = accounts.User`, `account_status` | `django.contrib.auth.User` + Group (seed bằng migration `accounts.0002_seed_groups`) | Quyết định chủ dự án; ERD ghi “không cần ROLE/USER_ROLE nếu dùng Group” | Đã loại bỏ |
| `LEAD.converted_student` | Có (không có trong ERD) | Không có; quan hệ ngược qua `STUDENT.converted_from_lead` (UNIQUE) | Không thêm cột ngoài ERD | Đã loại bỏ |
| STAFF | Không có; người thực hiện trỏ tới USER | Bảng STAFF; mọi trường người thực hiện/phụ trách/duyệt → `STAFF.staff_id`; MESSAGE.sender, STAFF.user, STUDENT.user → `auth_user` | DB-27…DB-29 | Đã chỉnh sửa |
| ENROLLMENT | Thuộc app `students` | Thuộc app `training` (kho D3 theo DFD); `db_table` không đổi | Đúng kho DFD | Đã chỉnh sửa |
| Ràng buộc | CHECK một phần | CHECK cho mọi trường trạng thái/loại; UNIQUE có điều kiện: 1 Enrollment ACTIVE/HV, 1 bài is_final/lượt nhận, 1 lỗi đang mở/mã lỗi/hồ sơ, 1 phân công ACTIVE/lớp/nhân sự/vai trò; CHECK liên kết Facebook (DB-14, DB-23), CHECK chuyển trạng thái lịch sử phát âm (DB-20), resolved_at/closed_at nhất quán | Kiểm soát ở tầng DB | Đã chỉnh sửa |
| Migration | 0001/0002/0003 trên schema cũ | Xóa toàn bộ, tạo lại `0001_initial` (crm, care có thêm `0002_initial` do Django tách khóa ngoại vòng) + `accounts.0002_seed_groups` | Quyết định chủ dự án | Đã chỉnh sửa |
| Trạng thái Feedback | DRAFT, REVIEWED, PUBLISHED | DRAFT, PENDING_REVIEW, APPROVED, REJECTED (theo ERD) | Đồng bộ ERD | Đã chỉnh sửa |
| `seed_demo` | Theo schema cũ | Viết lại: idempotent, hợp lệ ràng buộc, đi qua services, phủ đủ 24 bảng | Yêu cầu | Đã chỉnh sửa |

## 3. Backend (nghiệp vụ)

| Thành phần | Trước | Sau | Lý do | Trạng thái |
|---|---|---|---|---|
| Kiến trúc Views → Services → Models | Có | Giữ, mở rộng; mọi thao tác ghi qua service với `transaction.atomic` | Kế thừa | Giữ nguyên |
| Chuyển đổi Lead | Một service ở `students` | `crm.confirm_registration` (bắt buộc xác nhận thanh toán, lưu log REGISTRATION_CONFIRMED) → `crm.convert_lead` (1.4) gọi `training.admit_converted_lead` (2.2) trong cùng transaction: Student + Enrollment PAID/WAITLISTED | DB-02, DB-03; khớp sơ đồ DFD | Đã chỉnh sửa |
| Kiểm tra trùng | Theo SĐT | SĐT chuẩn hóa (+84/0, bỏ khoảng trắng) + email, trên cả Lead và Student | 1.1 | Đã chỉnh sửa |
| Xếp lớp/danh sách chờ | Chưa có giữ chỗ | `place_in_class`: lớp đang chạy → ACTIVE; lớp chưa mở → giữ chỗ (WAITLISTED + class_id, lớp PLANNED → WAITING); lớp đầy → từ chối. `open_class` (chỉ Quản lý): cần GV, buổi học, đủ min (hoặc mở sớm), WAITLISTED → ACTIVE. Hủy lớp → đăng ký trở về danh sách chờ | Quyết định chủ dự án; DB-04…DB-06 | Đã chỉnh sửa |
| Phân công, điểm danh | Có | Phân công: loại nhân sự + Group phải khớp vai trò; điểm danh: chỉ nhân sự được phân công (DB-08, DB-22) | | Đã chỉnh sửa |
| Bài tập/bài nộp | Có | GV được phân công tạo/giao (DB-24); nộp: đúng chủ, link tên miền cho phép, giới hạn lần nộp, 1 bài is_final, LATE khi quá hạn | DB-09…DB-12 | Đã chỉnh sửa |
| Feedback | GV đánh giá rồi công bố | TA soạn nháp/gửi duyệt; GV phụ trách duyệt/từ chối; học viên chỉ thấy APPROVED; đã duyệt thì không ghi đè | ERD D5 | Đã chỉnh sửa |
| Phát âm | Theo ERROR_CODE/ERROR_CATEGORY | Danh mục PRONUNCIATION_ERROR (Quản lý); GV ghi nhận lỗi cho HV, không trùng lỗi đang mở, lịch sử NULL→NEW→IMPROVING→IMPROVED | DB-19, DB-20, DB-25 | Đã chỉnh sửa |
| Chăm sóc | CARE_TICKET + CARE_INTERACTION | Ticket phân phạm vi (dịch vụ → CSKH, học tập → TA của lớp), TICKET_HISTORY ghi người phụ trách cũ/mới, chuyển trạng thái hợp lệ; Conversation/Message; CARE_ACTIVITY theo vai trò | DFD 4.2–4.3, DB-16, DB-17, DB-26 | Đã chỉnh sửa |
| Facebook | Không có | Webhook `/crm/facebook/webhook/`: xác minh GET, chữ ký HMAC-SHA256, idempotent, bỏ echo; CSKH xác minh → Lead/Học viên/Bỏ qua; không gửi trả lời từ CRM | EE-06 | Đã chỉnh sửa |
| Báo cáo (EE-05) | Bảng đếm cơ bản | Trang báo cáo Quản lý có lọc theo ngày: Lead theo trạng thái/nguồn, tỷ lệ chuyển đổi, đăng ký, sĩ số lớp, điểm danh, ticket | DFD EE-05 | Đã chỉnh sửa |
| AI | Không có | Không triển khai | Quyết định chủ dự án | Đã loại bỏ (khỏi phạm vi) |

## 4. Giao diện

| Thành phần | Trước | Sau | Lý do | Trạng thái |
|---|---|---|---|---|
| Phong cách Giao diện Quản lý (`base.html`, `app.css`, trang đăng nhập) | Giao diện redesign Sprint 4 | Giữ nguyên phong cách; menu viết lại theo vai trò; thêm thành phần (badge trạng thái, timeline, khung chat, mini-form, thanh báo cáo) | Kế thừa, không dùng mẫu học viên cho quản lý | Giữ nguyên (mở rộng) |
| Màn hình nghiệp vụ nhân sự | Theo schema cũ | Viết lại theo 24 bảng: Lead, Facebook, Học viên 360°, Khóa/Lớp/Đăng ký, Điểm danh, Bài tập, Chấm bài, Danh mục lỗi, Hồ sơ phát âm, Ticket, Hội thoại, Nhật ký chăm sóc, Báo cáo, Nhân sự | Đồng bộ dữ liệu | Đã chỉnh sửa |
| Giao diện học viên | Dùng chung layout quản lý (`/students/me/`, `learning/submit`) | Cổng riêng `/hoc-vien/` (10 màn hình) theo phong cách mẫu: mascot, thẻ KPI pastel, vòng tiến độ, chip trạng thái; dữ liệu thật; chỉ chức năng học viên | Yêu cầu | Đã chỉnh sửa |
| Dữ liệu tĩnh trong mẫu (bảng xếp hạng, số liệu giả) | Có trong mẫu | Không đưa vào | Không dùng dữ liệu giả | Đã loại bỏ |
| Nhãn D5–D8 trong mẫu | Không khớp DFD | Không dùng | Mẫu không phải nguồn chuẩn dữ liệu | Đã loại bỏ |
| Responsive | Có | Đã kiểm tra desktop 1440, tablet 820, mobile 390 – không tràn ngang | Yêu cầu | Đã chỉnh sửa |

## 5. Chưa thể thực hiện

| Nội dung | Lý do | Đề xuất |
|---|---|---|
| Kiểm thử webhook với Facebook thật | Cần HTTPS công khai + ứng dụng Meta đã duyệt quyền `pages_messaging` | Đã kiểm thử bằng payload ký HMAC giả lập (test tự động). Khi triển khai: đặt `FACEBOOK_*`, đăng ký webhook, gửi thử 1 tin |
| Khóa dòng khi ghi đồng thời | `select_for_update` không có tác dụng trên SQLite | Khi triển khai nhiều người dùng đồng thời nên chuyển PostgreSQL (mã đã sẵn sàng) |
| Kiểm thử trên Safari/Firefox, thiết bị thật | Môi trường chỉ có Chromium (Playwright) | Kiểm tra thủ công trước nghiệm thu |
| Vẽ lại hình DFD trong docx | Hình là ảnh xuất từ công cụ vẽ gốc (không có tệp nguồn) | Không cần thiết (luồng không đổi); nếu muốn, sửa trên tệp gốc theo phụ lục |
| Triển khai hosting | Ngoài phạm vi đợt này | Theo README mục 7 |

## 6. Cần xác nhận

| # | Nội dung đã áp dụng (giả định) | Ảnh hưởng nếu khác |
|---|---|---|
| X1 | Chỉ xác nhận Enrollment (sang danh sách chờ) khi đã thanh toán (`PAID`) | Nếu cho nợ học phí: nới điều kiện trong `confirm_enrollment` |
| X2 | Giáo viên xem được Lead NEW/CONSULTING (chỉ để nhập đánh giá đầu vào), không thấy thông tin chuyển đổi | Nếu không muốn: CSKH nhập hộ kết quả |
| X3 | CSKH xếp lớp; chỉ Quản lý mở lớp, phân công nhân sự, đổi trạng thái lớp; Quản lý được “mở sớm” khi chưa đủ sĩ số tối thiểu | Điều chỉnh quyền trong `training.services` |
| X4 | Học viên không tự mở hội thoại (do `CONVERSATION.created_by` NN → STAFF); gửi yêu cầu qua ticket, nhân sự mở hội thoại | Muốn học viên tự mở chat cần đổi ERD (cho phép NULL) |
| X5 | Ticket học viên tự tạo không có dòng TICKET_HISTORY ban đầu (`changed_by` NN → STAFF) | Muốn có cần đổi ERD |
| X6 | Liên kết Lead với học viên đã có chỉ ghi trong nhật ký tư vấn (LEAD không có cột học viên) | Muốn truy vấn trực tiếp cần thêm cột (đổi ERD) |
| X7 | `COURSE.duration` = số buổi học | Nếu là số tuần/giờ: đổi nhãn |
| X8 | Tạo Lead từ tin Facebook bắt buộc có số điện thoại | Nếu chấp nhận Lead chỉ có Facebook: đổi ERD (phone NN) |
| X9 | Hệ thống lưu học phí đăng ký = học phí khóa học (CSKH có thể nhập khác khi chuyển đổi) | — |


## 7. Nhiệm vụ 4 – Nhắc lịch học và hạn bài tập

| Thành phần | Thay đổi | Ghi chú |
|---|---|---|
| `apps.care.models.Notification` | Bổ sung một bảng hỗ trợ trong App `care` vì mã nguồn trước đó không có Notification model | Giữ nguyên 24 bảng ERD gốc; tổng 25 bảng do dự án quản lý |
| `apps.care.services.send_due_notifications` | Tạo thông báo theo Enrollment ACTIVE, AssignmentRecipient ASSIGNED, Assignment PUBLISHED và Submission cuối hợp lệ | Chạy lặp không trùng nhờ `idempotency_key` UNIQUE |
| `apps/core/management/commands/send_reminders.py` | Lệnh tạo thông báo định kỳ | Scheduler ngoài Django chạy mỗi 5 phút; không cần Celery/Redis |
| Cổng học viên V9 | Hiển thị thông báo trên trang chủ, đánh dấu đã đọc | Chỉ thông báo nội bộ trong CRM; không gửi SMS/Zalo/email |
| Migration | `care.0003_notification`, `care.0004_notification_ix_notification_inbox` | Chỉ tạo bảng/index mới, không cập nhật hoặc xóa dữ liệu nghiệp vụ cũ |

## [UI-REDESIGN] 2026-11-15 – Chuẩn hóa Dashboard, Reports và quyền theo DFD

### Danh sách file đã sửa trong đợt UI-REDESIGN

| File | Vị trí được đánh dấu | Nội dung thay đổi |
|---|---|---|
| `apps/dashboard/views.py` | Hàm `home()`, `reports()` – `[UI-REDESIGN]` | Dashboard theo vai trò; 4 KPI Quản lý; báo cáo chỉ tổng hợp P1/P2; bỏ D4/D5/D7 khỏi báo cáo quản trị |
| `templates/dashboard/home.html` | Comment đầu template và các khối theo vai trò | Bố cục Dashboard gọn, truy cập nhanh và lịch theo vai trò |
| `templates/dashboard/reports.html` | Comment đầu template | Tách báo cáo Tuyển sinh và Đào tạo; lọc thời gian/khóa/lớp |
| `templates/dashboard/_report_card.html` | Toàn bộ component | Thẻ thống kê có số lượng và tỷ trọng |
| `static/css/app.css` | Khối cuối file `[UI-REDESIGN]` | Căn chỉnh thẻ báo cáo và thanh tỷ trọng |
| `templates/base.html` | Các điều kiện Sidebar/Topbar | Menu và tìm kiếm hiển thị theo đúng vai trò |
| `apps/core/context_processors.py` | `user_roles()` | Badge Facebook chỉ tính cho CSKH |
| `apps/crm/views.py`, `apps/crm/services.py` | Lead, Facebook Inbox và các service P1 | CSKH xử lý Lead/inbox; Giáo viên chỉ đánh giá đầu vào; Quản lý không vào P1 |
| `apps/training/views.py`, `apps/training/services.py` | Course, Class, Enrollment, Session, Attendance | Quản lý quản trị khóa/lớp/lịch; CSKH đăng ký/xếp lớp; Trợ giảng điểm danh |
| `apps/learning/views.py` | `AssignmentListView`, `assignment_detail()` | D4 chỉ dành Giáo viên/Trợ giảng |
| `apps/feedback/views.py` | Review Queue, Pending Feedback, Submission/Feedback detail | D5 chỉ dành Giáo viên/Trợ giảng theo lớp được phân công |
| `apps/care/views.py`, `apps/care/services.py` | `CARE_ROLES` và các service D7 | Ticket/hội thoại/chăm sóc do CSKH/Trợ giảng thực hiện |
| `apps/students/views.py`, `apps/students/selectors.py` | Student List, Student 360°, `can_view_student()` | Student 360° dành CSKH/GV/TA; Quản lý xem số liệu tổng hợp |
| `apps/accounts/services.py` | `provision_student_account()` | Cấp tài khoản học viên thuộc CSKH |
| `apps/portal/tests.py`, `apps/training/tests.py` | Ma trận role và attendance tests | Cập nhật kiểm thử quyền mới theo DFD |
| `docs/CHANGE_REPORT.md` | Mục `[UI-REDESIGN]` | Ghi nhận danh sách thay đổi và kết quả kiểm thử |

### File đã sửa (chi tiết)
- `apps/dashboard/views.py`: rút gọn Dashboard Quản lý còn 4 KPI thuộc P1/P2; bỏ tác vụ D4/D5/D7 khỏi Dashboard Quản lý; tách danh sách việc theo CSKH, Giáo viên, Trợ giảng; báo cáo chỉ tổng hợp P1/P2 → EE-05.
- `templates/dashboard/home.html`: thiết kế lại Dashboard theo vai trò, giảm thẻ KPI, tách công việc và truy cập nhanh; không hiển thị chấm bài/hội thoại cho Quản lý.
- `templates/dashboard/reports.html`: thay bố cục báo cáo dài thành 2 nhóm Tuyển sinh và Đào tạo, bộ lọc rút còn thời gian/khóa học/lớp, KPI có ngữ cảnh, biểu đồ thanh ngang có tỷ trọng và bảng sĩ số lớp.
- `templates/base.html`: Sidebar Quản lý không còn menu Bài tập, Chấm bài/Feedback, Ticket, Hội thoại và Nhật ký chăm sóc; Giáo viên/Trợ giảng vẫn có phân hệ tác nghiệp đúng vai trò.
- `apps/learning/views.py`: loại ADMIN khỏi quyền vào danh sách/chi tiết bài tập D4; yêu cầu nhân sự thuộc lớp được phân công.
- `apps/feedback/views.py`: loại ADMIN khỏi hàng chờ chấm bài/feedback D5 và chi tiết; chỉ Giáo viên/Trợ giảng theo lớp được phân công.
- `apps/care/views.py`: loại ADMIN khỏi các màn hình Ticket, Hội thoại, Nhật ký chăm sóc D7; CSKH/Trợ giảng tiếp tục xử lý theo phạm vi nghiệp vụ.

### Quy tắc giao diện/quyền sau chỉnh sửa
- Quản lý: Dashboard và báo cáo tổng hợp P1/P2; quản trị khóa học, lớp, lịch, phân công nhân sự, tài khoản nhân sự và danh mục lỗi phát âm. Không vào Lead, Facebook inbox, Student 360°, danh sách Enrollment, chấm bài, Feedback, điểm danh, Ticket hoặc hội thoại tác nghiệp.
- CSKH: xử lý Lead, Facebook inbound, đăng ký/xếp lớp, ticket dịch vụ, hội thoại và chăm sóc.
- Giáo viên: lớp được phân công, giao bài, đánh giá bài nộp, duyệt feedback và hồ sơ phát âm.
- Trợ giảng: lớp được phân công, điểm danh, theo dõi bài nộp, soạn feedback nháp và hỗ trợ học tập.

### Ghi chú kiểm thử
Các thay đổi quyền được áp dụng ở view/backend, không chỉ ẩn menu. Cần chạy `python manage.py check` và bộ test hiện có trong môi trường dự án để xác nhận tương thích với dữ liệu/migrations của bản ZIP.

- `apps/training/views.py`: giới hạn thao tác điểm danh cho Trợ giảng; Quản lý/CSKH từ lịch tổng quan đi tới chi tiết lớp, không đi thẳng vào màn hình điểm danh.
- `templates/base.html`: chỉ CSKH nhận menu hộp thư Facebook inbound; Quản lý theo dõi Lead và kết quả tuyển sinh, không xử lý hộp thư.
- `templates/dashboard/_report_card.html`, `static/css/app.css`: chuẩn hóa thẻ biểu đồ, nhãn số lượng/tỷ trọng, khoảng cách và màu biểu đồ để báo cáo dễ đọc hơn.

- `apps/crm/views.py`, `apps/crm/services.py`: giới hạn nghiệp vụ Lead và hộp thư Facebook cho CSKH (Giáo viên chỉ đánh giá đầu vào); Quản lý nhận số liệu tuyển sinh qua báo cáo P1, không xử lý Lead/inbox.
- `apps/training/views.py`, `apps/training/services.py`: tách quyền xếp lớp cho CSKH, mở lớp/phân công/lập lịch cho Quản lý và điểm danh cho Trợ giảng được phân công; Enrollment list/detail chỉ dành CSKH.
- `templates/base.html`, `templates/dashboard/home.html`, `apps/dashboard/views.py`: Quản lý không còn lối tắt Lead/Enrollment/inbox; KPI tuyển sinh dẫn về Báo cáo.
- `apps/crm/views.py`: danh sách Lead/chi tiết Lead và hộp thư Facebook chỉ dành CSKH (Giáo viên chỉ xem Lead đang cần đánh giá); Quản lý không truy cập tác nghiệp P1.
- `apps/students/views.py`, `apps/students/selectors.py`, `apps/accounts/services.py`, `templates/base.html`, `templates/training/class_detail.html`: Student 360° và hồ sơ chi tiết dành cho CSKH/GV/TA theo phạm vi; Quản lý xem số liệu học viên tổng hợp trong báo cáo và danh sách sĩ số lớp, không mở toàn bộ hội thoại/chăm sóc từ Student 360°.
- `apps/training/views.py`, `templates/base.html`: danh mục khóa học dành Quản lý quản trị và CSKH tra cứu; Giáo viên/Trợ giảng không có menu không thuộc phạm vi công việc.
- `apps/crm/services.py`: sửa lời gọi `admit_converted_lead` đang truyền thừa tham số `performed_by`, được phát hiện khi chạy test luồng chuyển đổi Lead.
- `apps/training/tests.py`: cập nhật kiểm thử quyền điểm danh theo DFD (Trợ giảng được phân công; Quản lý bị từ chối).
- `apps/portal/tests.py`: cập nhật ma trận kiểm thử quyền theo vai trò, xác nhận Quản lý truy cập báo cáo/đào tạo/quản trị nhưng bị từ chối các workspace Lead, Facebook inbox, Student 360, Enrollment, Learning, Feedback và Care.

### Kết quả xác minh sau UI-REDESIGN
- `python manage.py check`: **PASS**, không có lỗi hệ thống.
- `python manage.py makemigrations --check --dry-run`: **PASS**, không phát sinh thay đổi schema/migration.
- Biên dịch template Django: **PASS** với `base.html`, `dashboard/home.html`, `dashboard/reports.html`, `_report_card.html`, `training/class_detail.html`.
- Kiểm thử theo nhóm ứng dụng: **68 tests PASS** (CRM + Training: 30; Learning + Feedback: 11; Students + Accounts: 12; Care: 9; Portal: 6).
- Một lần chạy toàn bộ test suite trong cùng một tiến trình bị timeout ở môi trường kiểm thử; các nhóm ứng dụng đã được chạy tách riêng và đều hoàn tất PASS.

## [REPORT-REDESIGN] 2026-11-15 – Thiết kế lại trang Báo cáo quản trị

| File | Vị trí đánh dấu | Nội dung chỉnh sửa |
|---|---|---|
| `templates/dashboard/reports.html` | Comment `[REPORT-REDESIGN]` ở đầu template; các khối `report-hero`, `report-tabs`, `report-filter`, `report-section` | Chuyển trang dài thành 2 tab Tuyển sinh/Đào tạo; bộ lọc gọn; KPI phân bố theo lưới; nhóm biểu đồ theo chủ đề; bảng sĩ số chỉ nằm trong tab Đào tạo; giữ nguyên dữ liệu lấy từ queryset hiện có. |
| `static/css/app.css` | Khối cuối file `[REPORT-REDESIGN]` | Bổ sung phong cách analytics SaaS: phân cấp tiêu đề, tab, bộ lọc, KPI, thẻ biểu đồ, bảng dữ liệu và responsive cho tablet/mobile. |
| `docs/CHANGE_REPORT.md` | Mục này | Ghi lại thay đổi và nguyên tắc dữ liệu. |

### Quy tắc dữ liệu và hiển thị
- Không tạo dữ liệu mẫu hoặc số liệu giả cho báo cáo.
- Tab Tuyển sinh hiển thị tổng Lead, Lead chuyển đổi, tỷ lệ chuyển đổi, Lead theo nguồn, trạng thái và xu hướng theo tháng.
- Tab Đào tạo hiển thị học viên, đăng ký, khóa học, lớp học, chuyên cần, phân bố trạng thái và bảng sĩ số lớp.
- Bộ lọc ngày/khóa học/lớp học tiếp tục gửi GET đến view hiện tại; chuyển tab giữ lại các giá trị lọc.
- Không bổ sung báo cáo bài nộp/chấm bài/hội thoại vì DFD hiện tại chưa mô tả luồng tổng hợp P3/P4 về EE-05.
- Ngày dùng input type=date theo định dạng ISO của trình duyệt; trình duyệt hiển thị theo locale hệ điều hành, tránh hard-code placeholder kiểu Mỹ.

### Kiểm thử
- Chưa chạy được `manage.py check` trong môi trường chỉnh sửa hiện tại vì môi trường Python không có Django cài đặt (`ModuleNotFoundError: django`).
- Cần xác nhận lại bằng môi trường ảo của dự án: `python manage.py check`, `python manage.py test apps.dashboard` và kiểm tra trực quan 2 tab trên desktop/mobile.


## [REPORT-REDESIGN-FIX] 2026-11-15 – Khắc phục CSS trang Báo cáo không được áp dụng

| File | Vị trí đánh dấu | Nội dung sửa |
|---|---|---|
| `templates/dashboard/reports.html` | Ngay sau `{% block content %}`, khối `<style>` có comment `[REPORT-REDESIGN-FIX]` | Đưa bộ quy tắc CSS chuyên biệt của trang báo cáo vào chính template. Khắc phục trường hợp trình duyệt đang nạp bản `app.css` cũ/cache hoặc static collection chưa cập nhật khiến tab, bộ lọc, KPI và biểu đồ mất bố cục. Bổ sung quy tắc layout rõ ràng cho desktop/tablet/mobile. Không thay đổi truy vấn hay dữ liệu báo cáo. |

**Nguyên nhân theo ảnh lỗi:** Các class `report-*` có trong HTML nhưng trình duyệt không áp dụng bộ CSS tương ứng; dấu hiệu là tab, label, KPI và thẻ biểu đồ hiển thị như văn bản HTML mặc định. Bản sửa đặt CSS tại template để trang không còn phụ thuộc riêng vào static cache.

**Kiểm thử:** Đã kiểm tra cấu trúc template và đóng gói ZIP. Chưa chạy `manage.py check` trong môi trường đóng gói vì môi trường hiện tại không cài Django; cần kiểm tra lại bằng môi trường ảo của dự án.


## [REPORT-GRID-FIX] Khắc phục lỗi card báo cáo bị co hẹp

- File `templates/dashboard/_report_card.html`: bỏ các class Bootstrap `col-md-6 col-xl-4` khỏi phần tử con nằm trong CSS Grid; thay bằng wrapper `article.report-card`.
- File `templates/dashboard/reports.html`: ép các grid item và report card `width:100%`, `max-width:none`, `min-width:0`; bổ sung breakpoint 3/2/1 cột.
- Nguyên nhân: class Bootstrap `.col-xl-4` đặt `width/max-width/flex-basis` theo 1/3 container, đồng thời CSS Grid đã chia cột; kích thước bị nhân đôi nên mỗi card chỉ còn một phần nhỏ của track và chữ bị bẻ từng ký tự.


## [MERGE-REMINDERS-UI] Hợp nhất UI-REDESIGN vào bản Reminders

- Nền áp dụng: `PHAT_AM_HAY_CRM_DONG_BO(9)_REMINDERS_DA_HOAN_THIEN(1).zip`.
- Giữ nguyên các thay đổi mới có sẵn của bản Reminders, bao gồm Notification, `send_due_notifications`, migrations, lệnh `send_reminders` và cổng học viên.
- Hợp nhất thay đổi UI-REDESIGN vào 21 file mã nguồn; các file có thay đổi độc lập ở bản Reminders được hợp nhất thay vì ghi đè.
- Với `apps/training/views.py`, giữ thêm trường lọc/hiển thị `CourseCategory` của bản Reminders, đồng thời áp dụng phân quyền theo DFD.
- Với `apps/training/services.py`, giữ tham số `performed_by` và kiểm tra tài khoản nhân sự đang hoạt động của bản Reminders, đồng thời áp dụng kiểm soát quyền từ UI-REDESIGN.
- Với `apps/care/services.py`, giữ nguyên toàn bộ `send_due_notifications` của bản Reminders và hợp nhất thay đổi quyền Care.
- Với `apps/portal/tests.py` và `apps/training/tests.py`, giữ kiểm thử mới về phân loại khóa học/nhắc lịch hiện có và hợp nhất kiểm thử quyền.
- Chưa tự đổi quyền `/crm/facebook/` của Quản lý từ 403 sang 200; thay đổi đó mới là phương án đề xuất trong trao đổi, chưa được xác nhận là yêu cầu chốt.
