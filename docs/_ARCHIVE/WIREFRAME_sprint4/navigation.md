# Wireframe & Sơ đồ điều hướng – MVP

Mở `index.html` bằng trình duyệt để xem toàn bộ wireframe (low-fidelity, đen trắng). Sinh lại bằng
`python docs/WIREFRAME/_build_wireframes.py docs/WIREFRAME`.

Không có màn hình AI (UC-12) và Tái đăng ký (UC-10) vì ngoài phạm vi MVP. Báo cáo chỉ hiển thị tổng hợp trên màn hình.

## 1. Sơ đồ điều hướng

```mermaid
flowchart LR
    L[01 Đăng nhập] --> D[02 Dashboard theo vai trò]
    D -->|CSKH/ADMIN| LL[03 Danh sách Lead] --> LD[04 Chi tiết Lead]
    LD -->|Chuyển đổi UC-02| S360[06 Student 360°]
    D -->|Nhân sự| SL[05 Tra cứu học viên] --> S360
    S360 --> CT[14 Care Ticket]
    D -->|ADMIN| CC[07 Khóa học & Lớp] --> CD[08 Chi tiết lớp]
    CD -->|TA/GV| AT[09 Điểm danh]
    D -->|GV/TA| AS[10 Bài tập] --> RV[11 Chấm bài & lỗi phát âm]
    RV --> S360
    D -->|ADMIN| EC[13 Danh mục lỗi]
    D -->|ADMIN| RP[15 Báo cáo]
    D -->|STUDENT| SP[12 Cổng học viên]
    SP -->|Gửi hỗ trợ| CT
```

![Điều hướng](navigation.png)

## 2. Danh sách màn hình

| # | Màn hình | Vai trò | UC / FR | Thành phần chính | Thao tác |
|---|---|---|---|---|---|
| 01 | Đăng nhập | Tất cả | FR15 | Username, mật khẩu | Đăng nhập; báo lỗi khi sai/khóa |
| 02 | Dashboard | Tất cả | FR13, FR15 | Thẻ KPI theo vai trò | Nhấn thẻ → màn hình tương ứng |
| 03 | Danh sách Lead | CSKH, ADMIN | UC-01, FR01 | Bộ lọc trạng thái/nguồn/phụ trách, bảng Lead, form tạo Lead | Tạo, tìm, lọc; cảnh báo trùng SĐT/email |
| 04 | Chi tiết Lead | CSKH, ADMIN (GV nhập đánh giá đầu vào) | UC-01, UC-02, FR02, FR03 | Thông tin Lead, đánh giá đầu vào, nhật ký tư vấn, modal chuyển đổi | Cập nhật trạng thái, ghi tương tác, xác nhận học phí & chuyển đổi |
| 05 | Tra cứu học viên | ADMIN, CSKH, GV, TA | UC-03, FR04 | Ô tìm theo mã/tên/SĐT/email, bảng kết quả | Mở 360° |
| 06 | Student 360° | Nhân sự; HV (rút gọn) | UC-03, FR04 | 5 vùng: cá nhân, lớp học, bài tập & feedback, phát âm, chăm sóc | Sửa hồ sơ (có quyền), tạo ticket |
| 07 | Khóa học & Lớp | ADMIN (GV/TA/HV xem lớp của mình) | UC-04, FR05 | Bảng khóa học, bảng lớp, form tạo lớp | Tạo/sửa khóa, lớp |
| 08 | Chi tiết lớp | ADMIN, TA | UC-04 A2, BRULE02 | Phân công GV/TA, lịch buổi học, danh sách học viên | Phân công, thêm buổi, xếp lớp, kích hoạt lớp |
| 09 | Điểm danh | TA, GV được phân công | UC-04 A3 | Danh sách Enrollment của lớp, radio trạng thái | Lưu điểm danh |
| 10 | Bài tập | GV, TA | UC-05, FR06 | Bảng bài tập, form bài tập, tình trạng nộp | Lưu nháp; GV giao bài |
| 11 | Chấm bài & lỗi phát âm | GV (TA nháp) | UC-07, UC-08, FR08–FR10 | Hàng chờ bài nộp, link Drive, ô nhận xét, chọn mã lỗi, đổi trạng thái lỗi | Lưu nháp, công bố, xác nhận lỗi, đổi trạng thái |
| 12 | Cổng học viên | STUDENT | UC-06, UC-09, FR07 | Lớp/lịch, bài tập, form nộp link, feedback, tiến độ phát âm, gửi hỗ trợ | Nộp / nộp lại, gửi yêu cầu |
| 13 | Danh mục lỗi | ADMIN (GV xem) | UC-08 A3, BRULE06 | Nhóm lỗi, mã lỗi | Tạo, sửa, ngừng sử dụng (không xóa) |
| 14 | Care Ticket | CSKH, ADMIN, TA (lớp mình), HV (của mình) | UC-09, FR11 | Bộ lọc, bảng ticket, form tạo, nhật ký chăm sóc | Tạo, ghi tương tác, đóng ticket |
| 15 | Báo cáo | ADMIN | UC-11, FR13 | Bộ lọc thời gian, KPI, bảng đếm theo trạng thái | Lọc (không xuất file ở MVP) |

## 3. Đối chiếu với màn hình đã chạy được trong skeleton (Sprint 3)

| Wireframe | URL skeleton | Trạng thái |
|---|---|---|
| 01 | `/accounts/login/` | Chạy được |
| 02 | `/` | Chạy được (KPI theo vai trò) |
| 03 | `/crm/` | Danh sách chỉ đọc |
| 05, 06 | `/students/`, `/students/<id>/`, `/students/me/` | Tra cứu + 360° chỉ đọc |
| 07 | `/training/` | Danh sách chỉ đọc |
| 10 | `/learning/` | Danh sách chỉ đọc |
| 11 | `/feedback/` | Hàng chờ chỉ đọc |
| 13 | `/pronunciation/` | Danh sách chỉ đọc |
| 14 | `/care/` | Danh sách chỉ đọc |
| 15 | `/reports/` | Chạy được |
| 04, 08, 09, 12 (form) | — | Sprint 4 (hiện nhập qua Django Admin) |
