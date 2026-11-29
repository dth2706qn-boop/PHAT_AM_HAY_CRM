"""Sinh wireframe HTML (low-fidelity) cho các màn hình MVP vào docs/WIREFRAME/."""
import sys
from pathlib import Path

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)

CSS = """
*{box-sizing:border-box}body{margin:0;font-family:Segoe UI,Arial,sans-serif;font-size:14px;color:#222;background:#eee}
.top{background:#555;color:#fff;padding:10px 16px;display:flex;justify-content:space-between;align-items:center}
.top b{font-size:15px}.top .who{font-size:12px;opacity:.85}
.wrap{display:flex;min-height:calc(100vh - 42px)}
.side{width:210px;background:#ddd;padding:12px 0;flex-shrink:0}
.side a{display:block;padding:7px 16px;color:#333;text-decoration:none;font-size:13px}
.side a.on{background:#bbb;font-weight:600}.side .grp{padding:10px 16px 4px;font-size:11px;color:#777;text-transform:uppercase}
.main{flex:1;padding:18px 22px}
h1{font-size:20px;margin:0 0 4px}.sub{color:#666;font-size:12px;margin-bottom:14px}
.box{background:#fff;border:2px dashed #999;padding:12px;margin-bottom:14px}
.box h3{margin:0 0 8px;font-size:14px}
.row{display:flex;gap:14px;flex-wrap:wrap}.col{flex:1;min-width:240px}
.btn{display:inline-block;border:2px solid #444;padding:5px 12px;margin:2px;background:#fff;font-size:12px}
.btn.p{background:#444;color:#fff}.btn.d{border-color:#999;color:#999}
.in{border:1px solid #888;background:#fafafa;padding:6px;margin:3px 0 8px;color:#888;font-size:12px}
label{font-size:12px;font-weight:600}
table{width:100%;border-collapse:collapse;font-size:12px}th,td{border:1px solid #aaa;padding:5px;text-align:left}th{background:#e4e4e4}
.kpi{background:#fff;border:2px dashed #999;padding:12px;flex:1;min-width:150px}.kpi .v{font-size:26px;font-weight:700}
.tag{display:inline-block;border:1px solid #777;padding:1px 6px;font-size:11px;border-radius:8px}
.note{background:#fff8d6;border-left:4px solid #c9a400;padding:8px;font-size:12px;margin:8px 0}
.tabs span{display:inline-block;border:1px solid #888;border-bottom:0;padding:5px 12px;background:#e8e8e8;font-size:12px}.tabs span.on{background:#fff;font-weight:600}
.modal{border:3px solid #333;background:#fff;padding:14px;margin-top:10px;max-width:560px}
.center{max-width:360px;margin:10vh auto}
"""
(OUT / "wireframe.css").write_text(CSS, encoding="utf-8")

NAV = [
    ("Chung", [("01_login.html", "01 Đăng nhập"), ("02_dashboard.html", "02 Dashboard")]),
    ("CRM – D1", [("03_lead_list.html", "03 Danh sách Lead"), ("04_lead_detail.html", "04 Chi tiết Lead & chuyển đổi")]),
    ("Học viên – D2", [("05_student_list.html", "05 Tra cứu học viên"), ("06_student_360.html", "06 Student 360°")]),
    ("Đào tạo – D3", [("07_course_class.html", "07 Khóa học & Lớp"), ("08_class_detail.html", "08 Chi tiết lớp & xếp lớp"),
                       ("09_attendance.html", "09 Điểm danh")]),
    ("Học tập – D4/D5/D6", [("10_assignment.html", "10 Bài tập (GV/TA)"), ("11_review_feedback.html", "11 Chấm bài & lỗi phát âm"),
                             ("12_student_portal.html", "12 Cổng học viên"), ("13_error_catalog.html", "13 Danh mục lỗi phát âm")]),
    ("Chăm sóc – D7", [("14_care_ticket.html", "14 Care Ticket")]),
    ("Quản lý", [("15_reports.html", "15 Báo cáo tổng hợp")]),
]


def page(fname, title, sub, who, body, nav=True):
    side = ""
    if nav:
        side = '<div class="side"><a href="index.html">⌂ Sơ đồ màn hình</a>'
        for grp, items in NAV:
            side += f'<div class="grp">{grp}</div>'
            for f, label in items:
                side += f'<a class="{"on" if f == fname else ""}" href="{f}">{label}</a>'
        side += "</div>"
    html = f"""<!DOCTYPE html><html lang="vi"><head><meta charset="utf-8"><title>{title} – Wireframe</title>
<link rel="stylesheet" href="wireframe.css"></head><body>
<div class="top"><b>Phát Âm Hay CRM · Wireframe</b><span class="who">{who}</span></div>
<div class="wrap">{side}<div class="main"><h1>{title}</h1><div class="sub">{sub}</div>{body}</div></div></body></html>"""
    (OUT / fname).write_text(html, encoding="utf-8")


def table(headers, rows):
    h = "".join(f"<th>{x}</th>" for x in headers)
    r = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows)
    return f"<table><tr>{h}</tr>{r}</table>"


def field(label, ph=""):
    return f'<label>{label}</label><div class="in">{ph or "&nbsp;"}</div>'


# 01 Login
page("01_login.html", "Đăng nhập", "FR15 · Mọi vai trò", "Chưa đăng nhập", f"""
<div class="box center"><h3>Phát Âm Hay CRM</h3>{field("Tên đăng nhập")}{field("Mật khẩu", "••••••••")}
<span class="btn p">Đăng nhập</span>
<div class="note">Sai thông tin / tài khoản bị khóa → thông báo lỗi. Đăng nhập thành công → 02 Dashboard theo vai trò.</div></div>""")

# 02 Dashboard
page("02_dashboard.html", "Dashboard theo vai trò", "Hiển thị thẻ KPI tùy vai trò · nhấn thẻ → màn hình tương ứng",
     "Người dùng · ADMIN/CSKH/TEACHER/TA/STUDENT", f"""
<h3>ADMIN / CSKH</h3><div class="row">
<div class="kpi">Lead mới<div class="v">12</div>→ 03</div><div class="kpi">Lead đang tư vấn<div class="v">8</div>→ 03</div>
<div class="kpi">Học viên hoạt động<div class="v">64</div>→ 05</div><div class="kpi">Ticket chưa đóng<div class="v">5</div>→ 14</div></div>
<h3>TEACHER / TA</h3><div class="row"><div class="kpi">Lớp được phân công<div class="v">3</div>→ 07</div>
<div class="kpi">Bài nộp chờ đánh giá<div class="v">17</div>→ 11</div></div>
<h3>STUDENT</h3><div class="row"><div class="kpi">Bài tập được giao<div class="v">4</div>→ 12</div>
<div class="kpi">Feedback đã công bố<div class="v">9</div>→ 12</div></div>""")

# 03 Lead list
page("03_lead_list.html", "Danh sách Lead", "UC-01 · FR01 · DFD 1.1, 1.2 · Vai trò: CSKH, ADMIN", "CSKH", f"""
<div class="box"><div class="row"><div class="col">{field("Tìm theo tên / SĐT / email")}</div>
<div class="col">{field("Trạng thái", "Tất cả ▾")}</div><div class="col">{field("Nguồn", "Tất cả ▾")}</div>
<div class="col">{field("Người phụ trách", "Tất cả ▾")}</div></div><span class="btn p">+ Tạo Lead</span> <span class="btn">Lọc</span></div>
<div class="box">{table(["Mã", "Họ tên", "SĐT", "Nguồn", "Trạng thái", "Phụ trách", "Tương tác gần nhất", ""],
    [["L00012", "Trần B", "0911…", "Facebook", '<span class="tag">Đang tư vấn</span>', "Huệ", "30/10", '<a href="04_lead_detail.html">Mở →</a>'],
     ["L00011", "Lê C", "0988…", "Zalo", '<span class="tag">Đã xác nhận đăng ký</span>', "Huệ", "29/10", '<a href="04_lead_detail.html">Mở →</a>']])}</div>
<div class="modal"><h3>Tạo Lead (form)</h3>{field("Họ tên *")}{field("Số điện thoại *")}{field("Email")}{field("Nguồn Lead *", "Facebook ▾")}
{field("Nhu cầu học tập")}{field("Người phụ trách", "▾")}<span class="btn p">Lưu</span><span class="btn">Hủy</span>
<div class="note">Thiếu trường bắt buộc → báo lỗi (E1). Trùng SĐT/email với Lead/Student → hiển thị hồ sơ hiện có để kiểm tra (A1, AC-UC01-02).</div></div>""")

# 04 Lead detail
page("04_lead_detail.html", "Chi tiết Lead · Trần B (L00012)", "UC-01, UC-02 · FR01–FR03 · DFD 1.2–1.4", "CSKH", f"""
<div class="row"><div class="col box"><h3>Thông tin Lead</h3>{field("Họ tên", "Trần B")}{field("SĐT", "0911 111 111")}
{field("Nguồn", "Facebook")}{field("Trạng thái", "Đang tư vấn ▾")}{field("Người phụ trách", "Huệ ▾")}
{field("Đánh giá đầu vào (GV nhập – DFD 1.3)", "Phát âm cuối từ yếu…")}<span class="btn p">Lưu</span></div>
<div class="col box"><h3>Nhật ký tư vấn (LEAD_INTERACTION)</h3>
{table(["Thời điểm", "Loại", "Kênh", "Nội dung", "Kết quả", "Người"], [["30/10 10:00", "Tư vấn", "Zalo", "Hỏi lộ trình IPA", "Hẹn gọi lại", "Huệ"], ["28/10", "Kiểm tra đầu vào", "Trực tiếp", "Test 15'", "Phù hợp IPA", "GV Diễm"]])}
<h3 style="margin-top:10px">+ Thêm tương tác</h3>{field("Loại", "Tư vấn ▾")}{field("Kênh", "Điện thoại ▾")}{field("Nội dung *")}{field("Kết quả")}<span class="btn p">Ghi nhận</span></div></div>
<span class="btn p">Chuyển đổi thành học viên</span> <span class="btn d">(chỉ bật khi trạng thái = Đã xác nhận đăng ký)</span>
<div class="modal"><h3>Chuyển đổi Lead → Student (UC-02)</h3>{field("Khóa học đăng ký *", "IPA Foundation ▾")}
{field("Xác nhận đã hoàn tất học phí *", "☐ Tôi xác nhận học viên đã thanh toán")}
<div class="note">Hệ thống kiểm tra Student trùng SĐT/email → chọn: ◉ Tạo hồ sơ mới ○ Liên kết với HV00031 (cùng SĐT). Chưa xử lý cảnh báo → không cho xác nhận (E2).</div>
<span class="btn p">Xác nhận chuyển đổi</span><span class="btn">Hủy</span>
<div class="note">Thành công: tạo STUDENT + ENROLLMENT (Chờ xếp lớp, Đã xác nhận thanh toán), Lead → Đã chuyển đổi → mở 06 Student 360°. Lỗi: không để lại dữ liệu dở dang.</div></div>""")

# 05 Student list
page("05_student_list.html", "Tra cứu học viên", "UC-03 · FR04 · Vai trò: ADMIN, CSKH, TEACHER, TA", "CSKH", f"""
<div class="box">{field("Tìm theo mã / họ tên / SĐT / email", "VD: 0911 hoặc HV00031")}<span class="btn p">Tìm</span></div>
<div class="box">{table(["Mã", "Họ tên", "SĐT", "Email", "Khóa đang học", "Trạng thái", ""],
    [["HV00031", "Trần B", "0911…", "b@…", "IPA Foundation (IPA-01)", "Đang hoạt động", '<a href="06_student_360.html">Xem 360° →</a>']])}
<div class="note">Không tìm thấy → thông báo, cho tìm lại (E1). GV/TA chỉ thấy học viên thuộc lớp được phân công.</div></div>""")

# 06 Student 360
page("06_student_360.html", "Student 360° · Trần B (HV00031)", "UC-03 · FR04 · DFD 4.1 – 5 vùng thông tin, ẩn mục không có quyền",
     "CSKH / GV / ADMIN (Học viên: bản rút gọn)", f"""
<div class="tabs"><span class="on">Tổng quan</span><span>Lớp học</span><span>Bài tập</span><span>Phát âm</span><span>Chăm sóc</span></div>
<div class="row"><div class="col box"><h3>1. Thông tin cá nhân</h3>Mã · SĐT · Email · Ngày sinh · Kênh ưu tiên · Trạng thái<br><span class="btn">Sửa (người có quyền)</span></div>
<div class="col box"><h3>2. Tiến độ lớp học</h3>{table(["Khóa", "Lớp", "Trạng thái", "Thanh toán", "Chuyên cần"], [["IPA Foundation", "IPA-01", "Đang học", "Đã xác nhận", "8/10 buổi"]])}</div></div>
<div class="row"><div class="col box"><h3>3. Lịch sử bài tập & Feedback</h3>{table(["Bài tập", "Lần", "Nộp", "Trạng thái", "Feedback"], [["/θ/ /ð/", "2", "30/10 · Trễ", "Đã chấm", "Đã công bố"]])}</div>
<div class="col box"><h3>4. Hồ sơ phát âm</h3>{table(["Nhóm", "Lỗi", "Trạng thái", "Ghi nhận"], [["Phụ âm cuối", "FC-01 Nuốt âm đuôi", '<span class="tag">Đang cải thiện</span>', "20/10"]])}
<span class="btn">Mở timeline lỗi</span></div></div>
<div class="box"><h3>5. Nhật ký chăm sóc</h3>{table(["Ticket", "Loại", "Trạng thái", "Tương tác gần nhất"], [["CT7", "Hỗ trợ học tập", "Đang xử lý", "31/10 – gọi điện"]])}
<span class="btn">+ Tạo Care Ticket → 14</span></div>
<div class="note">Mục chưa có dữ liệu hiển thị "Chưa phát sinh dữ liệu" (A1). Học viên chỉ thấy Feedback đã công bố và nhóm lỗi/tên lỗi/trạng thái/ngày (AC-UC08-04).</div>""")

# 07 Course & class
page("07_course_class.html", "Khóa học & Lớp học", "UC-04 · FR05 · DFD 2.1 · Vai trò: ADMIN (GV/TA/HV: chỉ xem lớp của mình)", "ADMIN", f"""
<div class="row"><div class="col box"><h3>Khóa học</h3>{table(["Tên khóa", "Thời lượng", "Trạng thái", ""], [["IPA Foundation", "24 buổi", "Đang mở", "Sửa"], ["Fluency", "20 buổi", "Đang mở", "Sửa"]])}<span class="btn p">+ Khóa học</span></div>
<div class="col box"><h3>Lớp học</h3>{table(["Lớp", "Khóa", "Bắt đầu", "Kết thúc", "Trạng thái", ""],
    [["IPA-01", "IPA Foundation", "01/11", "31/12", '<span class="tag">Đang hoạt động</span>', '<a href="08_class_detail.html">Mở →</a>'],
     ["FL-02", "Fluency", "–", "–", '<span class="tag">Dự kiến</span>', '<a href="08_class_detail.html">Mở →</a>']])}<span class="btn p">+ Lớp học</span></div></div>
<div class="modal"><h3>Tạo lớp</h3>{field("Khóa học *", "▾")}{field("Tên lớp *")}{field("Ngày bắt đầu / kết thúc dự kiến")}<span class="btn p">Lưu (trạng thái Dự kiến)</span>
<div class="note">Lớp thiếu GV hoặc lịch → lưu ở trạng thái Dự kiến (A1). Kết thúc &lt; bắt đầu → từ chối.</div></div>""")

# 08 Class detail
page("08_class_detail.html", "Chi tiết lớp · IPA-01", "UC-04 · DFD 2.2, 2.3 · BRULE02", "ADMIN / TA", f"""
<div class="row"><div class="col box"><h3>Phân công nhân sự (CLASS_STAFF)</h3>{table(["Nhân sự", "Vai trò", "Ngày"], [["GV Diễm", "Giáo viên", "25/10"], ["Huệ", "Trợ giảng", "25/10"]])}
{field("Thêm nhân sự", "Chọn người ▾ · Vai trò ▾")}<span class="btn">Phân công</span></div>
<div class="col box"><h3>Lịch buổi học (SESSION)</h3>{table(["Buổi", "Ngày", "Giờ", "Link", "Trạng thái", ""], [["1", "03/11", "19:00–20:30", "Zoom", "Đã lên lịch", '<a href="09_attendance.html">Điểm danh →</a>']])}<span class="btn">+ Buổi học</span></div></div>
<div class="box"><h3>Danh sách học viên (ENROLLMENT có class_id = lớp này)</h3>{table(["Học viên", "Đăng ký", "Trạng thái", "Thanh toán", ""], [["Trần B", "ĐK21", "Đang học", "Đã xác nhận", "Gỡ khỏi lớp"]])}
<span class="btn p">+ Xếp học viên vào lớp</span>
<div class="modal"><h3>Xếp lớp (TA)</h3>{field("Chọn lượt đăng ký chờ xếp lớp của khóa IPA Foundation", "ĐK25 – Lê C ▾")}<span class="btn p">Xếp lớp</span>
<div class="note">Kiểm tra: Enrollment cùng khóa · chưa có trong lớp · không trùng thời gian với lớp khác đang học (AC-UC04-02/03).</div></div></div>
<span class="btn p">Kích hoạt lớp (Active)</span><div class="note">Chỉ bật khi có ≥1 Giáo viên và có lịch học (BRULE02, AC-UC04-01).</div>""")

# 09 Attendance
page("09_attendance.html", "Điểm danh · IPA-01 · Buổi 1 (03/11)", "UC-04 A3 · DFD 2.4 · Vai trò: TA/GV được phân công", "TA", f"""
<div class="box">{table(["Học viên (qua Enrollment)", "Có mặt", "Vắng", "Muộn", "Người ghi / lúc"],
    [["Trần B", "◉", "○", "○", "Huệ · 03/11 19:05"], ["Lê C", "○", "◉", "○", "–"]])}<span class="btn p">Lưu điểm danh</span>
<div class="note">Danh sách lấy từ ENROLLMENT của lớp; hệ thống kiểm tra ENROLLMENT.class_id = SESSION.class_id, mỗi Enrollment 1 bản ghi/buổi; ghi lại = cập nhật.</div></div>""")

# 10 Assignment
page("10_assignment.html", "Bài tập · IPA-01", "UC-05 · FR06 · DFD 3.1 · GV giao bài; TA chỉ lưu nháp", "GV / TA", f"""
<div class="box">{table(["Tiêu đề", "Hạn nộp", "Nộp lại", "Trạng thái", "Đã nộp", ""], [["Đọc đoạn /θ/", "05/11 22:00", "Có (tối đa 2)", '<span class="tag">Đã giao</span>', "12/15", "Xem bài nộp → 11"], ["Shadowing bài 2", "–", "Không", '<span class="tag">Nháp</span>', "–", "Sửa"]])}</div>
<div class="modal"><h3>Tạo / sửa bài tập</h3>{field("Lớp *", "IPA-01 ▾ (chỉ lớp được phân công)")}{field("Tiêu đề *")}{field("Yêu cầu / hướng dẫn (có thể dán link tài liệu)")}
{field("Hạn nộp")}{field("Cho phép nộp lại", "☐")}{field("Số lần nộp tối đa", "(khi cho phép nộp lại)")}
<span class="btn">Lưu nháp</span><span class="btn p">Giao bài (chỉ Giáo viên)</span>
<div class="note">Giao bài → tạo ASSIGNMENT_RECIPIENT cho mọi Enrollment đang học của lớp; lớp phải Active. TA bấm "Giao bài" → bị từ chối (AC-UC05-03).</div></div>
<div class="box"><h3>Tình trạng nộp bài (cho TA nhắc nhở)</h3>{table(["Học viên", "Trạng thái", "Lần nộp", "Trễ"], [["Trần B", "Đã nộp", "2", "Có"], ["Lê C", "Chưa nộp", "0", "–"]])}</div>""")

# 11 Review & feedback
page("11_review_feedback.html", "Chấm bài & ghi nhận lỗi phát âm", "UC-07, UC-08 · FR08–FR10 · DFD 3.3", "GV (TA: chỉ lưu nháp)", f"""
<div class="row"><div class="col box"><h3>Bài nộp chờ đánh giá</h3>{field("Lọc", "Chờ chấm / TA đã chấm – chờ GV duyệt ▾")}
{table(["Học viên", "Bài tập", "Lần", "Nộp", ""], [["Trần B", "Đọc đoạn /θ/", "2", "30/10 · Trễ", "Chọn"], ["Lê C", "Đọc đoạn /θ/", "1", "29/10", "Chọn"]])}</div>
<div class="col box"><h3>Bài nộp: Trần B – lần 2</h3><div class="in">▶ Mở tệp trên Google Drive (file_url)</div>
{field("Nhận xét (Feedback) *", "Âm /θ/ còn đặt lưỡi sau răng…")}
<span class="btn">Lưu nháp</span><span class="btn p">Xác nhận & công bố (GV)</span>
<div class="note">Nháp của TA hiển thị nhãn "Trợ giảng đã chấm – chờ GV duyệt"; GV giữ/sửa rồi công bố. Công bố → Feedback PUBLISHED, bài nộp "Đã chấm bài", học viên thấy kết quả.</div>
<h3>Ghi nhận lỗi phát âm (D6)</h3>{field("Mã lỗi (chỉ mã đang hoạt động)", "FC-01 – Nuốt âm đuôi ▾")}{field("Ghi chú minh chứng / từ sai", "worked → /wɜːk/")}
<span class="btn p">Xác nhận lỗi</span>
<div class="note">Lỗi cùng mã đang theo dõi → bổ sung ghi chú, không tạo dòng trùng. Đổi trạng thái: Mới ghi nhận → Đang cải thiện → Đã cải thiện (không nhảy cóc), lưu lịch sử.</div>
{table(["Lỗi", "Trạng thái", "Hành động"], [["FC-01", "Mới ghi nhận", '<span class="btn">→ Đang cải thiện</span>']])}</div></div>""")

# 12 Student portal
page("12_student_portal.html", "Cổng học viên", "UC-06 · FR07 · DFD 3.2, 3.4, 4.2 · Học viên chỉ thấy dữ liệu của mình", "STUDENT · Trần B", f"""
<div class="row"><div class="col box"><h3>Lớp & lịch học</h3>IPA-01 · Thứ 2-4 · 19:00 · Link Zoom</div>
<div class="col box"><h3>Bài tập được giao</h3>{table(["Bài tập", "Hạn", "Trạng thái", ""], [["Đọc đoạn /θ/", "05/11", "Đã nộp (1/2)", "Nộp lại"], ["Shadowing 3", "08/11", "Chưa nộp", "Nộp bài"]])}</div></div>
<div class="modal"><h3>Nộp bài: Shadowing 3</h3>{field("Link tệp ghi âm/video trên Google Drive *", "https://drive.google.com/…")}
<span class="btn p">Nộp bài</span><div class="note">Link phải là https Google Drive/Cloud được phép. Quá số lần nộp → từ chối. Nộp sau hạn → ghi nhận "Trễ hạn".</div></div>
<div class="row"><div class="col box"><h3>Feedback đã công bố</h3>Đọc đoạn /θ/ – lần 1: "Âm /θ/ còn…"</div>
<div class="col box"><h3>Tiến độ phát âm</h3>{table(["Nhóm lỗi", "Lỗi", "Trạng thái", "Cập nhật"], [["Phụ âm cuối", "Nuốt âm đuôi", "Đang cải thiện", "30/10"]])}</div></div>
<div class="box"><h3>Gửi yêu cầu hỗ trợ</h3>{field("Loại", "Hỗ trợ học tập ▾")}{field("Nội dung *")}<span class="btn p">Gửi</span> → tạo Care Ticket của chính mình</div>""")

# 13 Error catalog
page("13_error_catalog.html", "Danh mục lỗi phát âm chuẩn hóa", "UC-08 A3 · FR09 · BRULE06 · DFD 2.1 · Chỉ Quản lý được sửa; GV xem", "ADMIN", f"""
<div class="row"><div class="col box"><h3>Nhóm lỗi</h3>{table(["Nhóm", "Trạng thái"], [["Phụ âm cuối", "Hoạt động"], ["Nguyên âm dài/ngắn", "Hoạt động"]])}<span class="btn">+ Nhóm</span></div>
<div class="col box"><h3>Mã lỗi</h3>{table(["Mã", "Tên lỗi", "Nhóm", "Gợi ý luyện tập", "Trạng thái", ""], [["FC-01", "Nuốt âm đuôi", "Phụ âm cuối", "Minimal pairs…", "Hoạt động", "Sửa · Ngừng sử dụng"]])}
<span class="btn p">+ Mã lỗi</span><div class="note">Không có nút Xóa: mã đã dùng chỉ được "Ngừng sử dụng" để giữ lịch sử. Mã lỗi là duy nhất.</div></div></div>""")

# 14 Care ticket
page("14_care_ticket.html", "Chăm sóc học viên – Care Ticket", "UC-09 · FR11 · BRULE07 · DFD 4.2, 4.3", "CSKH (TA: học viên lớp mình; HV: ticket của mình)", f"""
<div class="box">{field("Lọc", "Trạng thái ▾ · Loại ▾ · Ưu tiên ▾ · Phụ trách ▾ · Quá hạn ☐")}
{table(["Mã", "Học viên", "Loại", "Ưu tiên", "Trạng thái", "Phụ trách", "Hạn xử lý"], [["CT7", "Trần B", "Hỗ trợ học tập", "Cao", "Đang xử lý", "Huệ", "02/11 (quá hạn)"], ["CT8", "Lê C", "Chăm sóc định kỳ", "TB", "Mới", "–", "05/11"]])}
<span class="btn p">+ Tạo ticket</span></div>
<div class="row"><div class="col modal"><h3>Tạo ticket</h3>{field("Học viên *", "Tìm học viên ▾")}{field("Loại *", "Chăm sóc định kỳ / Hỗ trợ học tập / Phản hồi chất lượng / Vấn đề dịch vụ")}
{field("Lý do / nội dung *")}{field("Ưu tiên", "Trung bình ▾")}{field("Phụ trách", "▾")}{field("Hạn xử lý")}<span class="btn p">Tạo</span></div>
<div class="col modal"><h3>CT7 – Nhật ký chăm sóc</h3>{table(["Lúc", "Kênh", "Nội dung", "Kết quả"], [["31/10", "Điện thoại", "Hướng dẫn mở link Drive", "Đã xử lý"]])}
{field("Kênh *", "Điện thoại ▾")}{field("Nội dung *")}{field("Kết quả")}{field("Nhu cầu học tập phát sinh")}{field("Kết quả hài lòng (chỉ khi HV thực sự phản hồi)")}
<span class="btn">Ghi nhận</span><span class="btn p">Đóng ticket</span></div></div>""")

# 15 Reports
page("15_reports.html", "Báo cáo tổng hợp", "UC-11 (MVP) · FR13 cơ bản · chỉ hiển thị trên màn hình, không xuất file", "ADMIN", f"""
<div class="box">{field("Khoảng thời gian", "Từ 01/10/2026 → Đến 31/10/2026")}<span class="btn p">Lọc</span></div>
<div class="row"><div class="kpi">Tổng Lead<div class="v">40</div></div><div class="kpi">Đã chuyển đổi<div class="v">14</div></div>
<div class="kpi">Tỷ lệ chuyển đổi<div class="v">35%</div></div><div class="kpi">Tổng học viên<div class="v">64</div></div></div>
<div class="row" style="margin-top:12px"><div class="col box"><h3>Lead theo trạng thái / nguồn</h3>{table(["Trạng thái", "SL"], [["Mới", "12"], ["Đang tư vấn", "8"], ["Đã chuyển đổi", "14"]])}</div>
<div class="col box"><h3>Đăng ký & lớp học</h3>{table(["Chỉ số", "SL"], [["Chờ xếp lớp", "3"], ["Đang học", "58"], ["Lớp đang hoạt động", "5"]])}</div>
<div class="col box"><h3>Học tập & chăm sóc</h3>{table(["Chỉ số", "SL"], [["Bài nộp chờ chấm", "17"], ["Bài nộp trễ hạn", "6"], ["Ticket chưa đóng", "5"]])}</div></div>
<div class="note">Không có dữ liệu trong kỳ → hiển thị 0 / "chưa có dữ liệu phù hợp" (A1). Người không phải ADMIN → từ chối (E1).</div>""")

# index
items = "".join(f"<h3>{g}</h3><ul>" + "".join(f'<li><a href="{f}">{l}</a></li>' for f, l in its) + "</ul>" for g, its in NAV)
page("index.html", "Wireframe tổng thể – Sơ đồ màn hình MVP", "Không gồm màn hình AI (UC-12) và Tái đăng ký (UC-10) – ngoài MVP",
     "Tổng quan", f"""<div class="row"><div class="col box">{items}</div>
<div class="col box"><h3>Điều hướng chính</h3><pre style="font-size:12px;white-space:pre-wrap">
01 Đăng nhập → 02 Dashboard (theo vai trò)
CSKH:   02 → 03 Lead → 04 Chi tiết Lead → [Chuyển đổi] → 06 Student 360°
        02 → 05 Tra cứu HV → 06 Student 360° → 14 Care Ticket
ADMIN:  02 → 07 Khóa/Lớp → 08 Chi tiết lớp → [Kích hoạt]
        02 → 13 Danh mục lỗi · 02 → 15 Báo cáo · Django Admin
TA:     02 → 07 → 08 [Xếp lớp] → 09 Điểm danh
        02 → 10 Bài tập (nháp, theo dõi nộp) → 11 (soạn nháp Feedback)
GV:     02 → 10 Bài tập [Giao bài] → 11 Chấm bài, công bố, ghi lỗi
        → 06 Student 360° (tab Phát âm)
HV:     02 → 12 Cổng học viên (nộp bài, Feedback, tiến độ, gửi hỗ trợ)
</pre></div></div>""")
print("ok", len(list(OUT.glob("*.html"))))
