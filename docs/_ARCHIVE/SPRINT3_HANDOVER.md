# Báo cáo bàn giao Sprint 3 – Hệ thống CRM Phát Âm Hay

Ngày bàn giao: 02/11/2026 · Công nghệ: Python 3.13 · Django 5.2.18 (LTS) · SQLite · Bootstrap 5.3.3 · Git

## 1. Bảng nghiệm thu

| Checklist | File bàn giao | Trạng thái | Bằng chứng nghiệm thu |
|---|---|---|---|
| **ERD/Schema** | `docs/ERD/erd.md`, `erd.mmd`, `erd.png`, `erd.svg`, `data_dictionary.md`, `relationship_mapping.md`; `database/schema.sql`, `database/constraints.md` | **Completed** | 23 bảng, đủ PK/FK; cardinality & bắt buộc/không bắt buộc cho 42 quan hệ; 52 ràng buộc CHECK/UNIQUE/partial UNIQUE có tên; Data Dictionary tự sinh từ Models (`export_schema`) nên khớp code; Issue log 16 mục, 11 giả định, 9 open issue |
| **DFD – ERD** | `docs/TRACEABILITY/dfd_erd_mapping.md`, `requirement_traceability.md` | **Completed** | D1–D7 ↔ 20 thực thể nghiệp vụ + 3 bảng nền; 15 tiến trình con ↔ service; test `test_all_erd_tables_exist_with_expected_pk`, `test_out_of_scope_tables_not_created` |
| **System Architecture** | `docs/ARCHITECTURE/system_architecture.md` (+ `system_architecture.png`, `submit_sequence.png`), `module_mapping.md` | **Completed** | Sơ đồ kiến trúc, sequence, 10 Django app, bảng ánh xạ BRD/DFD → module, vị trí xử lý business rule, bảo mật |
| **Wireframe** | `docs/WIREFRAME/index.html` + 15 màn hình HTML, `wireframe.css`, `navigation.md` (+ `navigation.png`) | **Completed** | 15 màn hình MVP theo vai trò (không có AI/Renewal), sơ đồ điều hướng, mô tả chức năng từng màn hình |
| **Repository** | Toàn bộ thư mục `PHAT_AM_HAY_CRM/`, `README.md`, `requirements.txt`, `.gitignore`, `.env.example`, `.vscode/` | **Completed** | Git repo khởi tạo, commit đầu tiên; `db.sqlite3`, `.env`, `.venv` bị loại khỏi Git |
| **Database/Migration** | `apps/*/migrations/` (16 file), `db.sqlite3` | **Completed** | `migrate` OK; `showmigrations` 34/34 `[X]`; `makemigrations --check` → "No changes detected"; DDL thực tế trong `database/schema.sql`; USER_ROLE có PK ghép (user_id, role_id) |
| **Môi trường sẵn sàng** | `README.md` (mục 2), `.vscode/launch.json` | **Completed** | Cài mới trong venv sạch: `check` 0 issue; `test` 73/73 OK; `runserver` khởi động; `/` → 302 login, `/accounts/login/` 200, `/admin/login/` 200, admin đăng nhập 200; E2E 27 lượt truy cập theo 5 vai trò đúng kỳ vọng (22×200, 5×403) – `docs/EVIDENCE/` |

Phần **chưa** làm (đúng phạm vi Sprint 3 – không tự chuyển sang Sprint sau): form CRUD đầy đủ cho từng màn hình (hiện màn hình là danh sách chỉ đọc + nhập liệu qua Django Admin); xuất file báo cáo; triển khai hosting.

## 2. Bằng chứng (thư mục `docs/EVIDENCE/`)

- `command_log.txt` – kết quả `check`, `makemigrations --check`, `showmigrations`, `test -v 2` (73 test OK) chạy trên môi trường ảo cài mới.
- `e2e_log.txt` – server chạy thật, HTTP status theo vai trò.
- Ảnh chụp: Dashboard admin, Báo cáo, Django Admin, Hàng chờ chấm bài (GV), Student 360° (GV – đầy đủ), Student 360° (học viên – ẩn ghi chú GV).

## 3. Quyết định thiết kế chính

1. Tên kho theo DFD; ERD đồng bộ theo kho (D1–D7); USER/ROLE/USER_ROLE là dữ liệu nền.
2. ATTENDANCE dùng `enrollment_id`; học viên suy ra qua ENROLLMENT.student_id; tầng nghiệp vụ kiểm tra ENROLLMENT.class_id = SESSION.class_id (`training.services.validate_attendance`).
3. Không có LESSON, LEARNING_MATERIAL, AI, Renewal, PAYMENT.
4. `SUBMISSION.file_url` chỉ chứa link https Google Drive/Cloud (tên miền cấu hình được).
5. Học viên đăng nhập qua USER.student_id (1–0..1).
6. Giữ cả LEAD.converted_student_id và STUDENT.converted_from_lead_id (Issue I-01) – **cần nhóm xác nhận**.
7. BRULE05 "một bản ghi đang theo dõi / mã lỗi" thực thi bằng partial UNIQUE index.

## 4. Việc cần nhóm xác nhận trước Sprint 4

Xem `docs/ERD/erd.md` mục 5–6. Quan trọng nhất: **OI-02 điểm số trong Feedback** (UC-07 yêu cầu nhưng ERD chưa có), **OI-03 nguồn Care Ticket** (AC-UC09-04), **I-01 hai chiều Lead–Student**, các tập trạng thái A-01…A-08.

## 5. Đề xuất Sprint 4

Form CRUD theo wireframe 03, 04, 08, 09, 10, 11, 12, 14 dùng lại các service đã có test; bổ sung migration cho các Open Issue được duyệt; cấu hình hosting miễn phí + subdomain.
