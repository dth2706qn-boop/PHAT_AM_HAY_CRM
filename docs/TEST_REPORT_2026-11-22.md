# Báo cáo kiểm thử – Phát Âm Hay CRM (22/11/2026)

Môi trường: Linux, Python 3.13, Django 5.2.19, SQLite. Database: `db.sqlite3` của ZIP gốc → `migrate` → `seed_demo` ×2. Bằng chứng nằm trong `docs/EVIDENCE/` và `docs/UI/screens/`.

Ký hiệu: ✅ Đã kiểm thử thành công · ⚠️ Đã kiểm thử nhưng còn hạn chế · ⏳ Chưa thể kiểm thử do thiếu cấu hình bên ngoài.

| Hạng mục | Kết quả | Bằng chứng |
|---|---|---|
| Django check | ✅ `System check identified no issues (0 silenced)` | `EVIDENCE/command_log_2026-11-21.txt`, `test_log_2026-11-22.txt` |
| Migration | ✅ `showmigrations` toàn bộ `[X]`; `makemigrations --check` = No changes; rollback từng migration mới rồi áp dụng lại thành công trên bản sao DB | `command_log_2026-11-21.txt`, `migration_rollback_2026-11-22.txt` |
| Bộ test tự động | ✅ **136/136 test đạt** (ban đầu 110 test: 5 fail + 2 error) | `test_log_2026-11-22.txt` |
| URL | ✅ 77 URL pattern × 7 vai trò (Admin, CSKH, GV, GV không phân công, TA, Học viên, khách): **0 lỗi 5xx**; 404 với ID không tồn tại; khách → trang đăng nhập | `url_audit_2026-11-21.txt` (`tools/e2e/url_audit.py`) |
| Phân quyền | ✅ Truy cập URL trực tiếp, ID của người khác, POST trực tiếp, file đính kèm, nhân sự INACTIVE, GV không được giao: đều bị chặn (403/404/đăng nhập bị từ chối). Phát hiện & đã sửa 2 lỗ hổng GET (sửa bài tập, nhận xét tổng quan lớp không phụ trách) | phần cuối `url_audit_2026-11-21.txt`; test `test_only_assigned_teacher…`, `test_reassign…`, `test_assigned_teacher_can_add_session…` |
| Form | ✅ Form 2 cột, textarea toàn chiều ngang; form Lead, buổi học, bài tập, đánh giá đầu vào, Ticket (có hạn xử lý) được POST thật trong test kịch bản | `UI/screens/15_session_form_desktop.png`, `21_form_lead_create_desktop.png`; `apps/core/tests_scenarios.py` |
| Bảng và phân trang | ✅ 10 dòng mặc định, ID tăng dần, sắp xếp tăng/giảm ở QuerySet, giữ bộ lọc khi chuyển trang; đo tự động 26 trang × 2 kích thước: tràn ngang 0px, 0 ô bị cắt, 0 badge tràn | `UI/screens/layout_check.txt`, `11_enrollment_list_*.png`; test `ListSortingPaginationTests` |
| Facebook nhận tin | ⚠️ Kiểm thử bằng payload webhook có chữ ký HMAC thật: lưu tin, nhiều tin liên tiếp không trùng, ảnh đính kèm, Meta gửi lại không lưu trùng, kế thừa Lead theo PSID, echo, delivery/read. **Chưa thử với Fanpage thật** | `FacebookIntegrationTests`, `test_B_facebook_receive_and_reply` |
| Facebook gửi tin | ⏳ Đã kiểm thử logic với Graph API giả lập (thành công có message_id; lỗi 190 → “Gửi thất bại”; ngoài 24 giờ → không gọi API; thiếu token → báo chưa cấu hình; hội thoại DEMO không gửi). **Gửi thật cần token/App Review** – làm theo `FACEBOOK_META_SETUP_GUIDE.md` mục 9 | `test_send_reply_success…`, `test_failed_api_is_not_marked_sent`, `test_outside_24h…`, `test_missing_token…` |
| Đánh giá đầu vào | ✅ Kịch bản A qua giao diện: CSKH tạo Lead → tư vấn → gửi yêu cầu có file ghi âm → GV tiếp nhận, nghe file, gửi kết quả → CSKH thấy kết quả & khóa đề xuất; khóa kết quả sau khi gửi, Quản lý mở lại có lưu lịch sử; tệp sai định dạng bị từ chối | `test_A_consulting_and_placement_assessment`, `PlacementAssessmentTests`; `UI/screens/04_*.png` |
| Quản lý lớp | ✅ Kịch bản C: Quản lý tạo lớp, phân công; GV tạo buổi có link riêng; xếp 5 học viên, mở lớp; bài tập gắn đúng buổi; bài tập sai lớp bị từ chối | `test_C_class_session_assignment_grading`, `SessionAndAssignmentTests`; `14_class_detail_teacher_desktop.png` |
| Nộp và chấm bài | ✅ Học viên thấy link phòng đúng buổi, video Shadowing, nộp bài; GV chấm điểm 8,5 + nhận xét; học viên thấy điểm, “Đúng hạn”; trạng thái chưa nộp/quá hạn/trễ hạn/chờ chấm/đã chấm tính từ dữ liệu thật | `test_C…`, `test_submission_state…`; `23_portal_class_sessions_*.png`, `24_portal_assignment_shadowing_desktop.png`, `20_grading_desktop.png` |
| Care | ✅ Kịch bản D: học viên nhắn → CSKH thấy “1 tin mới”, trả lời → tạo Ticket có hạn xử lý → phân công → giải quyết → đóng, lịch sử đầy đủ | `test_D_care_conversation_to_closed_ticket`, `care.tests` |
| Seed demo | ✅ Chạy 3 lần trên DB mới và 2 lần trên DB gốc: số bản ghi mọi bảng **không đổi** giữa các lần; khóa ngoại hợp lệ (migrate/insert qua service, SQLite bật FK) | `command_log_2026-11-21.txt` |

## Hạn chế đã biết

- Môi trường kiểm thử không có Internet: ảnh khóa học (phatamhay.com) và video YouTube chỉ kiểm tra được phần **ảnh/khung dự phòng**; cần mở trên máy có mạng để xác nhận hiển thị ảnh thật.
- Kiểm thử giao diện tự động đo tràn ngang/ô bị cắt bằng trình duyệt Chrome headless ở 1440px và 390px; chưa thử trên Safari/Firefox.
- Không chạy kiểm thử tải/hiệu năng.

## Cách tự chạy lại

```bash
python manage.py check
python manage.py showmigrations
python manage.py migrate
python manage.py test
python manage.py seed_demo
python manage.py seed_demo
cp db.sqlite3 /tmp/audit.sqlite3 && DJANGO_SQLITE_NAME=/tmp/audit.sqlite3 python tools/e2e/url_audit.py
# Ảnh màn hình: chạy runserver 127.0.0.1:8765 rồi python tools/e2e/capture_screens.py (cần playwright)
```
