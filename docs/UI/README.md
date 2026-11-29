# Giao diện hệ thống – danh mục màn hình (22/11/2026)

Ảnh chụp **màn hình thật** trên dữ liệu `seed_demo`, sinh lại bằng `python tools/e2e/capture_screens.py` (cần server chạy ở 127.0.0.1:8765 và Playwright).
Kết quả đo tự động tràn ngang / ô bị cắt / badge tràn cho 26 trang × 2 kích thước: [`screens/layout_check.txt`](screens/layout_check.txt).

Lưu ý: ảnh được chụp trong môi trường không có Internet nên hình khóa học (phatamhay.com) và video YouTube hiển thị khung dự phòng.

## Menu theo vai trò

| Mục menu | Quản lý | CSKH | Giáo viên | Trợ giảng |
|---|:-:|:-:|:-:|:-:|
| Tổng quan | ✓ | ✓ | ✓ | ✓ |
| Khách hàng tiềm năng | – | ✓ | – | – |
| Tin nhắn Facebook | – | ✓ | – | – |
| Đánh giá đầu vào | xem tất cả | ✓ | yêu cầu được giao | – |
| Học viên 360° | ✓ | ✓ | học viên lớp mình | học viên lớp mình |
| Khóa học / Lớp học & lịch học | ✓ | xem, xếp lớp | lớp được phân công (thêm/sửa buổi) | lớp được phân công (điểm danh) |
| Đăng ký & danh sách chờ | ✓ | ✓ | – | – |
| Bài tập / Chấm bài & nhận xét | xem | – | ✓ | theo dõi, soạn nháp |
| Danh mục lỗi phát âm | ✓ | – | ✓ | – |
| Yêu cầu hỗ trợ / Hội thoại nội bộ | ✓ | ✓ | – | ✓ |
| Báo cáo, Nhân sự | ✓ | – | – | – |

Django Admin (`/admin/`) vẫn hoạt động cho tài khoản quản trị nhưng không hiển thị trên sidebar.

## Ảnh màn hình

| # | Màn hình | Kích thước | Ảnh |
|---|---|---|---|
| 01 | Danh sách Lead (CSKH) | Desktop 1440px | [01_crm_lead_list_desktop.png](screens/01_crm_lead_list_desktop.png) |
| 02 | Chi tiết Lead: đánh giá đầu vào, khóa học phù hợp, lịch sử tư vấn | Desktop 1440px | [02_crm_lead_detail_desktop.png](screens/02_crm_lead_detail_desktop.png) |
| 03 | Danh sách yêu cầu đánh giá đầu vào (CSKH) | Desktop 1440px | [03_assessment_list_cskh_desktop.png](screens/03_assessment_list_cskh_desktop.png) |
| 04 | Giáo viên xử lý yêu cầu đánh giá | Desktop 1440px | [04_assessment_detail_teacher_desktop.png](screens/04_assessment_detail_teacher_desktop.png) |
| 05 | Hộp thư Facebook + trạng thái kết nối | Desktop 1440px | [05_facebook_inbox_desktop.png](screens/05_facebook_inbox_desktop.png) |
| 06 | Hội thoại Facebook (nhận/gửi) | Desktop 1440px | [06_facebook_thread_desktop.png](screens/06_facebook_thread_desktop.png) |
| 06 | Hội thoại Facebook (nhận/gửi) | Mobile 390px | [06_facebook_thread_mobile.png](screens/06_facebook_thread_mobile.png) |
| 07 | Danh sách học viên | Desktop 1440px | [07_student_list_desktop.png](screens/07_student_list_desktop.png) |
| 08 | Hồ sơ học viên | Desktop 1440px | [08_student_detail_desktop.png](screens/08_student_detail_desktop.png) |
| 09 | Danh mục khóa học dạng thẻ có hình | Desktop 1440px | [09_course_list_desktop.png](screens/09_course_list_desktop.png) |
| 09 | Danh mục khóa học dạng thẻ có hình | Mobile 390px | [09_course_list_mobile.png](screens/09_course_list_mobile.png) |
| 10 | Chi tiết khóa học | Desktop 1440px | [10_course_detail_desktop.png](screens/10_course_detail_desktop.png) |
| 11 | Danh sách đăng ký (10 dòng, sắp xếp) | Desktop 1440px | [11_enrollment_list_desktop.png](screens/11_enrollment_list_desktop.png) |
| 11 | Danh sách đăng ký (10 dòng, sắp xếp) | Mobile 390px | [11_enrollment_list_mobile.png](screens/11_enrollment_list_mobile.png) |
| 12 | Chi tiết đăng ký | Desktop 1440px | [12_enrollment_detail_desktop.png](screens/12_enrollment_detail_desktop.png) |
| 13 | Tổng quan đào tạo | Desktop 1440px | [13_training_overview_desktop.png](screens/13_training_overview_desktop.png) |
| 14 | Chi tiết lớp – lịch buổi học (Giáo viên) | Desktop 1440px | [14_class_detail_teacher_desktop.png](screens/14_class_detail_teacher_desktop.png) |
| 15 | Form thêm buổi học | Desktop 1440px | [15_session_form_desktop.png](screens/15_session_form_desktop.png) |
| 16 | Danh sách yêu cầu hỗ trợ | Desktop 1440px | [16_ticket_list_desktop.png](screens/16_ticket_list_desktop.png) |
| 17 | Chi tiết yêu cầu hỗ trợ | Desktop 1440px | [17_ticket_detail_desktop.png](screens/17_ticket_detail_desktop.png) |
| 18 | Danh sách hội thoại | Desktop 1440px | [18_conversation_list_desktop.png](screens/18_conversation_list_desktop.png) |
| 19 | Khung chat hội thoại nội bộ | Desktop 1440px | [19_conversation_detail_desktop.png](screens/19_conversation_detail_desktop.png) |
| 20 | Chấm bài | Desktop 1440px | [20_grading_desktop.png](screens/20_grading_desktop.png) |
| 21 | Form tạo Lead (2 cột) | Desktop 1440px | [21_form_lead_create_desktop.png](screens/21_form_lead_create_desktop.png) |
| 22 | Cổng HV – khóa học có hình | Desktop 1440px | [22_portal_courses_desktop.png](screens/22_portal_courses_desktop.png) |
| 23 | Cổng HV – lớp học theo từng buổi | Desktop 1440px | [23_portal_class_sessions_desktop.png](screens/23_portal_class_sessions_desktop.png) |
| 23 | Cổng HV – lớp học theo từng buổi | Mobile 390px | [23_portal_class_sessions_mobile.png](screens/23_portal_class_sessions_mobile.png) |
| 24 | Cổng HV – bài tập Shadowing | Desktop 1440px | [24_portal_assignment_shadowing_desktop.png](screens/24_portal_assignment_shadowing_desktop.png) |
| 25 | Cổng HV – hồ sơ | Desktop 1440px | [25_portal_profile_desktop.png](screens/25_portal_profile_desktop.png) |
| 26 | Tổng quan Quản lý | Desktop 1440px | [26_dashboard_admin_desktop.png](screens/26_dashboard_admin_desktop.png) |
