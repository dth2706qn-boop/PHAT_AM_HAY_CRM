# Báo cáo kết quả kiểm thử – đợt đồng bộ 11/2026

Mọi kết quả dưới đây là **kết quả chạy thật** trong môi trường phát triển, bằng chứng nằm ở `docs/EVIDENCE/2026-11_dong_bo/`.

**Môi trường:** Linux, Python 3.13, Django 5.2 (LTS), SQLite; E2E: Playwright + Chromium; DB tạo mới từ migration + `seed_demo`.

## 1. Kiểm tra cấu hình & dữ liệu

| Bước | Lệnh | Kết quả | Bằng chứng |
|---|---|---|---|
| Cấu hình | `python manage.py check` | `System check identified no issues` | `command_log.txt` |
| Models ↔ migration | `makemigrations --check --dry-run` | `No changes detected` | `command_log.txt` |
| Tạo DB | `migrate` (DB trống) | Thành công, seed 5 Group | `command_log.txt` |
| Dữ liệu demo | `seed_demo` chạy 2 lần | Lần 1 tạo dữ liệu; lần 2 “đã tồn tại – bỏ qua” (idempotent); không lỗi ràng buộc | `command_log.txt` |
| Phủ 24 bảng | Đếm số dòng từng bảng | 24/24 bảng có dữ liệu | `command_log.txt` |
| Cấu trúc so với ERD | Đối chiếu tên bảng/cột với `ERD.docx` | 24 bảng, 212 thuộc tính khớp; không có bảng thừa | test `SchemaTests` |
| Tài liệu DB | `export_schema` chạy lại | Không thay đổi so với tài liệu đã nộp | — |

## 2. Kiểm thử tự động (`python manage.py test`): **71/71 đạt**

| Nhóm chức năng | Số test | Nội dung chính | Kết quả |
|---|---|---|---|
| Cấu trúc DB, tài khoản, nhân sự (`accounts`) | 8 | Đúng 24 bảng/PK; không còn ROLE/USER_ROLE; trường người thực hiện → STAFF, MESSAGE.sender → auth_user; Group đã seed; 1 tài khoản ↔ 1 STAFF; 1 học viên ↔ 1 tài khoản; khóa tài khoản không đổi staff_status | Đạt |
| Lead & Facebook (`crm`) | 15 | Chuẩn hóa SĐT, phát hiện trùng; NEW→CONSULTING; cấm đặt REGISTERED thủ công; REGISTERED cần xác nhận thanh toán; chuyển đổi tạo Student + Enrollment PAID/WAITLISTED, rollback khi lỗi; liên kết học viên sẵn có; GV chỉ nhập đánh giá; 1 Lead → 1 Student; webhook verify, chữ ký sai bị 403, idempotent, bỏ echo; CHECK Lead/Student; Lead mới cần SĐT; hội thoại phải cùng học viên | Đạt |
| Học viên 360°, báo cáo (`students`) | 4 | CSKH xem 360°; GV chỉ xem học viên lớp được phân công; chặn tạo trùng SĐT; báo cáo Quản lý có số liệu thật | Đạt |
| Đăng ký, lớp, phân công, điểm danh (`training`) | 14 | PENDING/UNPAID không xác nhận được; thanh toán và đăng ký tách biệt; GV không tạo đăng ký; giữ chỗ → mở lớp → ACTIVE; CSKH không mở lớp; lớp đầy từ chối; khóa học phải khớp lớp; 1 ACTIVE/học viên (service + DB); kết thúc lớp → COMPLETED; vai trò phân công khớp loại nhân sự; không phân công trùng; điểm danh 1 lần/buổi, đúng lớp, đúng người được phân công; giờ/số buổi/ngày buổi học hợp lệ | Đạt |
| Bài tập, bài nộp (`learning`) | 6 | Chỉ GV được phân công tạo; giao bài tạo recipient cho mỗi HV ACTIVE; chỉ nộp bài của mình, kiểm tra tên miền link, phải có nội dung; giới hạn lần nộp, 1 bài is_final (service + DB); không cho nộp lại khi tắt; nộp muộn = LATE | Đạt |
| Feedback (`feedback`) | 5 | TA soạn → gửi duyệt, không tự duyệt; GV duyệt → bài nộp REVIEWED; đã duyệt không ghi đè; từ chối → sửa; bài nộp phải đúng đăng ký; CSKH không tạo feedback; cổng HV chỉ hiện feedback APPROVED | Đạt |
| Phát âm (`pronunciation`) | 5 | Danh mục chỉ Quản lý, mã viết hoa; không trùng lỗi đang mở + lịch sử NULL→NEW; NEW→IMPROVING→IMPROVED (không nhảy cóc); TA/CSKH không ghi nhận lỗi; DB từ chối chuyển trạng thái sai | Đạt |
| Chăm sóc (`care`) | 9 | HV chỉ tạo ticket cho mình; học tập → TA của lớp, dịch vụ → CSKH; TA không tự phân công; RESOLVED bắt buộc ghi kết quả, CLOSED không mở lại; lịch sử đủ; loại hoạt động theo vai trò; chỉ người tham gia xem/gửi tin; TA không mở hội thoại dịch vụ; hội thoại đóng/kênh Facebook không gửi tin trong CRM; ticket–hội thoại–hoạt động cùng học viên | Đạt |
| Phân quyền giao diện (`portal`) | 5 | 8 trang cổng HV render bằng `portal.css`; HV bị chặn khỏi giao diện quản lý; nhân sự bị chặn khỏi cổng HV; ma trận quyền 4 vai trò nhân sự; khách chưa đăng nhập về trang login | Đạt |

Chi tiết từng test: `command_log.txt` (chạy `-v2`).

## 3. Kiểm thử E2E qua trình duyệt (Playwright/Chromium, server thật + dữ liệu demo)

### 3.1 Trang theo vai trò & responsive – `tools/e2e/check_pages.py`

| Hạng mục | Kết quả |
|---|---|
| 5 vai trò đăng nhập, chuyển đúng trang (nhân sự → `/dashboard/`, học viên → `/hoc-vien/`) | Đạt |
| 41 trang danh sách theo quyền trả về 200, không lỗi JavaScript, không tràn ngang | Đạt |
| 9 truy cập trái quyền bị chặn (403 hoặc chuyển hướng) | Đạt 9/9 |
| Trang chủ mỗi vai trò ở desktop 1440 / tablet 820 / mobile 390: không tràn ngang | Đạt 15/15 |
| Tổng số kiểm tra | 70, lỗi 0 |

Bằng chứng: `e2e_pages.log`, `e2e_pages_results.json`, `screenshots/demo_<vai trò>_<thiết bị>.png`.

### 3.2 Luồng nghiệp vụ liên vai trò – `tools/e2e/business_flow.py`: **9/9 đạt**

1. Học viên dán link ngoài danh sách tên miền → bị từ chối, không lưu.
2. Học viên nộp link Google Drive → tạo SUBMISSION `is_final`.
3. Học viên gửi yêu cầu hỗ trợ → CARE_TICKET `NEW`.
4. CSKH tạo Lead mới → `NEW`.
5. CSKH nhập SĐT trùng khác định dạng (+84…) → bị phát hiện, không tạo.
6. Trợ giảng soạn feedback, gửi duyệt → `PENDING_REVIEW`.
7. Trợ giảng không có nút duyệt.
8. Giáo viên duyệt → Feedback `APPROVED`, bài nộp `REVIEWED`.
9. Học viên thấy feedback đã duyệt trong cổng.

Bằng chứng: `e2e_business_flow.log`, `screenshots/flow_*.png`. Nhật ký server trong suốt E2E: 0 lỗi 500 (`server_access.log`).

### 3.3 Ảnh màn hình toàn bộ giao diện – `tools/e2e/capture_screens.py`
37 màn hình (27 quản lý + 10 cổng học viên) đều trả về 200; ảnh tại `docs/UI/screens/`.

## 4. Lỗi phát hiện và đã sửa trong đợt kiểm thử

| Lỗi | Sửa |
|---|---|
| `seed_demo` báo vi phạm DB-08 do đối tượng Enrollment cũ trong bộ nhớ sau khi mở lớp | Nạp lại đối tượng sau `place_in_class`/`open_class` |
| Cảnh báo phân trang `UnorderedObjectListWarning` ở danh sách Lớp và Bài tập | Thêm thứ tự sắp xếp mặc định |
| Tổng quan Quản lý/CSKH không hiện buổi học sắp tới | Quản lý/CSKH xem toàn trung tâm; GV/TA xem lớp được phân công |
| Tạo/liên kết hồ sơ học viên nằm ở tiến trình 1.4 (lệch sơ đồ DFD: chỉ 2.0 ghi D2) | Tách sang `training.admit_converted_lead` (2.2), vẫn cùng transaction |

## 5. Lỗi còn tồn tại / vấn đề chưa giải quyết

- **Không có lỗi đã biết** trong phạm vi đã kiểm thử.
- Chưa kiểm thử: webhook với Facebook thật (cần HTTPS công khai + ứng dụng Meta), trình duyệt Safari/Firefox và thiết bị thật, tải đồng thời nhiều người dùng (SQLite không khóa theo dòng – nên dùng PostgreSQL khi vận hành thật).
- Các giả định nghiệp vụ cần chủ dự án xác nhận: `docs/CHANGE_REPORT.md` mục 6 (X1–X9).

## 6. Cách chạy lại

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test                     # 71 test
# E2E (cần: pip install playwright && playwright install chromium)
rm db.sqlite3 && python manage.py migrate && python manage.py seed_demo
python manage.py runserver 127.0.0.1:8765  # cửa sổ terminal khác
python tools/e2e/capture_screens.py       # chạy trên dữ liệu demo mới
python tools/e2e/check_pages.py
python tools/e2e/business_flow.py         # làm thay đổi dữ liệu demo – chạy sau cùng
```
