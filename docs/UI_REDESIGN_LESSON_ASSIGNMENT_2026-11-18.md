# GHI NHẬN THIẾT KẾ LẠI GIAO DIỆN BÀI HỌC VÀ BÀI TẬP – 18/11/2026

## 1. Lý do chỉnh sửa

Bản giao diện trước đã có model `Lesson` và các trường mô tả bài tập, nhưng phần hiển thị còn giống bảng CRUD/form dữ liệu: nội dung bài học bị dồn trong bảng, giáo viên phải đọc một form dài, và trạng thái giao bài chưa được giải thích theo quy trình. Đợt này tập trung sửa cách trình bày và điều hướng, không tạo thêm model hoặc migration.

## 2. Giao diện chương trình bài học theo khóa học

### `templates/training/course_detail.html`
- Chuyển danh sách bài học từ bảng nhiều cột sang danh sách theo thứ tự bài 01, 02, 03...
- Mỗi dòng bài học chỉ hiển thị tên, mục tiêu/nội dung tóm tắt, thời lượng và trạng thái.
- Có thao tác riêng để mở chi tiết bài học; Quản lý mới thấy thao tác thêm/sửa.
- Tách thông tin khóa học, chương trình bài học, các lớp triển khai và mô tả khóa học thành các khu vực rõ ràng.

### `templates/training/lesson_detail.html` (mới)
- Tạo trang chi tiết riêng cho một Lesson.
- Tách riêng mục tiêu, nội dung giảng dạy, chuẩn bị trước buổi học và tài liệu học tập.
- Hiển thị các Session đã sử dụng bài học và các Assignment được gắn với bài học.
- Giáo viên/Trợ giảng có thể xem; Quản lý có quyền chỉnh sửa.

### `templates/training/lesson_form.html` (mới)
- Thay form CRUD dàn trường bằng form chia 4 nhóm: nhận diện bài học; mục tiêu; nội dung giảng dạy; tài liệu/thời lượng.
- Có mô tả ngắn dưới các trường để phân biệt mục tiêu, nội dung và chuẩn bị.
- Điều hướng quay lại đúng khóa học hoặc trang chi tiết bài học.

### Điều hướng
- `apps/training/urls.py`: thêm URL `training:lesson_detail`.
- `apps/training/views.py`: thêm view chi tiết Lesson; form tạo/sửa Lesson dùng template riêng và sau khi lưu chuyển về trang chi tiết bài học.
- `templates/training/class_detail.html`: tên bài học gắn với Session trở thành liên kết mở chi tiết Lesson.

## 3. Giao diện soạn và giao bài tập cho Giáo viên

### `templates/learning/assignment_form.html` (mới)
Thay form liên tục bằng quy trình 5 bước:
1. Phạm vi giao bài: chọn lớp và bài học thuộc khóa học của lớp.
2. Thông tin hiển thị: tên bài tập và yêu cầu ngắn gọn.
3. Hướng dẫn học viên: hướng dẫn chi tiết và tài liệu mẫu.
4. Kết quả cần nộp: sản phẩm đầu ra và tiêu chí đánh giá.
5. Thời hạn/số lần nộp và bản xem trước nội dung học viên sẽ thấy.

Form chỉ lưu bài tập ở trạng thái Nháp. Việc phát hành bài tập vẫn là thao tác riêng trên trang chi tiết; khi giáo viên xác nhận giao bài, service hiện có tạo lượt nhận bài cho học viên đang theo học trong lớp. Không thay đổi business rule giao bài.

### `templates/learning/assignment_detail.html`
- Tách phần mô tả nhiệm vụ, hướng dẫn, sản phẩm cần nộp và tiêu chí đánh giá.
- Đưa trạng thái, lớp, bài học và hạn nộp lên phần đầu trang.
- Có các chỉ số người nhận, đã nộp, chưa nộp.
- Phân biệt rõ hành động của bản Nháp (sửa/giao/hủy) và bài đã giao (bổ sung người nhận/đóng nhận bài).
- Bảng người nhận có số lần nộp, trạng thái và đường dẫn xem/chấm bài.

### `apps/learning/views.py`
- Form chỉ đưa các lớp mà giáo viên được phân công vào lựa chọn.
- Danh sách bài học được lọc theo khóa học của lớp đã chọn; vẫn kiểm tra quan hệ khóa học ở form và model/service.
- Bổ sung số học viên đã nộp/chưa nộp cho trang theo dõi.

## 4. Giao diện bài tập cho Học viên

### `templates/portal/assignment_detail.html`
- Sắp xếp thành nhiệm vụ, hướng dẫn, kết quả cần nộp, tiêu chí đánh giá, khu vực nộp bài và lịch sử nộp.
- Tách metadata lớp/khóa học/bài học/hạn nộp khỏi nội dung hướng dẫn.
- Học viên thấy rõ nhập link file ghi âm/video và/hoặc nội dung bài làm.
- Giữ nguyên quy tắc chỉ nộp bài cho lượt nhận bài của chính học viên, điều kiện trạng thái bài tập, số lần nộp và lịch sử các lần nộp.

## 5. File đã thay đổi trong đợt thiết kế lại UI

- `apps/training/views.py`
- `apps/training/urls.py`
- `apps/training/tests.py`
- `apps/learning/views.py`
- `apps/learning/tests.py`
- `templates/training/course_detail.html`
- `templates/training/class_detail.html`
- `templates/learning/assignment_detail.html`
- `templates/portal/assignment_detail.html`

## 6. File giao diện mới

- `templates/training/lesson_detail.html`
- `templates/training/lesson_form.html`
- `templates/learning/assignment_form.html`

## 7. Kiểm tra

- `python manage.py check`: PASS.
- `python manage.py makemigrations --check --dry-run`: PASS; đợt thiết kế UI không phát sinh thay đổi model/migration.
- Training: 26 test PASS (các nhóm test được chạy riêng).
- Learning: 11 test PASS.
- Portal: 12 test PASS.
- Tổng cộng 49 test thuộc ba phân hệ liên quan đều PASS.

Chưa xác nhận trực quan trên mọi trình duyệt/kích thước màn hình. Kiểm thử tự động đã render các trang chi tiết Lesson, form Assignment, chi tiết Assignment nhân sự và chi tiết Assignment học viên thông qua Django test client.
