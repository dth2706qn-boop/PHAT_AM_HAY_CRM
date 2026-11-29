# BÁO CÁO KIỂM THỬ – PHIÊN BẢN 18/11/2026

## Môi trường

- Django 5.2.19
- SQLite
- Kiểm thử trên mã nguồn đã áp dụng migration `training.0004` và `learning.0003`.

## Kết quả test tập trung

| App / nhóm | Test | Kết quả |
|---|---:|---|
| Training – Enrollment | 9 | PASS |
| Training – StaffAndAttendance | 7 | PASS |
| Training – CourseCategoryForm | 2 | PASS |
| Training – CourseAccess | 3 | PASS |
| Training – CourseLesson | 5 | PASS |
| Training – StaffAndAttendance | 7 | PASS |
| Learning | 11 | PASS |
| Portal | 12 | PASS |
| **Tổng** | **49** | **49 PASS** |

## Các trường hợp mới được kiểm thử

- Lesson có thứ tự duy nhất trong từng Course; các Course khác nhau có thể cùng có bài số 1.
- Quản lý được mở form thêm Lesson; Giáo viên không có quyền quản trị Lesson.
- Course detail hiển thị Lesson.
- Session chỉ liên kết Lesson cùng Course với Class; chặn Lesson của Course khác.
- Assignment liên kết Lesson cùng Course với Class; chặn liên kết sai Course.
- Giáo viên chỉ nhìn thấy các Lesson thuộc những khóa học có lớp được phân công.
- Assignment giữ riêng yêu cầu ngắn, hướng dẫn, sản phẩm cần nộp và tiêu chí đánh giá.
- Học viên xem được chương trình bài học của khóa học.
- Học viên xem được sản phẩm cần nộp và tiêu chí đánh giá trong chi tiết bài tập.

## Kiểm tra bổ sung

- `python manage.py check`: PASS.
- `python manage.py makemigrations --check --dry-run`: PASS – không có thay đổi model chưa có migration.
- `python manage.py migrate --noinput`: PASS.
- SQLite `PRAGMA integrity_check`: `ok`.
- SQLite `PRAGMA foreign_key_check`: không có vi phạm.
- Số bản ghi nghiệp vụ được đối chiếu trước/sau migration: không thay đổi ở các bảng hiện hữu; bảng Lesson mới không có dữ liệu mẫu.

## Giới hạn

Đây là kiểm thử tự động trên các app bị ảnh hưởng trực tiếp. Chưa chạy E2E qua Facebook Page thật và chưa kiểm thử trực quan trên trình duyệt production.

## Kiểm tra giao diện sau phản hồi

- Trang chi tiết Lesson render đúng và tách mục tiêu, nội dung, chuẩn bị thành các phần riêng.
- Form Assignment render các bước soạn bài, lựa chọn lớp/bài học, phần xem trước.
- Trang chi tiết Assignment nhân sự render yêu cầu, hướng dẫn, sản phẩm, tiêu chí và bảng theo dõi người nhận.
- Trang chi tiết Assignment học viên render phần hướng dẫn, khu vực nộp và lịch sử nộp.
- Không phát sinh migration mới trong đợt UI: `makemigrations --check --dry-run` báo không có thay đổi.

Các kiểm thử Training được chạy theo từng nhóm lớp test do lần chạy gom toàn app bị kéo dài; từng nhóm đều hoàn tất và PASS.
