# Báo cáo kiểm toán & hoàn thiện – Phát Âm Hay CRM (22/11/2026)

Baseline: `PHAT_AM_HAY_CRM.zip` (bản đồng bộ 21/11/2026). Không viết lại dự án, giữ nguyên kiến trúc 11 app Django, các bảng và quy tắc nghiệp vụ cũ. Báo cáo kiểm thử chi tiết: [`TEST_REPORT_2026-11-22.md`](TEST_REPORT_2026-11-22.md). Hướng dẫn Meta: [`../FACEBOOK_META_SETUP_GUIDE.md`](../FACEBOOK_META_SETUP_GUIDE.md).

## 1. Hiện trạng ban đầu (đo thực tế trước khi sửa)

| Hạng mục | Hiện trạng | Vấn đề | Hướng xử lý |
|---|---|---|---|
| Model | 25 bảng (24 ERD + LESSON); `Assignment` chỉ gắn `class` + `lesson`; Feedback không có điểm; Ticket không có hạn xử lý; Facebook chỉ lưu tin đến | Thiếu quan hệ Session → Assignment; không có nơi lưu yêu cầu đánh giá đầu vào, tin gửi đi, nhật ký webhook, lịch sử sửa nhật ký tư vấn | Thêm 5 bảng + 10 trường NULL được (mục 4) |
| Migration | `db.sqlite3` thiếu `training.0005`; model lệch DB (`makemigrations --check` báo thiếu `RemoveConstraint ck_class_max_positive`) | Database thực tế không khớp code | Tạo `training.0006`, migrate không phá dữ liệu |
| Kiểm thử | 110 test: **5 fail, 2 error** | Test lỗi thời (import thiếu, kỳ vọng cũ) và 1 lỗi thật: tiến độ khóa học tính cả buổi chỉ có điểm danh | Sửa code tiến độ (chỉ tính buổi “Đã học”), cập nhật test |
| View/URL | 70 URL; danh sách sắp xếp cứng trong code, không chọn số dòng, không sắp xếp theo cột | Không đáp ứng yêu cầu phân trang/sắp xếp | `SkeletonListView` sắp xếp tăng/giảm ở QuerySet, chọn 10/20/50/100 dòng, giữ bộ lọc |
| Permission | Kiểm tra ở backend tốt; nhưng Giáo viên xem được mọi Lead đang tư vấn; GET form sửa bài tập/nhận xét tổng quan của lớp không phụ trách không bị chặn | Rò rỉ dữ liệu khi truy cập URL trực tiếp | Giáo viên chỉ xem Lead có yêu cầu được giao; chặn GET 2 form (phát hiện bằng `url_audit.py`) |
| Template | Bảng `table-layout:fixed` + `overflow-wrap:anywhere` → badge/ngày đè cột; mô tả kỹ thuật (D1–D7, DFD, DB-xx, tên bảng) hiển thị cho người dùng; sidebar có link Django Admin | Khó đọc, lộ nội dung kỹ thuật | CSS bảng mới, định dạng ngày/tiền, xóa mã kỹ thuật khỏi giao diện và thông báo lỗi, bỏ link `/admin/` khỏi sidebar |
| Database | 2 file `db.sqlite3` + `db_demo.sqlite3` | Trùng lặp, dễ nhầm | Giữ một `db.sqlite3` (bản gốc đã migrate + seed bổ sung, không xóa dữ liệu cũ) |
| Nghiệp vụ | Đánh giá đầu vào chỉ là ô văn bản; Facebook chỉ nhận; Care Activity đã bỏ giao diện nhưng còn bảng | Chưa đúng yêu cầu mới | Mục 3 |

Phân loại chức năng: **đã có & hoạt động** (Lead, chuyển đổi, đăng ký/xếp lớp, điểm danh, giao bài, nộp bài, feedback duyệt, hồ sơ phát âm, Conversation/Ticket, báo cáo); **đã có nhưng lỗi** (tiến độ khóa học, sắp xếp/phân trang, bảng đè chữ, 2 lỗ hổng GET); **mới triển khai** (mục 3); **chưa thể triển khai thực tế do cần cấu hình bên ngoài** (kết nối Fanpage thật – mục 7).

## 2. File đã dọn bỏ (dư thừa)

`db_demo.sqlite3` (trùng với db.sqlite3), toàn bộ `__pycache__/`, `docs/_ARCHIVE/` (tài liệu sprint 3–4), `docs/EVIDENCE/` cũ (ảnh/log của bản trước), `docs/UI/screens/` cũ (ảnh giao diện trước khi sửa – đã chụp lại), 14 báo cáo thay đổi/kiểm thử theo ngày 17–21/11 đã lỗi thời (nội dung được tổng hợp trong `CHANGE_REPORT.md` và báo cáo này), `tools/e2e/check_pages.py` (tham chiếu URL `/care/activities/` đã gỡ) và `tools/e2e/business_flow.py` (selector cũ; thay bằng `apps/core/tests_scenarios.py`). Không xóa ERD, DFD, file `.docx` thiết kế.

## 3. Chức năng đã hoàn thiện

**Giao diện chung** – form 2 cột, trường dài toàn chiều ngang, textarea giới hạn chiều cao, nút Lưu/Hủy cố định cuối form; bảng 10 dòng mặc định, chọn số dòng, sắp xếp tăng/giảm từng cột ở database, mã/ID tăng dần mặc định, giữ từ khóa/bộ lọc khi chuyển trang, tổng số bản ghi; cột trạng thái/ngày/tiền/thao tác không xuống dòng; modal giới hạn kích thước và cuộn bên trong; sidebar theo vai trò, không còn link Django Admin (Django Admin vẫn hoạt động tại `/admin/`).

**Trang cụ thể**
- Học viên (`/students/<id>/`): thông tin cá nhân & liên hệ, khóa/lớp/trạng thái, đăng ký & thanh toán, lịch học sắp tới, bài tập + đúng hạn/trễ hạn + điểm, nhận xét, hồ sơ phát âm, chăm sóc. Giáo viên/Trợ giảng **không** thấy SĐT, email, học phí, thanh toán, lịch sử tư vấn, tin Facebook.
- Khóa học: mô tả chung đầu trang, dạng thẻ có hình minh họa (khớp theo **tên** khóa học, không theo ID; ảnh dự phòng khi lỗi), chi tiết khóa học đưa mô tả + hình lên đầu; cổng học viên `/hoc-vien/khoa-hoc/` dùng cùng bộ hình, tỷ lệ 16:9 cố định.
- Đăng ký: bảng không đè chữ, 10 dòng, mã tăng dần; trang chi tiết bố cục 2 cột thông tin/thao tác.
- Care: danh sách Ticket có mã, học viên, tiêu đề, nhóm, phụ trách, ưu tiên, trạng thái, thời điểm tạo, **hạn xử lý**; chi tiết có lịch sử xử lý, đặt hạn; hội thoại có người tham gia, tin gần nhất, thời gian cập nhật, trạng thái đọc riêng từng người, khung chat cố định chiều cao với ô nhập luôn hiển thị, đánh dấu “Tin nhắn mới”.
- Training (`/training/`): tổng quan tính từ database (khóa đang mở, lớp đang vận hành, buổi 7 ngày tới, học viên đang học, chờ xếp lớp, bài chờ chấm) + lịch 7 ngày tới.
- CRM: danh sách Lead đầy đủ thông tin liên hệ & trạng thái; chi tiết Lead gồm đánh giá đầu vào, khóa học phù hợp (đánh dấu đề xuất), lịch sử tư vấn có **sửa + xem lịch sử sửa**, hội thoại Facebook liên kết.

**Facebook Graph API** – nhận webhook có kiểm tra chữ ký, nhật ký sự kiện chống trùng, kế thừa liên kết theo PSID, xử lý ảnh/tệp, echo, delivery/read; **gửi trả lời thật qua Send API** với kiểm tra cửa sổ 24 giờ (7 ngày với HUMAN_AGENT nếu được duyệt), lưu message_id, trạng thái gửi/nhận, mã lỗi Meta chuyển thành thông báo dễ hiểu; đánh dấu đã tiếp nhận, phân nhóm nội dung (xác nhận đăng ký, học phí, lịch học…), liên kết/ tạo Lead, cập nhật trạng thái tư vấn ngay trong hội thoại; banner trạng thái cấu hình + nút “Kiểm tra kết nối”; token/secret chỉ đọc từ biến môi trường, gửi kèm `appsecret_proof`.

**Đánh giá đầu vào** – CSKH tạo từ hồ sơ Lead (file ghi âm/tài liệu tải lên hoặc link, bài làm văn bản, chọn Giáo viên); Giáo viên tiếp nhận → đánh giá → lưu nháp/gửi kết quả (điểm phát âm, điểm tiếng Anh, nhận xét, trình độ & khóa học đề xuất); CSKH hủy/đổi Giáo viên; Quản lý mở lại kết quả đã gửi (lưu ảnh chụp cũ). File chỉ tải qua view có kiểm tra quyền (không public `/media/`), giới hạn định dạng/dung lượng.

**Lớp – buổi – bài tập – chấm** – Giáo viên phụ trách được thêm/sửa buổi học (số buổi, ngày, giờ, nội dung, **link phòng riêng**, trạng thái Sắp diễn ra/Đã học/Đã hủy, ghi chú); buổi sắp theo thời gian; bài tập gắn đúng buổi (kiểm tra cùng lớp ở form, service và model); cổng học viên hiển thị từng buổi dạng mở rộng (Bài 1, Bài 2…) với nội dung, tài liệu, video, link phòng, bài tập; trang bài tập hiển thị hạn nộp, trạng thái thực tế (chưa nộp/quá hạn/chờ chấm/đã chấm), thời gian nộp, đúng hạn/trễ hạn, điểm, nhận xét; **video mẫu Shadowing** nhúng YouTube (chỉ với bài shadowing, có link mở YouTube dự phòng); trang chấm bài hiển thị đủ học viên/lớp/buổi/bài/sản phẩm/hạn/thời gian nộp/đúng hạn/trạng thái, dùng lại tiêu chí chung của bài, Giáo viên chỉ nhập điểm + nhận xét rồi hoàn tất.

**Nhật ký tư vấn** – giữ nguyên là nghiệp vụ riêng của CSKH; cho sửa nội dung/kết quả/hẹn liên hệ, lưu người & thời điểm sửa, bản trước/sau; không cho sửa bản xác nhận thanh toán và kết quả đánh giá (chứng từ).

**Care Activity** – xác nhận đã không còn màn hình/route (test 404 có sẵn); model/bảng giữ nguyên, đánh dấu LEGACY trong model, ERD. Database demo hiện có 0–2 dòng cũ. Đề xuất: chỉ xóa bảng sau khi xuất CSV lưu trữ và được chị phê duyệt.

## 4. Model & migration

| Migration | Nội dung | Bảo toàn dữ liệu |
|---|---|---|
| `training.0006_session_labels_and_capacity_cleanup` | Nhãn trạng thái buổi học, thứ tự buổi, bỏ CHECK cũ lệch DB | Không đổi dữ liệu |
| `care.0005_careticket_due_at` | `CARE_TICKET.due_at` (NULL) | Có |
| `crm.0003_assessment_facebook_outbound_log_revision` | Bảng `placement_assessment`, `placement_assessment_history`, `consultation_log_revision`, `facebook_outbound_message`, `facebook_webhook_event`; trường mới ở `consultation_log`, `facebook_inbound_message` | Có (trường NULL/mặc định) |
| `learning.0004_assignment_session` | `ASSIGNMENT.session_id` + tự gắn bài tập cũ vào buổi cùng lớp/cùng bài học (chỉ khi xác định duy nhất) | Có |
| `feedback.0003_feedback_score` | `FEEDBACK.score` (NULL, CHECK 0–10) | Có |

Đã thử **rollback** từng migration và áp dụng lại trên bản sao database: thành công (`docs/EVIDENCE/migration_rollback_2026-11-22.txt`). Rollback sẽ xóa các cột/bảng mới – sao lưu `db.sqlite3` trước khi rollback. ERD/Data dictionary/schema.sql được sinh lại từ model (`python manage.py export_schema`).

File mới cần thiết: `apps/crm/facebook_api.py` (tách lớp gọi API bên ngoài khỏi services), `templates/crm/assessment_detail.html`, `_facebook_status.html`, `facebook_inbox.html`, `templates/training/course_list.html`, `class_list.html`, `templates/portal/_submission_state.html`, test mới (`apps/crm/tests_features.py`, `apps/training/tests_features.py`, `apps/core/tests_scenarios.py`), công cụ `tools/e2e/url_audit.py`, `FACEBOOK_META_SETUP_GUIDE.md`. Không thêm app mới.

## 5. Bảng phân quyền (kiểm tra ở backend)

| Phân hệ | Quản lý | CSKH | Giáo viên | Trợ giảng | Học viên |
|---|---|---|---|---|---|
| Lead, nhật ký tư vấn, chuyển đổi | – (xem báo cáo) | Toàn quyền | Chỉ xem Lead có yêu cầu đánh giá **được giao** | – | – |
| Đánh giá đầu vào | Xem tất cả, mở lại kết quả | Tạo, theo dõi, hủy, đổi GV | Chỉ yêu cầu được giao: tiếp nhận, đánh giá, gửi kết quả | – | – |
| Facebook Messenger | – | Nhận, trả lời, liên kết | – | – | – |
| Học viên (hồ sơ) | Xem tất cả | Toàn quyền | Học viên lớp mình, ẩn thông tin nhạy cảm | Như Giáo viên | Chỉ hồ sơ bản thân (cổng HV) |
| Khóa học | Tạo/sửa | Xem | Xem | Xem | Khóa đang mở |
| Lớp, phân công, mở lớp | Toàn quyền | Xem, xếp lớp | Lớp được phân công | Lớp được phân công | Lớp mình tham gia |
| Buổi học | Tạo/sửa | – | Tạo/sửa lớp mình | Điểm danh lớp mình | Xem |
| Bài tập | Xem | – | Tạo/giao lớp mình | Theo dõi nộp | Nộp bài của mình |
| Chấm bài, nhận xét | Xem | – | Chấm, duyệt | Soạn nháp, gửi duyệt | Xem nhận xét đã duyệt |
| Care Ticket / hội thoại | Xem | Toàn quyền | – | Ticket học tập được giao | Hội thoại của mình |
| Nhân sự, báo cáo | Toàn quyền | – | – | – | – |

Tài khoản bị khóa/nhân sự INACTIVE không đăng nhập được (`StaffStatusBackend`); Giáo viên bị đổi khỏi yêu cầu/lớp mất quyền ngay (kiểm tra bằng test).

## 6. Dữ liệu demo (`python manage.py seed_demo`)

Idempotent: chạy 2–3 lần liên tiếp không thay đổi số bản ghi của bất kỳ bảng nào (đã đo trên database mới và database gốc). Kịch bản có sẵn: khóa người lớn/thiếu nhi/chưa phân loại; lớp đang tuyển, đủ sĩ số, đang học, hoàn thành, hủy; buổi sắp diễn ra/đã học/đã hủy, mỗi buổi một link; đăng ký chờ thanh toán/đã thanh toán/đã xác nhận; bài tập nháp/đã giao/sắp đến hạn/quá hạn, gắn đúng buổi; bài nộp chưa nộp/đúng hạn/trễ hạn/chờ chấm/đã chấm (có điểm); Ticket đủ 5 trạng thái; hội thoại có tin mới và nhiều nhân viên; đánh giá đầu vào chờ/đang/đã có kết quả; Facebook tin mới/đã tiếp nhận/đã liên kết Lead/chưa liên kết – **tất cả đánh dấu DEMO**, không gửi được qua API. Tài khoản kiểm tra quyền: `demo_gv2` (GV không phân công), `demo_nghiviec` (nhân sự đã nghỉ). Lưu ý: mô hình không có trạng thái “bảo lưu”; demo biểu diễn bằng đăng ký đã xác nhận quay về danh sách chờ (không thêm trạng thái để không đổi quy tắc nghiệp vụ).

## 7. Chưa thể triển khai / cần cấu hình bên ngoài

| Nội dung | Lý do | Việc cần làm |
|---|---|---|
| Kết nối Fanpage thật (nhận + gửi) | Cần App Meta, Page Access Token, App Secret, Verify Token, App Review `pages_messaging` (Advanced), Business Verification | Làm theo `FACEBOOK_META_SETUP_GUIDE.md`, chạy bảng kịch bản mục 9 |
| Tag HUMAN_AGENT (trả lời trong 7 ngày) | Cần Meta duyệt quyền Human Agent | Bật `FACEBOOK_ALLOW_HUMAN_AGENT_TAG=True` sau khi được duyệt |
| Hình khóa học từ phatamhay.com, video YouTube | Môi trường kiểm thử không có Internet nên chỉ kiểm tra được ảnh dự phòng | Mở trang trên máy có mạng để xác nhận |
| Ảnh ERD (`erd.png/svg`) | Không chạy được Mermaid CLI trong môi trường này | Dán `docs/ERD/erd.mmd` vào https://mermaid.live để xuất lại |
| Phục vụ file trên production | File đánh giá lưu ở `MEDIA_ROOT`, tải qua view có kiểm tra quyền | Sao lưu thư mục `media/`; không cấu hình web server phục vụ công khai `/media/` |
| Xóa bảng `CARE_ACTIVITY` | Cần phê duyệt và lưu trữ dữ liệu cũ | Xuất dữ liệu, sau đó tạo migration xóa bảng |
