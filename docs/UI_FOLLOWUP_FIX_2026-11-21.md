# Báo cáo chỉnh sửa giao diện lần tiếp theo – 21/11/2026

## Phạm vi

Sửa tiếp trên mã nguồn của bản `PHAT_AM_HAY_CRM_UI_UNIFIED_FIX_2026-11-21.zip`, giữ nguyên cấu trúc ứng dụng, model, trường dữ liệu và quy tắc nghiệp vụ.

## Các thay đổi

1. **Form dùng chung**
   - Giảm khoảng cách dọc giữa các trường.
   - Giảm chiều cao input/select.
   - Khống chế textarea ở chiều cao mặc định 88px, cho phép người dùng kéo tăng khi cần và giới hạn tối đa 150px.
   - Không xóa trường dữ liệu; textarea vẫn chiếm toàn chiều ngang theo bố cục hiện tại.

2. **Phân trang danh sách**
   - Đổi mặc định từ 20 xuống 10 bản ghi/trang cho các trang kế thừa `SkeletonListView`.
   - Bổ sung nút trang đầu/cuối, Trước/Tiếp và số trang lân cận.
   - Giữ các tham số tìm kiếm/bộ lọc khi chuyển trang.
   - Hiển thị khoảng bản ghi đang xem và tổng số bản ghi.

3. **Thứ tự mã**
   - Danh mục khóa học: sắp xếp `course_id` tăng dần.
   - Đăng ký khóa học: sắp xếp `enrollment_id` tăng dần.

4. **Bảng đăng ký**
   - Cố định tỷ lệ cột để ngày đăng ký không đè lên trạng thái thanh toán.
   - Ngày đăng ký không xuống dòng trên màn hình lớn; trên màn hình nhỏ cho phép xuống dòng.

## Lưu ý về hình khóa học

Ảnh chụp `/training/courses/` cho thấy danh sách khóa học dạng bảng. Template `core/skeleton_list.html` không có trường ảnh hoặc thẻ `<img>` cho từng khóa học; model `Course` hiện cũng không có trường ảnh. Vì vậy không thể sửa một URL ảnh bị hỏng ở chính trang này nếu không bổ sung nghiệp vụ lưu ảnh. Không tự ý thêm trường/model hoặc ảnh giả. Nếu lỗi ảnh nằm ở trang cổng học viên `/hoc-vien/khoa-hoc/` hoặc một màn hình chi tiết khác, cần ảnh chụp đúng vị trí để xác định nguồn ảnh.

## Kiểm tra

- `python -m compileall` trên thư mục `apps`: thành công.
- `python manage.py check`: chưa chạy được trong môi trường đóng gói vì môi trường này không cài Django (`ModuleNotFoundError: django`). Cần chạy lại trong `.venv` của dự án.
