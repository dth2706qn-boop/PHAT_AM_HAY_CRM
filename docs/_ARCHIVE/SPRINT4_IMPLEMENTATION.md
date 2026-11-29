# Nhật ký phát triển Sprint 4 – Phát Âm Hay CRM

Phiên bản này phát triển tiếp từ mã nguồn Sprint 3. Không thay đổi 23 bảng nghiệp vụ/nền tảng trong ERD và không tạo migration mới.

## 1. Chức năng đã bổ sung trong mã nguồn

| Phân hệ | Chức năng được bổ sung |
|---|---|
| D1 – Lead | Tạo/cập nhật Lead; cảnh báo trùng số điện thoại/email; xem chi tiết; ghi nhật ký tư vấn; chuyển đổi Lead đã xác nhận đăng ký và thanh toán thành Student + Enrollment qua service có sẵn |
| D2 – Student 360° | Tạo/cập nhật hồ sơ học viên; tra cứu; xem tổng hợp Student 360°; liên kết lối tắt tới bài tập và yêu cầu chăm sóc |
| D3 – Đào tạo | Danh mục khóa học; tạo khóa học/lớp; chi tiết lớp; phân công GV/TA; xếp Enrollment chờ lớp; tạo buổi học; kích hoạt lớp theo điều kiện; điểm danh theo Enrollment |
| D4 – Bài tập | Tạo/chỉnh sửa bài tập nháp; giáo viên xác nhận giao bài; học viên gửi link Google Drive/Cloud; lưu từng lần nộp và suy ra tình trạng trễ hạn; xem lịch sử bài nộp |
| D5 – Feedback | Hàng chờ chấm; mở link bài nộp; lưu nháp; giáo viên phụ trách xác nhận và công bố Feedback |
| D6 – Phát âm | Tạo/chỉnh sửa/ngừng mã lỗi; giáo viên phụ trách ghi nhận lỗi; cập nhật NEW → IMPROVING → IMPROVED và lưu lịch sử |
| D7 – Chăm sóc | Học viên tạo yêu cầu cho chính mình; CSKH tạo ticket; xem chi tiết; ghi nhật ký; đóng ticket sau khi có tương tác xử lý |

## 2. Các quy tắc được giữ nguyên

- Không thay đổi cấu trúc ERD hoặc tạo thêm bảng chỉ để phục vụ giao diện.
- Lead chỉ chuyển đổi qua service khi đã ở trạng thái xác nhận đăng ký và có xác nhận học phí.
- Một Enrollment chỉ được xếp vào lớp cùng khóa học và không chồng lấn lịch học theo service hiện hữu.
- Lớp chỉ được kích hoạt khi có giáo viên và lịch buổi học.
- Chỉ giáo viên phụ trách được xác nhận giao bài và công bố Feedback; trợ giảng có thể soạn nháp/ghi nhận theo quyền nghiệp vụ.
- Học viên chỉ xem hồ sơ, nộp bài và gửi yêu cầu chăm sóc thuộc chính mình.
- Bài nộp chỉ lưu URL HTTPS thuộc danh sách domain cấu hình; không tải tệp âm thanh/video lên máy chủ Django.
- Lỗi phát âm do giáo viên xác nhận; trạng thái chỉ chuyển NEW → IMPROVING → IMPROVED.

## 3. Chủ động không triển khai trong MVP

- AI phân tích/chấm phát âm.
- LESSON và LEARNING_MATERIAL.
- Tái đăng ký/Renewal.
- PAYMENT như một phân hệ độc lập.
- Màn hình báo cáo độc lập và xuất báo cáo.
- Điểm số Feedback: OI-02 vẫn cần nhóm xác nhận vì ERD hiện tại chưa có trường điểm.

## 4. Giới hạn tích hợp bên ngoài

Chức năng nộp bài hiện lưu URL Google Drive/Cloud và kiểm tra HTTPS + domain được cấu hình. Chưa tích hợp Google Drive API để tải tệp trực tiếp, xác thực quyền chia sẻ hoặc tự tạo thư mục. Việc này cần OAuth/client credentials và cấu hình ứng dụng Google của chủ dự án.

## 5. Kiểm tra trước khi demo

Trong môi trường có thể cài dependencies, chạy:

```bash
python -m pip install -r requirements.txt
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate
python manage.py test
python manage.py seed_demo
python manage.py runserver
```

Các luồng cần kiểm thử thủ công:

1. CSKH tạo Lead → ghi tương tác → chuyển Lead sang Đã xác nhận đăng ký → chuyển đổi với xác nhận học phí.
2. CSKH tạo lớp → phân công GV → thêm buổi học → Admin kích hoạt → xếp học viên → điểm danh.
3. GV tạo bài tập nháp → GV giao bài → HV nộp link → GV lưu nháp Feedback → GV công bố.
4. GV ghi nhận lỗi phát âm → cập nhật trạng thái đúng trình tự.
5. HV gửi Care Ticket → CSKH ghi tương tác → đóng ticket.
6. Thử truy cập chéo hồ sơ học viên, bài nộp và ticket để xác nhận RBAC.

> Lưu ý nghiệm thu: môi trường chỉnh sửa mã nguồn trong phiên này không có kết nối Internet để cài Django từ requirements.txt, vì vậy chưa thể chạy `manage.py check` hoặc toàn bộ 73 test. Python compile/AST đã kiểm tra cú pháp nguồn, nhưng đây không thay thế kiểm thử runtime Django. Cần chạy bộ lệnh ở trên trong VS Code trên máy dự án trước khi coi là nghiệm thu cuối cùng.
