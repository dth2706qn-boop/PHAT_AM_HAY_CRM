> **Cập nhật 22/11/2026:** `seed_demo` bổ sung các kịch bản kiểm thử (lớp đang tuyển/đủ sĩ số/hoàn thành/hủy, buổi đã hủy, bài tập sắp đến hạn/quá hạn, bài nộp đúng hạn/trễ hạn/đã chấm, Ticket đủ 5 trạng thái, đánh giá đầu vào, Facebook DEMO, tài khoản `demo_gv2`, `demo_nghiviec`) và chạy lặp lại không tạo trùng. Xem `docs/AUDIT_REPORT_2026-11-22.md` mục 6. Database duy nhất là `db.sqlite3` (đã bỏ `db_demo.sqlite3`).

# Đối chiếu danh mục khóa học và dữ liệu chạy thử – 18/11/2026

## 1. Phạm vi danh mục

Danh sách menu Phát Âm Hay có 8 khóa học cụ thể. Hai mục “Lớp dành cho người lớn” và “Lớp dành cho thiếu nhi” là nhóm danh mục, không tạo thành Course riêng. “Phát Âm Thiếu Nhi” là trang giới thiệu lộ trình A1–A2–B1, không phải một khóa bổ sung. B2 thiếu nhi đang được ghi là sắp ra mắt nên chưa được đưa vào nhóm khóa hoạt động.

| Nhóm | Khóa học | Cấp độ | Thời lượng ghi trong Course | Ghi chú nguồn |
|---|---|---|---:|---|
| Người lớn | Phát Âm Nền Tảng | A1–A2 | 40 (demo quy đổi) | Website công bố 60 giờ, không nêu số buổi |
| Người lớn | Phát Âm Trung Cấp | A2–B1 | 40 (demo quy đổi) | Website công bố 60 giờ, không nêu số buổi |
| Người lớn | Phát Âm Cao Cấp | B1–B2 | 40 (demo quy đổi) | Website công bố 60 giờ, không nêu số buổi |
| Người lớn | Nói Tự Nhiên và Lưu Loát | B2–C1 | 40 (demo quy đổi) | Website công bố 6 module, không nêu tổng số buổi |
| Thiếu nhi | Luyện CAMBRIDGE và Phát Âm cho bé | Starters / Movers / Flyers | 156 (ước tính) | 3 buổi/tuần trong 1 năm → 3 × 52 |
| Thiếu nhi | Phát Âm Level A1 | A1, 7–8 tuổi | 40 | Website công bố 40 buổi × 90 phút |
| Thiếu nhi | Phát Âm Level A2 | A2, 8–12 tuổi | 40 | Website công bố 40 buổi × 90 phút |
| Thiếu nhi | Phát Âm Level B1 | B1, 9–14 tuổi | 40 | Website công bố 40 buổi × 90 phút |

**Lưu ý thời lượng:** `Course.duration` hiện lưu số buổi. Với các khóa người lớn, website nêu 60 giờ cho ba khóa đầu nhưng không công bố số buổi; dữ liệu demo tạm quy đổi 40 × 90 phút để vận hành được giao diện. Nói Lưu Loát cũng dùng 40 buổi demo do chưa thấy tổng thời lượng công bố. Đây là giả định kỹ thuật để thử CRM, không được hiểu là lịch học chính thức của trung tâm.

**Lưu ý học phí:** website không công bố một mức học phí cố định cho phần lớn các khóa trong danh sách; trường `tuition_fee=0` được dùng như trạng thái “chưa có giá công bố”, không phải khóa miễn phí. Riêng Junior B1 dùng giá ưu đãi 8.900.000đ đang hiển thị tại trang khóa học vào thời điểm đối chiếu; mức giá có thể thay đổi.

## 2. Lộ trình được đưa vào bảng Lesson

- Phát Âm Nền Tảng: 5 nhóm nội dung theo mô tả website (IPA, khẩu hình, cụm từ/câu ngắn, lồng tiếng chậm, hội thoại đời sống).
- Phát Âm Trung Cấp: 5 nhóm nội dung (IPA, khẩu hình, từ vựng ứng dụng, lồng tiếng tốc độ vừa, hội thoại đời sống).
- Phát Âm Cao Cấp: 5 nhóm nội dung (IPA/khẩu hình, đoạn văn 200–250 chữ, lồng tiếng tốc độ vừa/nhanh, hội thoại theo chủ đề, tổng hợp).
- Nói Tự Nhiên và Lưu Loát: 6 module (nhịp điệu/ngữ điệu, trọng âm, nối âm/nói lướt, kể chuyện/cảm xúc, giao tiếp thực chiến, giữ bình tĩnh/luyện tổng hợp).
- Cambridge: 3 chặng (nền tảng, làm quen định dạng thi, luyện đề thực chiến).
- Junior A1: 7 giai đoạn theo đúng các khoảng buổi 1–2, 3–18, 19–20, 21–22, 23–37, 38–39, 40.
- Junior A2: 5 giai đoạn theo các khoảng buổi 1–12, 13–15, 16–30, 31–35, 36–40.
- Junior B1: 6 giai đoạn theo các khoảng buổi 1–8, 9–16, 17–28, 29–33, 34–38, 39–40.

Các bản ghi Lesson ở đây là giai đoạn/module được công bố, không phải 42 giáo án từng buổi. Không tự suy diễn tên/nội dung chi tiết của những buổi website không công bố.

## 3. Dữ liệu demo trong `db_demo.sqlite3`

| Bảng nghiệp vụ | Số lượng |
|---|---:|
| Course | 8 |
| Lesson (giai đoạn/module) | 42 |
| Class | 8 |
| Session | 27 |
| Student | 13 |
| Enrollment | 13 |
| Assignment | 19 |
| AssignmentRecipient | 22 |
| Submission | 10 |

Mỗi khóa có lớp demo, phân công Giáo viên và Trợ giảng, lịch buổi học liên kết Lesson, ít nhất một học viên có tài khoản, một bài tập đã giao và một bài tập nháp. Một số học viên có bài nộp để kiểm thử luồng tiếp nhận/chấm bài. Các lớp/học viên/bài tập mang nhãn `[DEMO]` hoặc tên có hậu tố `(demo)`; không phải dữ liệu học viên thật.

## 4. Tài khoản demo

Mật khẩu chung: `Demo@12345`.

- Nhân sự: `demo_admin`, `demo_cskh`, `demo_gv`, `demo_ta`.
- Học viên: `demo_hv`, `demo_hv_adult_a1`, `demo_hv_adult_a2b1`, `demo_hv_adult_b1b2`, `demo_hv_adult_b2c1`, `demo_hv_kids_cambridge`, `demo_hv_kids_a1`, `demo_hv_kids_a2`, `demo_hv_kids_b1`.

## 5. Cách tái tạo dữ liệu

```powershell
python manage.py migrate
python manage.py seed_demo
```

Lệnh `seed_demo` có thể chạy lại để bổ sung danh mục/lộ trình thiếu; không xóa dữ liệu. Nếu đã có các tài khoản DEMO, lệnh sẽ đồng bộ phần catalog thay vì tạo lại các tài khoản và dữ liệu ban đầu.

## 6. Kiểm tra đã chạy

- `migrate --noinput`: thành công trên SQLite trống.
- `seed_demo`: chạy hai lần, số lượng bản ghi không tăng ở lần thứ hai.
- `manage.py check`: không có lỗi.
- `makemigrations --check --dry-run`: không phát sinh migration.
- Training – CourseLessonTests + CourseAccessTests: 8/8 đạt.
- Learning tests: 11/11 đạt.
- Portal tests: 12/12 đạt.
- Django test client trên database demo: 80/80 route quản trị (danh sách khóa/lớp/bài tập, 8 chi tiết khóa, 42 chi tiết Lesson, 8 chi tiết lớp, 19 chi tiết Assignment) và 5/5 route Cổng Học viên (trang chủ, khóa học, lớp học, danh sách bài tập, chi tiết bài tập) trả HTTP 200.
- File `db.sqlite3` gốc trong ZIP được giữ nguyên; database nạp sẵn được đóng gói riêng là `db_demo.sqlite3` để tránh ghi đè dữ liệu hiện có.
- Chạy toàn bộ bộ test trong một lệnh chưa hoàn tất do thời gian thực thi bị giới hạn; không ghi nhận kết quả toàn bộ suite là đạt.

## 7. Nguồn website đã đối chiếu

- https://phatamhay.com/khoa-hoc-phat-am-nguoi-lon/
- https://phatamhay.com/khoa-hoc-phat-am-nen-tang/
- https://phatamhay.com/khoa-hoc-phat-am-trung-cap/
- https://phatamhay.com/khoa-hoc-phat-am-cao-cap/
- https://phatamhay.com/khoa-luyen-noi-luu-loat/
- https://phatamhay.com/luyen-thi-movers-flyers/
- https://phatamhay.com/khoa-phat-am-thieu-nhi/
- https://phatamhay.com/khoa-thieu-nhi-junior-pronunciation-a1/
- https://phatamhay.com/khoa-thieu-nhi-junior-pronunciation-a2/
- https://phatamhay.com/khoa-thieu-nhi-junior-pronunciation-b1/
