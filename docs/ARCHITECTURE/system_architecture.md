# Kiến trúc hệ thống – Phát Âm Hay CRM (Django MVT)

> Cập nhật sau đợt đồng bộ DFD → ERD → DB → Backend → Frontend → Test (11/2026).

## 1. Sơ đồ tổng thể

```mermaid
flowchart TB
    subgraph Client["Trình duyệt (desktop / tablet / mobile)"]
        STAFFUI["Giao diện Quản lý<br/>base.html + app.css"]
        PORTAL["Cổng Học viên<br/>portal/base.html + portal.css"]
    end
    FB[["Facebook Page Messenger<br/>(EE-06)"]]
    subgraph Host["Máy chủ Django 5.2"]
        URL["config/urls.py"] --> MW["Middleware: Session · CSRF · Auth · Clickjacking"]
        MW --> V["Views (apps/*/views.py, apps/portal)"]
        V --> RB["RBAC – apps/core/rbac.py<br/>Group + STAFF + CLASS_STAFF"]
        V --> SV["Services – quy tắc nghiệp vụ<br/>transaction.atomic"]
        SV --> M["Models + CHECK/UNIQUE<br/>24 bảng ERD"]
        WH["Webhook /crm/facebook/webhook/<br/>xác thực chữ ký HMAC"] --> SV
        ADM["Django Admin"] --> M
    end
    DB[("SQLite (dev) – PostgreSQL khi triển khai thật")]
    GD[["Google Drive / Cloud<br/>tệp ghi âm, video"]]
    STAFFUI --> URL
    PORTAL --> URL
    FB -- "POST tin nhắn đến (inbound)" --> WH
    M --> DB
    PORTAL -. "dán link file_url" .-> GD
    SV -. "chỉ lưu URL, kiểm tra tên miền cho phép" .-> GD
```

## 2. Thành phần

| Lớp | Thành phần | Ghi chú |
|---|---|---|
| Giao diện Quản lý | `templates/base.html`, `static/css/app.css`, các template theo app | Giữ phong cách hiện có; menu theo vai trò (context processor `apps.core.context_processors.user_roles`) |
| Cổng Học viên | app `apps.portal`, `templates/portal/*`, `static/css/portal.css` | Phong cách theo giao diện mẫu; chỉ chức năng học viên; URL `/hoc-vien/` |
| Thư viện template | `apps/core/templatetags/pah_tags.py` (builtin) | `badge`, `status_badge`, `chip`, `vnd`, `get_item` |
| Xác thực | `django.contrib.auth.User` mặc định | Không dùng custom user. `is_active` = khóa/mở tài khoản, tách khỏi `STAFF.staff_status` (DB-30) |
| Phân quyền | Django Group `ADMIN`, `CSKH`, `TEACHER`, `TA`, `STUDENT` (migration `accounts.0002_seed_groups`) + `apps/core/rbac.py` | `role_required`, `RoleRequiredMixin`, `require_staff`; phạm vi lớp qua `CLASS_STAFF` ACTIVE |
| Hồ sơ nhân sự | `STAFF` (OneToOne → User) | Mọi trường người thực hiện/phụ trách/duyệt → `STAFF.staff_id` |
| Nghiệp vụ | `apps/*/services.py`, `apps/students/selectors.py` | Mọi thao tác ghi qua service, bọc `transaction.atomic` |
| Dữ liệu | `apps/*/models.py` + migrations `0001` làm lại từ đầu | `db_table`/`db_column` khớp ERD; CHECK cho mọi trạng thái; UNIQUE có điều kiện |
| Facebook | `crm.services.verify_signature / ingest_webhook_payload` | Chỉ nhận vào; idempotent theo `external_message_id`; bỏ tin echo |
| Lệnh quản trị | `seed_demo` (idempotent), `export_schema` (sinh tài liệu DB) | |
| Kiểm thử | `apps/*/tests.py` (69 test), `tools/e2e/*.py` (Playwright) | |

## 3. Nguyên tắc

1. CRM, không phải LMS: không lưu bài giảng/tài liệu; tệp bài nộp nằm ở Google Drive/Cloud, hệ thống chỉ lưu link.
2. Không thanh toán trực tuyến, không chấm điểm tự động, không AI ở phiên bản này.
3. Lead chỉ chuyển đổi sau khi xác nhận đăng ký + thanh toán (DB-02, DB-03).
4. Facebook chỉ tiếp nhận một chiều; CSKH trả lời trên Facebook.
5. Trạng thái tách biệt, không gộp: Lead ≠ Enrollment; đăng ký ≠ thanh toán; lớp ≠ học viên trong lớp; Feedback ≠ cải thiện phát âm; `staff_status` ≠ `is_active`.
