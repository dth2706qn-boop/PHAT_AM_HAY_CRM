"""
Dữ liệu mẫu để chạy thử trên máy cá nhân (KHÔNG dùng cho môi trường thật).

    python manage.py seed_demo

- Tên học viên/khách hàng/nhân sự hiển thị như tên người thật, không gắn nhãn "demo";
  toàn bộ dùng dải SĐT 0900xxxxxx để phân biệt với dữ liệu thật.
- Không tạo tin nhắn Facebook giả: hộp thư Facebook chỉ chứa tin nhận thật qua webhook.
- Dữ liệu được tạo qua đúng các service nghiệp vụ nên tuân thủ PK/FK/ràng buộc và trạng thái.
- Chạy lại nhiều lần không tạo trùng (nhận biết qua tài khoản demo_admin). Lần chạy đầu
  trên CSDL cũ sẽ đổi các nhãn [DEMO]/(demo) cũ sang tên hiển thị mới (_rename_legacy).
Tài khoản đăng nhập (mật khẩu chung Demo@12345): demo_admin, demo_cskh, demo_gv, demo_ta,
demo_gv_b, demo_ta_b, demo_hv.
"""
import re
from datetime import time, timedelta
from decimal import Decimal

from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

PASSWORD = "Demo@12345"

DEPARTMENT = {"MANAGER": "Ban quản lý", "CSKH": "Chăm sóc khách hàng"}

# username → (mã nhân sự, họ tên hiển thị)
STAFF_PROFILE = {
    "demo_admin": ("QL01", "Trần Minh Quân"),
    "demo_cskh": ("CSKH01", "Phạm Ngọc Hân"),
    "demo_gv": ("GV01", "Nguyễn Hoàng Nam"),
    "demo_ta": ("TA01", "Lê Thu Trang"),
    "demo_gv_b": ("GV02", "Nguyễn Hải Yến"),
    "demo_ta_b": ("TA02", "Vũ Minh Khoa"),
    "demo_gv2": ("GV03", "Bùi Quốc Việt"),
    "demo_nghiviec": ("CSKH02", "Hồ Mỹ Duyên"),
}

# Tên lớp cũ (có nhãn [DEMO]) → tên lớp mới
CLASS_RENAME = {
    "[DEMO] Lớp đang tuyển sinh": "NT-K12 Tối 2-4-6",
    "[DEMO] Lớp đủ sĩ số": "NT-K11 Tối 3-5-7",
    "[DEMO] Lớp đã hoàn thành": "NT-K08 Cuối tuần",
    "[DEMO] Lớp đã hủy": "NT-K10 Sáng Chủ nhật",
}

_HO = ["Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Huỳnh", "Phan", "Vũ", "Võ", "Đặng", "Bùi", "Đỗ", "Hồ", "Ngô", "Dương", "Lý", "Trương", "Đinh", "Mai", "Tạ"]
_DEM = ["Minh", "Ngọc", "Thanh", "Gia", "Bảo", "Khánh", "Hoài", "Quốc", "Thu", "Anh", "Đức", "Phương", "Tuấn", "Mỹ", "Hải", "Thảo"]
_TEN = ["An", "Bình", "Châu", "Duy", "Giang", "Hà", "Hân", "Huy", "Khoa", "Lan", "Linh", "Long", "Mai", "My", "Nam", "Nhi",
        "Phúc", "Quân", "Tâm", "Thư", "Trang", "Tú", "Uyên", "Vy", "Yến", "Khang", "Ngân", "Sơn", "Tiến", "Hưng", "Nhung"]


def person_name(phone):
    """Họ tên tiếng Việt cố định theo SĐT (chạy lại vẫn ra cùng tên)."""
    n = int(re.sub(r"\D", "", phone) or 0)
    h = (n * 2654435761 + 97) % 4294967296  # trộn số để SĐT liền nhau ra tên khác hẳn nhau
    return f"{_HO[h % len(_HO)]} {_DEM[(h >> 8) % len(_DEM)]} {_TEN[(h >> 16) % len(_TEN)]}"


class Command(BaseCommand):
    help = "Tạo dữ liệu mẫu (24 bảng) để chạy thử giao diện theo vai trò."

    def _staff(self, username, name, code, staff_type, group, superuser=False):
        from apps.accounts.models import Staff

        code, name = STAFF_PROFILE.get(username, (code, name))
        user = User.objects.create_user(username=username, password=PASSWORD, is_staff=superuser, is_superuser=superuser,
                                        first_name=name)
        user.groups.add(Group.objects.get(name=group))
        return Staff.objects.create(user=user, staff_code=code, staff_name=name, staff_type=staff_type,
                                    department=DEPARTMENT.get(staff_type, "Đào tạo"), hire_date=timezone.localdate() - timedelta(days=200))

    def _ensure_course_catalog(self, *, admin, cskh, gv, ta):
        """Bổ sung danh mục khóa học thật và dữ liệu học tập demo, có thể chạy lặp lại.

        Nội dung khóa/lộ trình được đối chiếu website Phát Âm Hay ngày 18/11/2026.
        """
        from apps.accounts.services import provision_student_account
        from apps.learning import services as learn
        from apps.learning.models import Assignment, AssignmentRecipient
        from apps.students.models import Student
        from apps.training import services as train
        from apps.training.models import Class, Course, Lesson, Session
        from django.contrib.auth.models import User

        today = timezone.localdate()
        # Adult pages publish 60 classroom hours but do not consistently state
        # the number of sessions. 40 x 90 minutes is a temporary conversion only.
        catalog = [
            {
                "key": "ADULT-A1", "legacy": "[DEMO] IPA Foundation", "name": "Phát Âm Nền Tảng",
                "category": "ADULT", "level": "A1 – A2", "duration": 40, "fee": "0",
                "description": "Dành cho người mới bắt đầu. Website công bố 60 giờ học trên lớp và 2–3 giờ tự luyện mỗi tuần; số buổi chưa được nêu rõ. Tạm quy đổi 40 buổi x 90 phút, chưa phải lịch chính thức. Học IPA, khẩu hình, cụm từ/câu ngắn, lồng tiếng tốc độ chậm và hội thoại đời sống. Học phí: liên hệ tư vấn.",
                "lessons": [
                    ("Làm quen IPA và hệ thống âm", "Luyện nhuần nhuyễn bảng IPA; nhận diện nguyên âm, phụ âm và cách đọc phiên âm.", "Luyện IPA, nghe – nhận diện âm và đọc từ mẫu."),
                    ("Khẩu hình và vị trí cấu âm", "Học kỹ khẩu hình của từng âm; điều khiển môi, lưỡi và hàm.", "Quan sát khẩu hình, luyện cặp âm dễ nhầm và ghi âm tự kiểm tra."),
                    ("Cụm từ và câu ngắn", "Luyện cụm từ và câu ngắn; trung bình khoảng 10 câu mỗi buổi với phát âm và ngữ điệu chuẩn.", "Đọc câu ngắn, đánh dấu trọng âm và ngắt nghỉ."),
                    ("Lồng tiếng tốc độ chậm", "Lồng tiếng các đoạn phim ngắn có tốc độ vừa chậm.", "Nghe mẫu, shadowing và ghi âm đoạn lồng tiếng ngắn."),
                    ("Hội thoại chủ đề đời sống", "Luyện hội thoại với bạn cùng lớp về chủ đề đời sống.", "Thực hành hội thoại theo cặp và nhận phản hồi."),
                ],
            },
            {
                "key": "ADULT-A2B1", "name": "Phát Âm Trung Cấp", "category": "ADULT",
                "level": "A2 – B1", "duration": 40, "fee": "0",
                "description": "Dành cho học viên đã có nền tảng. Website công bố 60 giờ học trên lớp và 2–3 giờ tự luyện mỗi tuần; số buổi chưa được nêu rõ. Tạm quy đổi 40 buổi x 90 phút, chưa phải lịch chính thức. Trọng tâm IPA, khẩu hình, từ vựng theo âm, lồng tiếng tốc độ vừa và hội thoại đời sống. Học phí: liên hệ tư vấn.",
                "lessons": [
                    ("Ôn luyện IPA", "Củng cố IPA và khả năng nhận diện âm trong từ vựng thông dụng.", "Luyện nghe – đọc IPA và phân biệt cặp âm."),
                    ("Khẩu hình các âm", "Học kỹ khẩu hình của từng âm để điều chỉnh vị trí cấu âm.", "Luyện từng âm, ghi âm và sửa lỗi phát âm."),
                    ("Từ vựng ứng dụng theo âm", "Luyện các từ thường dùng hằng ngày liên quan tới âm vừa học.", "Tạo danh sách từ, luyện từ trong cụm và câu."),
                    ("Lồng tiếng tốc độ vừa", "Lồng tiếng các đoạn phim ngắn có tốc độ vừa phải.", "Shadowing, chia câu theo nhịp và thu âm."),
                    ("Hội thoại đời sống", "Luyện hội thoại với bạn cùng lớp về chủ đề đời sống.", "Thực hành hội thoại theo tình huống thực tế."),
                ],
            },
            {
                "key": "ADULT-B1B2", "name": "Phát Âm Cao Cấp", "category": "ADULT",
                "level": "B1 – B2", "duration": 40, "fee": "0",
                "description": "Dành cho học viên đã có nền tảng phát âm khá. Website công bố 60 giờ học trên lớp và 2–3 giờ tự luyện mỗi tuần; số buổi chưa được nêu rõ. Tạm quy đổi 40 buổi x 90 phút, chưa phải lịch chính thức. Trọng tâm IPA, khẩu hình, đoạn văn 200–250 chữ, lồng tiếng nhanh và hội thoại đời sống/kinh doanh/học thuật. Học phí: liên hệ tư vấn.",
                "lessons": [
                    ("Tinh chỉnh IPA và khẩu hình", "Luyện nhuần nhuyễn IPA và khẩu hình các âm khó.", "Đọc từ/cụm từ nâng cao, tự đánh giá độ chính xác."),
                    ("Đoạn văn và hội thoại dài", "Luyện đoạn văn ngắn khoảng 200–250 chữ và hội thoại.", "Đọc diễn cảm, đánh dấu trọng âm và nhóm ý."),
                    ("Lồng tiếng tốc độ vừa và nhanh", "Lồng tiếng phim hoạt hình, bài diễn văn hoặc TED Talk ở tốc độ vừa và nhanh.", "Nghe mẫu, shadowing và thu âm sản phẩm."),
                    ("Hội thoại đời sống và công việc", "Luyện hội thoại về đời sống, kinh doanh hoặc học thuật.", "Thực hành thảo luận và trình bày quan điểm."),
                    ("Tổng hợp và đánh giá", "Tích hợp IPA, độ rõ âm, nối âm, ngữ điệu và độ lưu loát.", "Ghi âm bài nói tổng hợp và tự đối chiếu tiêu chí."),
                ],
            },
            {
                "key": "ADULT-B2C1", "legacy": "[DEMO] Fluency", "name": "Nói Tự Nhiên và Lưu Loát",
                "category": "ADULT", "level": "B2 – C1", "duration": 40, "fee": "0",
                "description": "Khóa B2–C1 học trực tuyến qua Zoom. Website công bố 6 module: nhịp điệu/ngữ điệu, trọng âm, nối âm/nói lướt, kể chuyện/biểu đạt cảm xúc, giao tiếp thực chiến, giữ bình tĩnh/luyện tổng hợp. Website không nêu số buổi; tạm quy đổi 40 buổi x 90 phút, chưa phải lịch chính thức. Học phí: liên hệ tư vấn.",
                "lessons": [
                    ("Module 1 – Nhịp điệu và ngữ điệu nền", "Ngắt câu đúng chỗ; phân biệt từ cần nhấn và từ chức năng; ngữ điệu xuống bậc thang.", "Luyện đọc câu theo nhịp và ngữ điệu."),
                    ("Module 2 – Trọng âm và cách nhấn giọng", "Trọng âm từ ghép, tên riêng, số, viết tắt; nhấn theo thông tin mới, cảm xúc, đối lập và phủ định.", "Luyện hội thoại gặp gỡ, họp hành và phỏng vấn."),
                    ("Module 3 – Nối âm và nói lướt", "Nối phụ âm – nguyên âm, nguyên âm – nguyên âm; nói lướt và nhận diện hiện tượng nuốt âm.", "Shadowing câu nói tự nhiên và thu âm."),
                    ("Module 4 – Kể chuyện và biểu đạt cảm xúc", "Kể chuyện theo bốn bước; dùng ngữ điệu thể hiện vui, buồn, bất ngờ và mỉa mai.", "Luyện với bài hát và hội thoại có kịch bản."),
                    ("Module 5 – Giao tiếp thực chiến", "Small talk, xử lý tình huống họp online, góp ý lịch sự và trao đổi các vấn đề khó.", "Đóng vai tình huống công việc và đời sống."),
                    ("Module 6 – Giữ bình tĩnh và luyện tổng hợp", "Bài tập thở, vận động ngắn, shadowing, nhập vai và phản xạ nhanh.", "Thực hành nói tổng hợp theo tình huống."),
                ],
            },
            {
                "key": "KIDS-CAMBRIDGE", "name": "Luyện CAMBRIDGE và Phát Âm cho bé",
                "category": "CHILDREN", "level": "Starters (Pre-A1) – Movers (A1) – Flyers (A2)",
                "duration": 156, "fee": "0",
                "description": "Lộ trình Cambridge Starters, Movers, Flyers kết hợp phát âm chuẩn Mỹ; website công bố 3 buổi/tuần trong 1 năm. 156 buổi là phép tính tạm từ 3 x 52 tuần, lịch thực tế theo khai giảng. Lộ trình gồm nền tảng Kid’s Box, làm quen định dạng thi và luyện đề thực chiến. Học phí: liên hệ tư vấn.",
                "lessons": [
                    ("Chặng 1 – Nền tảng", "Học theo Kid’s Box, xây từ vựng, ngữ pháp và bốn kỹ năng một cách tự nhiên, chưa ép dạng đề.", "Học từ vựng, ngữ pháp, nghe – nói – đọc – viết và phát âm hằng tuần."),
                    ("Chặng 2 – Làm quen định dạng thi", "Tiếp xúc dạng bài thi thật: nghe điền tranh, đọc – nối, viết theo mẫu và nói theo chủ đề.", "Luyện từng dạng bài theo cấp độ Starters, Movers hoặc Flyers."),
                    ("Chặng 3 – Luyện đề thực chiến", "Làm đề thi thử đúng thời gian; chữa lỗi từng kỹ năng và luyện phản xạ Speaking.", "Thi thử, chữa đề và luyện nói theo chủ đề."),
                ],
            },
            {
                "key": "KIDS-A1", "name": "Phát Âm Level A1", "category": "CHILDREN",
                "level": "A1 · 7–8 tuổi", "duration": 40, "fee": "0",
                "description": "Junior Pronunciation A1: 40 buổi x 90 phút (60 giờ), giáo trình Phát Âm Hay biên soạn, lớp Zoom 8–10 bé. Nội dung theo 7 giai đoạn được công bố trên website. Học phí: liên hệ tư vấn.",
                "lessons": [
                    ("Giai đoạn 1 – Nhập môn (buổi 1–2)", "Làm quen lớp học, tên và âm của 26 chữ cái, số đếm và mẫu câu chào hỏi cơ bản.", "Trò chơi chữ cái, số đếm và chào hỏi."),
                    ("Giai đoạn 2 – Hệ thống nguyên âm (buổi 3–18)", "Khẩu hình miệng, phân biệt cặp âm dễ nhầm, từ vựng theo chủ đề, mẫu câu và bước đầu ghép âm đọc từ.", "Luyện nguyên âm, minimal pairs và blending."),
                    ("Giai đoạn 3 – Kiểm tra giữa khóa (buổi 19–20)", "Đánh giá kiến thức nửa đầu khóa; giáo viên phản hồi cá nhân cho từng học sinh.", "Kiểm tra nghe – đọc và coaching 1-1."),
                    ("Giai đoạn 4 – Nền tảng phụ âm (buổi 21–22)", "Phân biệt nguyên âm – phụ âm và khái niệm âm hữu thanh, vô thanh.", "Nhận diện và luyện phụ âm cơ bản."),
                    ("Giai đoạn 5 – Hệ thống phụ âm (buổi 23–37)", "Luyện từng cặp phụ âm theo vị trí cấu âm, từ vựng theo chủ đề, ghép âm đọc câu và ôn tập định kỳ.", "Luyện phụ âm, từ vựng chủ đề và câu ngắn."),
                    ("Giai đoạn 6 – Kiểm tra cuối khóa (buổi 38–39)", "Đánh giá toàn diện, trả kết quả và định hướng học tiếp cùng phụ huynh.", "Kiểm tra nghe, đọc từ, đọc câu và phản hồi."),
                    ("Giai đoạn 7 – Lễ tốt nghiệp (buổi 40)", "Tổng kết khóa học, trao chứng nhận và biểu diễn cuối khóa cùng phụ huynh.", "Trình bày sản phẩm phát âm cuối khóa."),
                ],
            },
            {
                "key": "KIDS-A2", "name": "Phát Âm Level A2", "category": "CHILDREN",
                "level": "A2 · 8–12 tuổi", "duration": 40, "fee": "0",
                "description": "Junior Pronunciation A2: 40 buổi x 90 phút (60 giờ), tham khảo Pronunciation Pairs – Cambridge University Press. Trọng tâm IPA, nối âm, trọng âm, ngữ điệu và lồng tiếng/chủ đề khoa học. Học phí: liên hệ tư vấn.",
                "lessons": [
                    ("Giai đoạn 1 – Nguyên âm và trọng âm (buổi 1–12)", "Làm quen IPA; phân biệt /i/–/ɪ/, /ə/–/ʌ/, /ɑ/–/ɔ/; luyện nhấn âm, ngữ điệu và ngắt nhóm từ.", "Luyện nguyên âm, trọng âm và đọc câu dài."),
                    ("Giai đoạn 2 – Ôn tập giữa khóa (buổi 13–15)", "Tổng ôn nguyên âm; kiểm tra nghe, đọc từ, đọc câu và trả lời câu hỏi ngắn.", "Bài kiểm tra giữa khóa và phiếu đánh giá."),
                    ("Giai đoạn 3 – Phụ âm và nối âm (buổi 16–30)", "Phân biệt p/b, t/d, s/z, θ/ð, r/l; luyện Flap T, đuôi -s/-es, -ed và nối âm.", "Luyện phụ âm, ending sounds và lồng tiếng chủ đề khoa học."),
                    ("Giai đoạn 4 – Ngữ điệu và nhấn câu (buổi 31–35)", "Ngữ điệu câu hỏi Yes/No, câu kể, câu cảm thán; nhấn câu, nối âm và ngắt nhóm.", "Đọc hội thoại dài và luyện ngữ điệu theo ngữ cảnh."),
                    ("Giai đoạn 5 – Tổng ôn cuối khóa (buổi 36–40)", "Luyện đề, kiểm tra cuối khóa, tổng kết và trao chứng nhận.", "Bài kiểm tra tổng hợp và trình bày sản phẩm."),
                ],
            },
            {
                "key": "KIDS-B1", "name": "Phát Âm Level B1", "category": "CHILDREN",
                "level": "B1 · 9–14 tuổi", "duration": 40, "fee": "8900000",
                "description": "Junior Pronunciation B1: 40 buổi x 90 phút (60 giờ), 8–10 học viên/lớp, có coaching 1-1. Website đang hiển thị học phí ưu đãi 8.900.000đ; mức giá có thể thay đổi theo thời điểm. Lộ trình 6 giai đoạn.",
                "lessons": [
                    ("Giai đoạn 1 – Nhịp điệu và nhóm ý (buổi 1–8)", "Trọng âm từ, nhịp điệu câu, thought groups, ngắt hơi, từ nội dung/từ chức năng và nối phụ âm – nguyên âm.", "Luyện đọc truyện ngắn theo nhịp và nhóm ý."),
                    ("Giai đoạn 2 – Nguyên âm và kiểm tra giữa khóa (buổi 9–16)", "Nguyên âm ngắn/dài, nguyên âm mở và nguyên âm đôi; ôn tập, kiểm tra giữa khóa và coaching 1-1.", "Nghe phân biệt âm, đọc từ/câu và nhận phản hồi."),
                    ("Giai đoạn 3 – Phụ âm khó và đuôi (buổi 17–28)", "Đuôi -ed, -s/-es; các cặp âm θ/ð, tʃ/dʒ, ʃ/ʒ và Dark L; từ vựng theo chủ đề.", "Luyện âm khó trong chủ đề khoa học, sức khỏe, an toàn và tin tức."),
                    ("Giai đoạn 4 – Nối âm và cụm phụ âm (buổi 29–33)", "Nối nguyên âm – nguyên âm, nối đồng âm; cụm phụ âm /spl/, /str/, /ks/, /mpt/, /nθ/.", "Luyện cụm phụ âm và tăng tốc độ nói nhưng giữ rõ nghĩa."),
                    ("Giai đoạn 5 – Ngữ điệu và tổng ôn (buổi 34–38)", "Ngữ điệu cơ bản/nâng cao, tổng ôn qua chủ đề tích hợp và đọc diễn cảm.", "Đọc hội thoại dài, bài nói học thuật và thuyết trình."),
                    ("Giai đoạn 6 – Kiểm tra cuối khóa (buổi 39–40)", "Kiểm tra nghe, đọc từ, đọc câu, đoạn văn và phỏng vấn; tổng kết, trao chứng nhận.", "Bài đánh giá cuối khóa và trình bày sản phẩm."),
                ],
            },
        ]

        # Rename the two old generic demo courses in-place so their existing
        # classes/enrollments/attendance/history remain connected.
        for item in catalog:
            legacy = item.get("legacy")
            if legacy:
                old = Course.objects.filter(course_name=legacy).first()
                if old and not Course.objects.filter(course_name=item["name"]).exclude(pk=old.pk).exists():
                    old.course_name = item["name"]
                    old.category = item["category"]
                    old.level = item["level"]
                    old.duration = item["duration"]
                    old.tuition_fee = item["fee"]
                    old.description = item["description"]
                    old.save()

        for item in catalog:
            course, _ = Course.objects.get_or_create(
                course_name=item["name"],
                defaults={"category": item["category"], "level": item["level"],
                          "duration": item["duration"], "tuition_fee": item["fee"],
                          "description": item["description"], "course_status": "ACTIVE"},
            )
            # Existing real course records are preserved; only repair a missing
            # category needed by the current course form/filter.
            if course.category is None:
                course.category = item["category"]
                course.save(update_fields=["category", "updated_at"])
            lessons = []
            for number, (title, objectives, content) in enumerate(item["lessons"], start=1):
                lesson, _ = Lesson.objects.get_or_create(
                    course=course, lesson_number=number,
                    defaults={"title": title, "objectives": objectives, "content": content,
                              "preparation": "Chuẩn bị tai nghe, thiết bị có micro và không gian yên tĩnh; xem lại nội dung buổi trước.",
                              "estimated_minutes": 90 if item["category"] == "CHILDREN" else None,
                              "lesson_status": "ACTIVE"},
                )
                lessons.append(lesson)

            # Reuse existing demo classes where possible; do not detach historical records.
            class_obj = (course.classes.filter(staff_assignments__staff__user__username__startswith="demo_")
                         .order_by("class_id").first())
            if class_obj is None:
                class_obj = Class.objects.create(
                    course=course, class_name=item["key"],
                    start_date=today - timedelta(days=7), end_date=today + timedelta(days=70),
                    min_capacity=5, max_capacity=10, class_status="PLANNED",
                )
            else:
                # DFD capacity is always bounded: 5–10 learners per class.
                changed = []
                if class_obj.min_capacity < 5:
                    class_obj.min_capacity = 5
                    changed.append("min_capacity")
                if class_obj.max_capacity > 10:
                    class_obj.max_capacity = 10
                    changed.append("max_capacity")
                if class_obj.max_capacity < class_obj.min_capacity:
                    class_obj.max_capacity = 10
                    changed.append("max_capacity")
                if changed:
                    class_obj.save(update_fields=[*changed, "updated_at"])

            # Chỉ phân công khi lớp chưa có GV/TA đang phụ trách – không ghi đè
            # phân công đã đổi (xem _distribute_staff).
            if not class_obj.staff_assignments.filter(assignment_role="TEACHER", assignment_status="ACTIVE").exists():
                train.assign_staff(class_obj=class_obj, staff=gv, assignment_role="TEACHER", performed_by=admin.user)
            if not class_obj.staff_assignments.filter(assignment_role="TEACHING_ASSISTANT", assignment_status="ACTIVE").exists():
                train.assign_staff(class_obj=class_obj, staff=ta, assignment_role="TEACHING_ASSISTANT", performed_by=admin.user)
            # GV/TA đang phụ trách lớp này (có thể là cặp B sau _distribute_staff).
            class_teacher = class_obj.staff_assignments.filter(
                assignment_role="TEACHER", assignment_status="ACTIVE").select_related("staff__user").first().staff
            class_ta = class_obj.staff_assignments.filter(
                assignment_role="TEACHING_ASSISTANT", assignment_status="ACTIVE").select_related("staff__user").first().staff

            # Ensure three linked sessions exist (first completed, two upcoming).
            for number in range(1, 4):
                session = Session.objects.filter(class_obj=class_obj, session_number=number).first()
                if session is None:
                    base_date = class_obj.start_date or today
                    session_date = base_date + timedelta(days=(number - 1) * 7)
                    session = Session(
                        class_obj=class_obj, session_number=number, session_date=session_date,
                        start_time=time(19, 0), end_time=time(20, 30),
                        meeting_link=f"https://meet.google.com/pah-{class_obj.pk:03d}-buoi-{number:02d}",
                        session_status="COMPLETED" if session_date < today else "SCHEDULED",
                        lesson=lessons[min(number - 1, len(lessons) - 1)],
                    )
                    train.save_session(session=session, performed_by=admin.user)
                elif session.lesson_id is None:
                    session.lesson = lessons[min(number - 1, len(lessons) - 1)]
                    session.save(update_fields=["lesson"])

            # Demo lớp tuân thủ sĩ số DFD: tối thiểu 5, tối đa 10 học viên.
            enrollment = class_obj.enrollments.exclude(enrollment_status="CANCELLED").select_related("student").order_by("enrollment_id").first()
            if enrollment is None:
                student = Student.objects.create(
                    full_name=person_name(f"09000008{len(item['key']):02d}{catalog.index(item)+1:02d}"),
                    phone=f"09000008{len(item['key']):02d}{catalog.index(item)+1:02d}",
                    contact_preference="ZALO",
                )
                enrollment = train.create_enrollment(student=student, course=course, performed_by=cskh.user)
                train.confirm_payment(enrollment=enrollment, performed_by=cskh.user)
                train.confirm_enrollment(enrollment=enrollment, performed_by=cskh.user)
                train.place_in_class(enrollment=enrollment, class_obj=class_obj, performed_by=cskh.user)

            if class_obj.class_status in ("PLANNED", "WAITING", "OPEN", "IN_PROGRESS"):
                while class_obj.headcount < class_obj.min_capacity and class_obj.headcount < class_obj.max_capacity:
                    idx = class_obj.headcount + 1
                    student = Student.objects.create(
                        full_name=person_name(f"09009{class_obj.pk:04d}{idx:03d}"),
                        phone=f"09009{class_obj.pk:04d}{idx:03d}",
                        contact_preference="ZALO",
                    )
                    extra = train.create_enrollment(student=student, course=course, performed_by=cskh.user)
                    train.confirm_payment(enrollment=extra, performed_by=cskh.user)
                    train.confirm_enrollment(enrollment=extra, performed_by=cskh.user)
                    train.place_in_class(enrollment=extra, class_obj=class_obj, performed_by=cskh.user)

            if class_obj.class_status in ("PLANNED", "WAITING"):
                train.open_class(class_obj=class_obj, performed_by=admin.user)
                train.change_class_status(class_obj=class_obj, new_status="IN_PROGRESS", performed_by=admin.user)
            enrollment.refresh_from_db()

            # Give one learner a login per course so each portal/course path can be tested.
            if not enrollment.student.user_id:
                base_username = "demo_hv_" + item["key"].lower().replace("-", "_")
                username = base_username
                suffix = 2
                while User.objects.filter(username=username).exists():
                    username = f"{base_username}_{suffix}"
                    suffix += 1
                provision_student_account(student=enrollment.student, username=username,
                                          password=PASSWORD, performed_by=cskh.user)

            # A linked published assignment and one submitted work sample per course.
            assignment_title = f"{item['name']} – Bài luyện tập 01"
            assignment = Assignment.objects.filter(class_obj=class_obj, title=assignment_title).first()
            if assignment is None:
                assignment = learn.save_assignment(
                    assignment=Assignment(
                        class_obj=class_obj, lesson=lessons[0], title=assignment_title,
                        description="Bài luyện Shadowing: nghe đoạn mẫu, nói nhại theo để luyện phát âm, trọng âm, nối âm và ngữ điệu.",
                        instructions="1. Nghe kỹ audio/video mẫu do giáo viên cung cấp.\n2. Nghe từng câu và nói nhại theo (shadowing), cố gắng bắt chước cách phát âm, trọng âm, nối âm và tốc độ.\n3. Luyện lại nhiều lần; sau đó tự nói lại toàn đoạn.\n4. Quay video hoặc ghi âm phần nói của chính bạn và gửi đường dẫn cho giáo viên.",
                        expected_output="01 video hoặc file ghi âm phần bạn thực hành shadowing (khoảng 1–3 phút, nghe rõ giọng). Không nộp link video mẫu thay cho bài nói của bạn.",
                        grading_criteria="Độ chính xác các âm; trọng âm và ngữ điệu; nối âm; độ lưu loát; mức độ bám sát mẫu và sự tiến bộ qua các lần luyện.",
                        due_at=timezone.now() + timedelta(days=7),
                        allow_resubmission=True, max_attempts=3,
                    ),
                    performed_by=class_teacher.user,
                )
            assignment.lesson = assignment.lesson or lessons[0]
            if assignment.session_id is None:
                assignment.session = class_obj.sessions.filter(session_number=1).first()
            assignment.description = "Bài luyện Shadowing: nghe đoạn mẫu, nói nhại theo để luyện phát âm, trọng âm, nối âm và ngữ điệu."
            assignment.instructions = ("1. Nghe kỹ audio/video mẫu do giáo viên cung cấp.\n"
                "2. Nghe từng câu và nói nhại theo (shadowing), cố gắng bắt chước cách phát âm, trọng âm, nối âm và tốc độ.\n"
                "3. Luyện lại nhiều lần; sau đó tự nói lại toàn đoạn.\n"
                "4. Quay video hoặc ghi âm phần nói của chính bạn và gửi đường dẫn cho giáo viên.")
            assignment.expected_output = "01 video hoặc file ghi âm phần bạn thực hành shadowing (khoảng 1–3 phút, nghe rõ giọng). Không nộp link video mẫu thay cho bài nói của bạn."
            assignment.grading_criteria = "Độ chính xác các âm; trọng âm và ngữ điệu; nối âm; độ lưu loát; mức độ bám sát mẫu và sự tiến bộ qua các lần luyện."
            assignment.save(update_fields=["lesson", "session", "description", "instructions", "expected_output", "grading_criteria"])
            if assignment.assignment_status == "DRAFT":
                learn.publish_assignment(assignment=assignment, performed_by=class_teacher.user)
            else:
                learn.sync_recipients(assignment=assignment, performed_by=class_teacher.user)
            draft_title = f"{item['name']} – Bài luyện tập 02 (nháp)"
            if not Assignment.objects.filter(class_obj=class_obj, title=draft_title).exists():
                learn.save_assignment(
                    assignment=Assignment(
                        class_obj=class_obj, lesson=lessons[min(1, len(lessons) - 1)],
                        title=draft_title,
                        description="Bài tập mẫu đang ở trạng thái nháp, chưa hiển thị cho học viên.",
                        instructions="Giáo viên bổ sung hướng dẫn cụ thể trước khi giao bài.",
                        expected_output="Sản phẩm học viên cần nộp sẽ được xác định trước khi giao.",
                        grading_criteria="Tiêu chí đánh giá sẽ được giáo viên hoàn thiện.",
                        due_at=timezone.now() + timedelta(days=10),
                    ),
                    performed_by=class_teacher.user,
                )
            recipient = AssignmentRecipient.objects.filter(assignment=assignment, enrollment=enrollment).first()
            if recipient and not recipient.submissions.exists() and enrollment.student.user_id:
                learn.submit(recipient=recipient, performed_by=enrollment.student.user,
                             submission_content="Em đã hoàn thành bài luyện tập và gửi phần ghi âm/nội dung thực hành.")

            # Populate attendance for completed demo sessions without duplicating records.
            for session in class_obj.sessions.filter(session_date__lt=today):
                if not session.attendances.filter(enrollment=enrollment).exists() and enrollment.enrollment_status == "ACTIVE":
                    train.record_attendance(session=session, enrollment=enrollment, status="PRESENT", performed_by=class_ta.user,
                                            notes="Đi học đầy đủ.")

        self.stdout.write(self.style.SUCCESS("Đã đồng bộ 8 khóa học, chương trình bài học, lớp học, lịch học, học viên, bài tập và bài nộp."))

    # ------------------------------------------------------------------
    # Kịch bản kiểm thử nghiệp vụ (chạy lặp lại không tạo trùng)
    # ------------------------------------------------------------------
    # Lớp giao cho cặp GV/TA thứ hai để demo "GV/TA chỉ thấy lớp của mình".
    TEAM_B_CLASSES = ("KIDS-A1", "KIDS-A2", "KIDS-B1", "KIDS-CAMBRIDGE", "NT-K11 Tối 3-5-7")

    def _distribute_staff(self, *, admin, gv, ta):
        """Chia lớp demo cho 2 cặp GV/TA (idempotent).

        demo_gv/demo_ta giữ các lớp còn lại; demo_gv_b/demo_ta_b phụ trách
        TEAM_B_CLASSES. Phân công cũ được chuyển sang INACTIVE (không xóa) để
        giữ lịch sử CLASS_STAFF.
        """
        from apps.training import services as train
        from apps.training.models import Class
        gv_b = self._ensure_staff("demo_gv_b", "Nguyễn Hải Yến", "GV02", "TEACHER", "TEACHER")
        ta_b = self._ensure_staff("demo_ta_b", "Vũ Minh Khoa", "TA02", "TEACHING_ASSISTANT", "TA")
        pairs = ((gv, gv_b, "TEACHER"), (ta, ta_b, "TEACHING_ASSISTANT"))
        for cls in Class.objects.filter(class_name__in=self.TEAM_B_CLASSES).exclude(class_status__in=("COMPLETED", "CANCELLED")):
            for old_staff, new_staff, role in pairs:
                for cs in cls.staff_assignments.filter(staff=old_staff, assignment_role=role, assignment_status="ACTIVE"):
                    train.end_staff_assignment(class_staff=cs, performed_by=admin.user)
                if not cls.staff_assignments.filter(staff=new_staff, assignment_role=role, assignment_status="ACTIVE").exists():
                    train.assign_staff(class_obj=cls, staff=new_staff, assignment_role=role, performed_by=admin.user)

    def _rename_legacy(self):
        """Đổi nhãn [DEMO]/(demo) của dữ liệu mẫu cũ sang tên hiển thị mới (idempotent).

        Chỉ cập nhật cột văn bản hiển thị; không xóa bản ghi nghiệp vụ. Riêng tin nhắn
        Facebook giả (is_demo=True) được xóa vì không phải tin nhận thật từ Fanpage.
        Học viên/khách hàng chỉ đổi tên khi thuộc dải SĐT mẫu 0900xxxxxx.
        """
        from django.db.models import Value
        from django.db.models.functions import Replace

        from apps.accounts.models import Staff
        from apps.care.models import CareTicket, Message
        from apps.crm.models import (ConsultationLog, FacebookInboundMessage, FacebookOutboundMessage, Lead,
                                     PlacementAssessment, PlacementAssessmentHistory)
        from apps.learning.models import Assignment, Submission
        from apps.students.models import Student
        from apps.training.models import Attendance, Class, Course, Session

        old_names = {}
        for staff in Staff.objects.select_related("user").filter(user__username__in=STAFF_PROFILE):
            code, name = STAFF_PROFILE[staff.user.username]
            if staff.staff_name != name:
                old_names[staff.staff_name] = name
            if (staff.staff_code, staff.staff_name, staff.department) != (code, name, DEPARTMENT.get(staff.staff_type, "Đào tạo")):
                staff.staff_code, staff.staff_name = code, name
                staff.department = DEPARTMENT.get(staff.staff_type, "Đào tạo")
                staff.save(update_fields=["staff_code", "staff_name", "department", "updated_at"])
            if staff.user.first_name != name:
                staff.user.first_name = name
                staff.user.save(update_fields=["first_name"])
        for old, new in old_names.items():
            PlacementAssessmentHistory.objects.filter(note__contains=old).update(note=Replace("note", Value(old), Value(new)))

        for old, new in CLASS_RENAME.items():
            if not Class.objects.filter(class_name=new).exists():
                Class.objects.filter(class_name=old).update(class_name=new)
        for cls in Class.objects.filter(class_name__startswith="[DEMO] "):
            new = cls.class_name[len("[DEMO] "):]
            if not Class.objects.filter(class_name=new).exists():
                Class.objects.filter(pk=cls.pk).update(class_name=new)

        tag = re.compile(r"\s*\((?:demo)[^)]*\)", re.I)
        generic = re.compile(r"^Học viên(?: demo)?\b", re.I)
        for model in (Student, Lead):
            qs = model.objects.filter(phone__startswith="0900")
            for obj in (qs.select_related("user") if model is Student else qs):
                name = tag.sub("", obj.full_name).strip()
                if generic.match(name):
                    name = person_name(obj.phone)
                if name != obj.full_name:
                    model.objects.filter(pk=obj.pk).update(full_name=name)
                    obj.full_name = name
                if model is Student and obj.user_id and obj.user.first_name != obj.full_name:
                    obj.user.first_name = obj.full_name
                    obj.user.save(update_fields=["first_name"])

        for course in Course.objects.filter(description__icontains="demo"):
            d = (course.description.replace("Dữ liệu demo tạm quy đổi 40 buổi x 90 phút để kiểm thử, không phải lịch chính thức.",
                                             "Tạm quy đổi 40 buổi x 90 phút, chưa phải lịch chính thức.")
                 .replace("dữ liệu demo tạm quy đổi 40 buổi x 90 phút để kiểm thử, không phải lịch chính thức.",
                          "tạm quy đổi 40 buổi x 90 phút, chưa phải lịch chính thức.")
                 .replace("phép tính demo", "phép tính tạm"))
            Course.objects.filter(pk=course.pk).update(description=d)

        strip = [(ConsultationLog, "content"), (ConsultationLog, "result"), (Session, "notes"), (Attendance, "notes"),
                 (Assignment, "title"), (Submission, "submission_content"), (Message, "content"),
                 (CareTicket, "title"), (CareTicket, "description")]
        for model, field in strip:
            model.objects.filter(**{f"{field}__contains": "[DEMO] "}).update(
                **{field: Replace(field, Value("[DEMO] "), Value(""))})
        Session.objects.filter(notes="Lịch học minh họa; giờ học thực tế theo lịch khai giảng.").update(notes=None)
        Assignment.objects.filter(title="Bài tập sắp đến hạn").update(title="Luyện âm cuối – đọc 5 câu")
        Assignment.objects.filter(title="Shadowing – bài tập đã quá hạn").update(title="Shadowing hội thoại ngắn")
        Assignment.objects.filter(title="Bài nháp chưa giao").update(title="Bài luyện tập bổ sung (nháp)")
        Submission.objects.filter(submission_content="Bài shadowing của em.").update(submission_content="Bài shadowing của em ạ.")
        for t in CareTicket.objects.filter(description__contains=" – dữ liệu demo kiểm thử quy trình xử lý."):
            CareTicket.objects.filter(pk=t.pk).update(description=f"Học viên gửi yêu cầu: {t.title.lower()}.")
        for old, new in (("DEMO-SHADOW", "1pah-shadowing-hoithoai"), ("DEMO-1/", "1pah-doc-doan-van-lan1/"),
                         ("DEMO-2/", "1pah-doc-doan-van-lan2/")):
            Submission.objects.filter(file_url__contains=old).update(file_url=Replace("file_url", Value(old), Value(new)))
        PlacementAssessment.objects.filter(audio_url__contains="DEMO-AUDIO").update(
            audio_url="https://drive.google.com/file/d/1pah-danh-gia-dau-vao/view")

        # Tin nhắn Facebook giả do bản seed cũ tạo (không phải tin thật từ Fanpage) → xóa.
        FacebookInboundMessage.objects.filter(external_message_id__startswith="demo.mid.").update(is_demo=True)
        fake_ids = list(FacebookInboundMessage.objects.filter(is_demo=True).values_list("pk", flat=True))
        FacebookOutboundMessage.objects.filter(is_demo=True).delete()
        FacebookOutboundMessage.objects.filter(reply_to_id__in=fake_ids).update(reply_to=None)
        FacebookInboundMessage.objects.filter(pk__in=fake_ids).delete()

    def _ensure_staff(self, username, name, code, staff_type, group, status="ACTIVE"):
        from apps.accounts.models import Staff
        staff = Staff.objects.filter(user__username=username).first()
        if staff is None:
            staff = self._staff(username, name, code, staff_type, group)
        if staff.staff_status != status:
            staff.staff_status = status
            staff.save(update_fields=["staff_status", "updated_at"])
        return staff

    def _new_student(self, name, phone):
        from apps.students.models import Student
        student = Student.objects.filter(phone=phone).first()
        return student or Student.objects.create(full_name=name or person_name(phone), phone=phone, contact_preference="ZALO")

    def _paid_waitlisted(self, student, course, cskh):
        from apps.training import services as train
        e = student.enrollments.filter(course=course).exclude(enrollment_status="CANCELLED").first()
        if e is None:
            e = train.create_enrollment(student=student, course=course, performed_by=cskh.user)
        if e.payment_status == "UNPAID":
            train.confirm_payment(enrollment=e, performed_by=cskh.user)
        if e.enrollment_status == "PENDING":
            train.confirm_enrollment(enrollment=e, performed_by=cskh.user)
        e.refresh_from_db()
        return e

    def _scenario_class(self, *, name, course, start, end, admin, gv, ta, max_capacity=10):
        from apps.training import services as train
        from apps.training.models import Class
        cls = Class.objects.filter(class_name=name).first()
        created = cls is None
        if created:
            cls = Class.objects.create(course=course, class_name=name, start_date=start, end_date=end,
                                       min_capacity=5, max_capacity=max_capacity)
            train.assign_staff(class_obj=cls, staff=gv, assignment_role="TEACHER", performed_by=admin.user)
            train.assign_staff(class_obj=cls, staff=ta, assignment_role="TEACHING_ASSISTANT", performed_by=admin.user)
            from apps.training.models import Session
            lesson = course.lessons.order_by("lesson_number").first()
            for n in (1, 2):
                d = start + timedelta(days=(n - 1) * 7)
                train.save_session(session=Session(
                    class_obj=cls, session_number=n, session_date=d, start_time=time(19, 0), end_time=time(20, 30),
                    lesson=lesson, session_status="COMPLETED" if d < timezone.localdate() else "SCHEDULED",
                    meeting_link=f"https://meet.google.com/pah-{cls.pk:03d}-buoi-{n:02d}"), performed_by=admin.user)
        return cls, created

    def _ensure_scenarios(self, *, admin, cskh, gv, ta):
        from apps.care import services as care
        from apps.care.models import CareTicket
        from apps.crm import services as crm
        from apps.crm.models import FacebookInboundMessage, FacebookOutboundMessage, Lead, PlacementAssessment
        from apps.feedback import services as fbs
        from apps.learning import services as learn
        from apps.learning.models import Assignment, AssignmentRecipient, Submission
        from apps.training import services as train
        from apps.training.models import Course, Session

        now = timezone.now()
        today = timezone.localdate()
        A, C, T, TA = admin.user, cskh.user, gv.user, ta.user

        # ---- Tài khoản kiểm tra phân quyền: GV không được phân công, nhân sự đã nghỉ
        gv2 = self._ensure_staff("demo_gv2", "Bùi Quốc Việt", "GV03", "TEACHER", "TEACHER")
        self._ensure_staff("demo_nghiviec", "Hồ Mỹ Duyên", "CSKH02", "CSKH", "CSKH", status="INACTIVE")

        base = Course.objects.filter(course_name="Phát Âm Nền Tảng").first() or Course.objects.filter(course_status="ACTIVE").first()

        # ---- Lớp: đang tuyển, đủ sĩ số, hoàn thành, hủy (đang học đã có trong danh mục)
        recruiting, made = self._scenario_class(name="NT-K12 Tối 2-4-6", course=base, start=today + timedelta(days=20),
                                                end=today + timedelta(days=110), admin=admin, gv=gv, ta=ta)
        if made:
            for i in range(1, 3):
                e = self._paid_waitlisted(self._new_student(None, f"0900101{i:03d}"), base, cskh)
                train.place_in_class(enrollment=e, class_obj=recruiting, performed_by=C)
        full, made = self._scenario_class(name="NT-K11 Tối 3-5-7", course=base, start=today + timedelta(days=5),
                                          end=today + timedelta(days=95), admin=admin, gv=gv, ta=ta, max_capacity=5)
        if made:
            for i in range(1, 6):
                e = self._paid_waitlisted(self._new_student(None, f"0900102{i:03d}"), base, cskh)
                train.place_in_class(enrollment=e, class_obj=full, performed_by=C)
            train.open_class(class_obj=full, performed_by=A)
        done, made = self._scenario_class(name="NT-K08 Cuối tuần", course=base, start=today - timedelta(days=120),
                                          end=today - timedelta(days=10), admin=admin, gv=gv, ta=ta)
        if made:
            for i in range(1, 6):
                e = self._paid_waitlisted(self._new_student(None, f"0900103{i:03d}"), base, cskh)
                train.place_in_class(enrollment=e, class_obj=done, performed_by=C)
            train.open_class(class_obj=done, performed_by=A)
            train.change_class_status(class_obj=done, new_status="IN_PROGRESS", performed_by=A)
            train.change_class_status(class_obj=done, new_status="COMPLETED", performed_by=A)
        cancelled, made = self._scenario_class(name="NT-K10 Sáng Chủ nhật", course=base, start=today + timedelta(days=30),
                                               end=today + timedelta(days=120), admin=admin, gv=gv, ta=ta)
        if made:
            train.change_class_status(class_obj=cancelled, new_status="CANCELLED", performed_by=A)

        # ---- Học viên bảo lưu: mô hình hiện tại không có trạng thái riêng → đăng ký quay về danh sách chờ (không có lớp)
        reserve = self._new_student(None, "0900104001")
        self._paid_waitlisted(reserve, base, cskh)

        # ---- Đăng ký: chờ thanh toán (PENDING/UNPAID) và đã thanh toán nhưng chưa xác nhận (PENDING/PAID)
        s_pending = self._new_student(None, "0900105001")
        if not s_pending.enrollments.exists():
            train.create_enrollment(student=s_pending, course=base, performed_by=C)
        s_paid = self._new_student(None, "0900105002")
        if not s_paid.enrollments.exists():
            e = train.create_enrollment(student=s_paid, course=base, performed_by=C)
            train.confirm_payment(enrollment=e, performed_by=C)

        # ---- Lớp đang học dùng cho kịch bản buổi học/bài tập (lớp của demo_hv nếu có)
        running = (Session.objects.filter(class_obj__class_status="IN_PROGRESS",
                                          class_obj__staff_assignments__staff__user__username__startswith="demo_")
                   .values_list("class_obj", flat=True).first())
        from apps.training.models import Class
        running = Class.objects.filter(pk=running).first() if running else None
        if running is not None:
            # Mỗi buổi có link phòng học riêng (thay link dùng chung cũ của dữ liệu demo).
            for se in running.sessions.filter(meeting_link__in=["https://meet.google.com/demo-pah-class",
                                                                "https://meet.google.com/demo-ipa-01"]):
                se.meeting_link = f"https://meet.google.com/pah-{running.pk:03d}-buoi-{se.session_number:02d}"
                se.save(update_fields=["meeting_link"])
            last = running.sessions.order_by("-session_number").first()
            next_no = (last.session_number if last else 0) + 1
            if not running.sessions.filter(session_status="CANCELLED").exists():
                d = max(today + timedelta(days=10), running.start_date or today)
                if not running.end_date or d <= running.end_date:
                    train.save_session(session=Session(
                        class_obj=running, session_number=next_no, session_date=d, start_time=time(19, 0),
                        end_time=time(20, 30), session_status="CANCELLED",
                        notes="Buổi học bị hủy do giáo viên bận; học bù theo thông báo."), performed_by=A)

            # Bài tập: sắp đến hạn và quá hạn, gắn đúng buổi học
            first_session = running.sessions.exclude(session_status="CANCELLED").order_by("session_number").first()
            lesson = first_session.lesson if first_session and first_session.lesson_id else running.course.lessons.first()
            due_soon_title = "Luyện âm cuối – đọc 5 câu"
            if lesson and not Assignment.objects.filter(class_obj=running, title=due_soon_title).exists():
                a = learn.save_assignment(assignment=Assignment(
                    class_obj=running, session=first_session, lesson=lesson, title=due_soon_title,
                    description="Ghi âm phần đọc 5 câu luyện âm cuối.", expected_output="01 file ghi âm 1 phút.",
                    due_at=now + timedelta(hours=36)), performed_by=T)
                learn.publish_assignment(assignment=a, performed_by=T)
            overdue_title = "Shadowing hội thoại ngắn"
            if lesson and not Assignment.objects.filter(class_obj=running, title=overdue_title).exists():
                a = learn.save_assignment(assignment=Assignment(
                    class_obj=running, session=first_session, lesson=lesson, title=overdue_title,
                    description="Bài luyện Shadowing: nghe mẫu và nói theo đoạn hội thoại ngắn.",
                    instructions="Xem video hướng dẫn, nghe từng câu, nói nhại theo và ghi âm cả đoạn.",
                    expected_output="01 video hoặc file ghi âm 1–2 phút.", allow_resubmission=True, max_attempts=2,
                    due_at=now + timedelta(days=1)), performed_by=T)
                learn.publish_assignment(assignment=a, performed_by=T)
                recips = list(AssignmentRecipient.objects.filter(assignment=a).select_related("enrollment__student__user"))
                due = now - timedelta(days=1)
                # Nộp đúng hạn (đã chấm), nộp trễ (chờ chấm), còn lại chưa nộp.
                with_user = [r for r in recips if r.enrollment.student.user_id]
                plain = [r for r in recips if not r.enrollment.student.user_id]
                on_time = (with_user or plain)[:1]
                rest = [r for r in recips if r not in on_time]
                late = rest[:1]
                for r, when, status in [(x, due - timedelta(hours=5), "SUBMITTED") for x in on_time] + \
                                       [(x, due + timedelta(hours=8), "LATE") for x in late]:
                    sub = Submission.objects.create(recipient=r, submission_content="Bài shadowing của em ạ.",
                                                    file_url="https://drive.google.com/file/d/1pah-shadowing-hoithoai/view",
                                                    submitted_at=when, submission_status=status, is_final=True)
                    if status == "SUBMITTED":
                        fb = fbs.create_feedback(enrollment=r.enrollment, submission=sub, performed_by=T, score=Decimal("8.5"),
                                                 content="Nối âm tốt, cần chú ý âm cuối /t/ và /d/.")
                        fbs.approve_feedback(feedback=fb, performed_by=T)
                Assignment.objects.filter(pk=a.pk).update(assigned_at=now - timedelta(days=6), due_at=due)

        # ---- Lịch học demo nhất quán theo ngày chạy: buổi đã qua → Đã học; lớp đang học luôn có buổi sắp tới
        from apps.training.models import Class as _Class
        for cls in _Class.objects.filter(staff_assignments__staff__user__username__startswith="demo_",
                                      class_status__in=["OPEN", "IN_PROGRESS"]).distinct():
            cls.sessions.filter(session_status="SCHEDULED", session_date__lt=today).update(session_status="COMPLETED")
            if cls.class_status == "IN_PROGRESS" and not cls.sessions.filter(session_status="SCHEDULED", session_date__gte=today).exists():
                last_no = cls.sessions.order_by("-session_number").values_list("session_number", flat=True).first() or 0
                lessons = list(cls.course.lessons.order_by("lesson_number"))
                for k, offset in enumerate((2, 5), start=1):
                    d = today + timedelta(days=offset)
                    if cls.end_date and d > cls.end_date:
                        break
                    n = last_no + k
                    train.save_session(session=Session(
                        class_obj=cls, session_number=n, session_date=d, start_time=time(19, 0), end_time=time(20, 30),
                        lesson=lessons[(n - 1) % len(lessons)] if lessons else None, session_status="SCHEDULED",
                        meeting_link=f"https://meet.google.com/pah-{cls.pk:03d}-buoi-{n:02d}"), performed_by=A)

        # ---- Bài tập demo cũ chưa gắn bài học/buổi học: gắn theo buổi đầu tiên của lớp (không tạo bài mới)
        for a in Assignment.objects.filter(created_by__user__username__startswith="demo_", lesson__isnull=True).select_related("class_obj"):
            se = a.class_obj.sessions.exclude(lesson=None).order_by("session_number").first()
            lesson = se.lesson if se else a.class_obj.course.lessons.order_by("lesson_number").first()
            if lesson:
                learn.attach_lesson_to_legacy_assignment(assignment=a, lesson=lesson, performed_by=T)
        for a in Assignment.objects.filter(created_by__user__username__startswith="demo_", session__isnull=True, lesson__isnull=False):
            se = a.class_obj.sessions.filter(lesson=a.lesson).order_by("session_number").first()
            if se:
                Assignment.objects.filter(pk=a.pk).update(session=se)

        # ---- Care Ticket đủ 5 trạng thái
        hv_students = list(running.enrollments.filter(enrollment_status="ACTIVE").select_related("student")
                           .values_list("student", flat=True)) if running else []
        from apps.students.models import Student
        targets = list(Student.objects.filter(pk__in=hv_students)) or list(Student.objects.filter(student_status="ACTIVE")[:3])
        ticket_plan = [
            ("Hỏi lịch học bù tuần tới", "SCHEDULE", []),
            ("Xin hóa đơn học phí", "TUITION", ["IN_PROGRESS"]),
            ("Xác nhận chuyển lớp tối thứ 5", "CLASS_TRANSFER", ["IN_PROGRESS", "WAITING_RESPONSE"]),
            ("Cập nhật email nhận thông báo", "REGISTRATION", ["IN_PROGRESS", "RESOLVED"]),
            ("Phản ánh âm thanh buổi học", "SERVICE_FEEDBACK", ["IN_PROGRESS", "RESOLVED", "CLOSED"]),
        ]
        for i, (title, cat, steps) in enumerate(ticket_plan):
            if CareTicket.objects.filter(title=title).exists() or not targets:
                continue
            t = care.create_ticket(student=targets[i % len(targets)], ticket_category=cat, title=title,
                                   description=f"Học viên gửi yêu cầu: {title.lower()}.", performed_by=C,
                                   due_at=now + timedelta(days=2 + i))
            if steps:
                care.assign_ticket(ticket=t, assignee=cskh, performed_by=C, note="CSKH tiếp nhận xử lý")
            for st in steps:
                t.refresh_from_db()
                if t.ticket_status == st:
                    continue
                care.change_ticket_status(ticket=t, new_status=st, performed_by=C,
                                          note="Đã xử lý xong theo yêu cầu học viên." if st == "RESOLVED" else None)

        # ---- Hội thoại: có tin mới (học viên nhắn sau cùng) và nhiều nhân viên trao đổi
        with_login = [s for s in targets if s.user_id]
        if with_login:
            s0 = with_login[0]
            conv = care.student_open_conversation(student=s0, conversation_type="SERVICE_SUPPORT",
                                                  first_message="Em chào trung tâm ạ.", performed_by=s0.user) \
                if not s0.conversations.filter(channel="CRM_CHAT").exists() else s0.conversations.filter(channel="CRM_CHAT").first()
            if not conv.messages.filter(content__startswith="Trợ giảng:").exists():
                care.send_message(conversation=conv, performed_by=C, content="CSKH đã nhận, bạn cần hỗ trợ gì ạ?")
                t = CareTicket.objects.filter(conversation=conv, ticket_category="ASSIGNMENT_HELP").first()
                if t is None:
                    t = care.create_ticket(student=s0, ticket_category="ASSIGNMENT_HELP", title="Hỗ trợ bài Shadowing",
                                           description="Học viên cần hướng dẫn cách ghi âm bài shadowing.", performed_by=C,
                                           conversation=conv)
                    care.assign_ticket(ticket=t, assignee=ta, performed_by=C, note="Chuyển Trợ giảng của lớp")
                care.send_message(conversation=conv, performed_by=TA, content="Trợ giảng: em xem video hướng dẫn trong bài tập nhé.")
                care.send_message(conversation=conv, performed_by=s0.user, content="Dạ em cảm ơn, em sẽ nộp lại tối nay.")

        # ---- Đánh giá đầu vào: chờ đánh giá, đang đánh giá, có kết quả
        plan = [("Đặng Thảo Vy", "0900106001", None),
                ("Ngô Bảo Long", "0900106002", "IN_PROGRESS"),
                ("Lý Minh Châu", "0900106003", "COMPLETED")]
        for name, phone, target in plan:
            lead = Lead.objects.filter(phone=phone).first() or crm.save_lead(
                lead=Lead(full_name=name, phone=phone, lead_source="WEBSITE", assigned_to=cskh,
                          learning_need="Muốn kiểm tra trình độ phát âm trước khi chọn khóa."), performed_by=C)
            if lead.placement_assessments.exists():
                continue
            a = crm.create_assessment(lead=lead, performed_by=C, assigned_teacher=gv,
                                      request_note="Nghe file ghi âm đọc đoạn văn ngắn; đánh giá nguyên âm, âm cuối và ngữ điệu.",
                                      candidate_work="Đoạn đọc: 'My name is ... I work in marketing and I want to speak clearly.'",
                                      audio_url="https://drive.google.com/file/d/1pah-danh-gia-dau-vao/view")
            if target in ("IN_PROGRESS", "COMPLETED"):
                crm.accept_assessment(assessment=a, performed_by=T)
                crm.start_assessment(assessment=a, performed_by=T)
            if target == "COMPLETED":
                crm.save_assessment_result(assessment=a, performed_by=T, send=True, pronunciation_score=Decimal("6.5"),
                                           english_score=Decimal("6"), recommended_level="A2 – B1",
                                           recommended_course=Course.objects.filter(course_name="Phát Âm Trung Cấp").first(),
                                           pronunciation_result="Nguyên âm khá; âm cuối /s/, /t/ còn yếu.",
                                           english_result="Giao tiếp cơ bản ổn, từ vựng trung bình.",
                                           teacher_comment="Đề xuất khóa Phát Âm Trung Cấp, ưu tiên luyện âm cuối.")

        # ---- Facebook: không tạo tin nhắn giả. Hộp thư Facebook chỉ chứa tin nhận thật qua webhook.

    @transaction.atomic
    def handle(self, *args, **opts):
        from apps.accounts.models import Staff
        from apps.accounts.services import provision_student_account
        from apps.care import services as care
        from apps.crm import services as crm
        from apps.crm.models import FacebookInboundMessage, Lead
        from apps.feedback import services as fbs
        from apps.learning import services as learn
        from apps.learning.models import Assignment, AssignmentRecipient
        from apps.pronunciation import services as pron
        from apps.pronunciation.models import PronunciationError
        from apps.students.models import Student
        from apps.training import services as train
        from apps.training.models import Class, Course, Lesson, Session

        self._rename_legacy()
        existing_admin = Staff.objects.filter(user__username="demo_admin").select_related("user").first()
        if existing_admin:
            self._ensure_course_catalog(
                admin=existing_admin,
                cskh=Staff.objects.get(user__username="demo_cskh"),
                gv=Staff.objects.get(user__username="demo_gv"),
                ta=Staff.objects.get(user__username="demo_ta"),
            )
            self._ensure_scenarios(
                admin=existing_admin,
                cskh=Staff.objects.get(user__username="demo_cskh"),
                gv=Staff.objects.get(user__username="demo_gv"),
                ta=Staff.objects.get(user__username="demo_ta"),
            )
            self._distribute_staff(admin=existing_admin, gv=Staff.objects.get(user__username="demo_gv"),
                                   ta=Staff.objects.get(user__username="demo_ta"))
            self.stdout.write(self.style.SUCCESS("Đã bổ sung/đồng bộ dữ liệu mẫu hiện có (không tạo trùng)."))
            return

        today = timezone.localdate()
        admin = self._staff("demo_admin", "Trần Minh Quân", "QL01", "MANAGER", "ADMIN", superuser=True)
        cskh = self._staff("demo_cskh", "Phạm Ngọc Hân", "CSKH01", "CSKH", "CSKH")
        gv = self._staff("demo_gv", "Nguyễn Hoàng Nam", "GV01", "TEACHER", "TEACHER")
        ta = self._staff("demo_ta", "Lê Thu Trang", "TA01", "TEACHING_ASSISTANT", "TA")
        A, C, T, TA = admin.user, cskh.user, gv.user, ta.user

        # ---- D3: khóa học, lớp
        ipa = Course.objects.create(course_name="[DEMO] IPA Foundation", level="Cơ bản", duration=24, tuition_fee=Decimal("3900000"),
                                    description="Phát âm IPA nền tảng – giọng Mỹ")
        flu = Course.objects.create(course_name="[DEMO] Fluency", level="Trung cấp", duration=20, tuition_fee=Decimal("4500000"))
        ipa_lessons = [
            Lesson.objects.create(course=ipa, lesson_number=1, title="Làm quen IPA và vị trí cấu âm", content="Nhận diện hệ thống âm IPA và cách tạo âm."),
            Lesson.objects.create(course=ipa, lesson_number=2, title="Nguyên âm và phụ âm cơ bản", content="Luyện nhận diện và phát âm các âm cơ bản."),
            Lesson.objects.create(course=ipa, lesson_number=3, title="Âm cuối và nối âm", content="Luyện âm cuối và nối âm trong cụm từ."),
        ]
        flu_lessons = [
            Lesson.objects.create(course=flu, lesson_number=1, title="Nhịp điệu và trọng âm câu", content="Luyện nhịp điệu và trọng âm."),
        ]
        c1 = Class.objects.create(course=ipa, class_name="IPA-01", start_date=today - timedelta(days=14),
                                  end_date=today + timedelta(days=70), min_capacity=5, max_capacity=10)
        c2 = Class.objects.create(course=flu, class_name="FLU-01", start_date=today + timedelta(days=10),
                                  end_date=today + timedelta(days=80), min_capacity=5, max_capacity=10)
        for cls in (c1, c2):
            train.assign_staff(class_obj=cls, staff=gv, assignment_role="TEACHER", performed_by=A)
            train.assign_staff(class_obj=cls, staff=ta, assignment_role="TEACHING_ASSISTANT", performed_by=A)
        for i, delta in enumerate([-14, -11, -7, -4, 3, 7], start=1):
            train.save_session(session=Session(class_obj=c1, session_number=i, session_date=today + timedelta(days=delta),
                                               start_time=time(19, 0), end_time=time(20, 30),
                                               meeting_link=f"https://meet.google.com/pah-ipa01-buoi-{i:02d}",
                                               lesson=ipa_lessons[min(i - 1, len(ipa_lessons) - 1)]), performed_by=A)
        train.save_session(session=Session(class_obj=c2, session_number=1, session_date=c2.start_date,
                                           start_time=time(19, 30), end_time=time(21, 0), lesson=flu_lessons[0]), performed_by=A)

        # ---- D1: Lead pipeline
        def lead(name, phone, source, need):
            return crm.save_lead(lead=Lead(full_name=name, phone=phone, lead_source=source, learning_need=need, assigned_to=cskh), performed_by=C)

        lead("Phạm Quốc Huy", "0900000201", "FACEBOOK", "Muốn sửa giọng Mỹ để đi làm")
        l2 = lead("Võ Ngọc Lan", "0900000202", "ZALO", "Luyện phát âm cho IELTS Speaking")
        crm.log_consultation(lead=l2, performed_by=C, interaction_type="CONSULTATION", channel="ZALO",
                             content="Tư vấn lộ trình IPA → Fluency", result="Hẹn kiểm tra đầu vào",
                             next_follow_up_at=timezone.now() + timedelta(days=2))
        crm.record_initial_assessment(lead=l2, assessment="Âm cuối yếu, nhầm /θ/–/s/. Đề xuất IPA Foundation.", performed_by=T)
        l3 = lead("Trần Gia Bảo", "0900000203", "WEBSITE", "Đăng ký IPA")
        crm.log_consultation(lead=l3, performed_by=C, interaction_type="CONSULTATION", channel="PHONE", content="Gửi học phí, lịch học")
        crm.confirm_registration(lead=l3, performed_by=C, payment_confirmed=True, channel="IN_PERSON",
                                 note="IPA Foundation – chuyển khoản 3.900.000đ")
        l5 = lead("Lê Thu Hà", "0900000205", "REFERRAL", "Hỏi khóa cuối tuần")
        l5.lead_status = "NOT_CONTINUING"
        crm.save_lead(lead=l5, performed_by=C)

        # ---- Học viên: 1 từ Lead (demo_hv) + 4 tạo trực tiếp, cùng lớp IPA-01
        l4 = lead(person_name("0900000099"), "0900000099", "FACEBOOK", "Sửa phát âm giọng Mỹ")
        crm.confirm_registration(lead=l4, performed_by=C, payment_confirmed=True, channel="ZALO", note="IPA – đã chuyển khoản")
        hv, e_hv = crm.convert_lead(lead=l4, course=ipa, performed_by=C)
        provision_student_account(student=hv, username="demo_hv", password=PASSWORD, performed_by=C)
        enrollments = [e_hv]
        for i, name in enumerate(["Nguyễn Minh Anh", "Đỗ Khánh Linh", "Bùi Tuấn Kiệt", "Hoàng Mai Chi"], start=1):
            s = Student.objects.create(full_name=name, phone=f"09000001{i:02d}", contact_preference="ZALO")
            e = train.create_enrollment(student=s, course=ipa, performed_by=C)
            train.confirm_payment(enrollment=e, performed_by=C)
            train.confirm_enrollment(enrollment=e, performed_by=C)
            enrollments.append(e)
        for e in enrollments:
            train.place_in_class(enrollment=e, class_obj=c1, performed_by=C)
        train.open_class(class_obj=c1, performed_by=A)
        train.change_class_status(class_obj=c1, new_status="IN_PROGRESS", performed_by=A)
        for e in enrollments:
            e.refresh_from_db()
        e_hv = enrollments[0]
        # Danh sách chờ: 1 học viên giữ chỗ lớp FLU-01 (chưa đủ sĩ số), 1 học viên chưa có lớp
        for i, name in enumerate(["Phan Gia Hân", "Vũ Đức Minh"], start=1):
            s = Student.objects.create(full_name=name, phone=f"09000003{i:02d}")
            e = train.create_enrollment(student=s, course=flu, performed_by=C)
            train.confirm_payment(enrollment=e, performed_by=C)
            train.confirm_enrollment(enrollment=e, performed_by=C)
            if i == 1:
                train.place_in_class(enrollment=e, class_obj=c2, performed_by=C)

        # ---- Điểm danh các buổi đã diễn ra (TA)
        for sess in c1.sessions.filter(session_date__lt=today):
            for idx, e in enumerate(enrollments):
                status = "ABSENT" if (idx == 3 and sess.session_number == 2) else "LATE" if (idx == 2 and sess.session_number == 3) else "PRESENT"
                train.record_attendance(session=sess, enrollment=e, status=status, performed_by=TA)
            sess.session_status = "COMPLETED"
            sess.save(update_fields=["session_status"])

        # ---- D6: danh mục lỗi (Quản lý)
        catalog = {}
        for code, name, cat, ex, fix in [
            ("FC-01", "Nuốt âm cuối", "FINAL_SOUND", "worked → /wɜːk/", "Đọc chậm, nhấn rõ phụ âm cuối; luyện cặp từ work/worked"),
            ("TH-01", "Âm /θ/ đọc thành /s/", "CONSONANT", "think → sink", "Đặt đầu lưỡi giữa hai răng, thổi hơi nhẹ"),
            ("VL-01", "Nhầm nguyên âm dài/ngắn /iː/–/ɪ/", "VOWEL", "ship – sheep", "Luyện minimal pairs, kéo dài /iː/"),
            ("ST-01", "Sai trọng âm từ 2 âm tiết", "STRESS", "PREsent (n) vs preSENT (v)", "Đánh dấu trọng âm, vỗ tay theo nhịp"),
        ]:
            catalog[code] = pron.save_catalog_error(error=PronunciationError(error_code=code, error_name=name, error_category=cat,
                                                                            example=ex, suggested_correction=fix), performed_by=A)

        # ---- D4: bài tập (GV giao), học viên nộp
        a1 = learn.save_assignment(assignment=Assignment(class_obj=c1, lesson=ipa_lessons[0], title="Đọc đoạn văn luyện /θ/",
                                   description="Đọc to đoạn văn trong tài liệu, ghi âm 1–2 phút.", allow_resubmission=True,
                                   max_attempts=3, due_at=timezone.now() + timedelta(days=3)), performed_by=T)
        learn.publish_assignment(assignment=a1, performed_by=T)
        a2 = learn.save_assignment(assignment=Assignment(class_obj=c1, lesson=ipa_lessons[1], title="Shadowing bài 2",
                                   description="Nghe mẫu và shadowing 5 câu; quay video hoặc ghi âm phần bạn nói theo.",
                                   instructions="Nghe từng câu mẫu, nói nhại theo 3–5 lần. Sau đó tự nói lại cả 5 câu trong một lượt ghi âm/video. Dán link sản phẩm của bạn khi nộp.",
                                   expected_output="01 video hoặc file ghi âm thể hiện bạn nói theo đủ 5 câu.",
                                   grading_criteria="Phát âm rõ; bắt đúng trọng âm/ngữ điệu; nói liền mạch; hoàn thành đủ 5 câu.",
                                   due_at=timezone.now() + timedelta(days=6)), performed_by=T)
        learn.publish_assignment(assignment=a2, performed_by=T)
        learn.save_assignment(assignment=Assignment(class_obj=c1, lesson=ipa_lessons[2], title="Bài luyện tập bổ sung (nháp)"), performed_by=T)
        r_hv = AssignmentRecipient.objects.get(assignment=a1, enrollment=e_hv)
        learn.submit(recipient=r_hv, performed_by=hv.user, file_url="https://drive.google.com/file/d/1pah-doc-doan-van-lan1/view")
        sub_hv = learn.submit(recipient=r_hv, performed_by=hv.user, file_url="https://drive.google.com/file/d/1pah-doc-doan-van-lan2/view",
                              submission_content="Em nộp lại bản thu rõ hơn ạ.")

        # ---- D5: TA soạn nháp → gửi duyệt → GV duyệt; 1 feedback tổng quan chờ duyệt
        f1 = fbs.create_feedback(enrollment=e_hv, submission=sub_hv, performed_by=TA,
                                 content="Âm /θ/ đã tiến bộ; lưu ý âm cuối /t/ trong 'worked'.", submit_for_review=True)
        fbs.approve_feedback(feedback=f1, performed_by=T)
        fbs.create_feedback(enrollment=enrollments[1], performed_by=TA, content="Chuyên cần tốt, cần luyện thêm trọng âm.",
                            learning_progress="Hoàn thành 3/3 buổi.", submit_for_review=True)

        # ---- D6: lỗi của học viên (GV xác nhận)
        er = pron.record_student_error(student=hv, pronunciation_error=catalog["FC-01"], performed_by=T, source_submission=sub_hv,
                                       note="worked, looked")
        pron.change_error_status(student_error=er, new_status="IMPROVING", performed_by=T, note="Đã rõ hơn ở lần nộp 2")
        pron.record_student_error(student=hv, pronunciation_error=catalog["TH-01"], performed_by=T, note="think, three")
        pron.confirm_profile(student=hv, summary="Nền tảng nguyên âm tốt; ưu tiên âm cuối và /θ/.", performed_by=T)

        # ---- D7: hội thoại nội bộ và Ticket hỗ trợ
        conv = care.open_conversation(student=hv, conversation_type="SERVICE_SUPPORT", subject="Lịch học bù tuần sau", performed_by=C,
                                      first_message="Chào em, trung tâm gửi lịch học bù buổi 4 nhé.")
        care.send_message(conversation=conv, performed_by=hv.user, content="Dạ em cảm ơn, em tham gia được ạ.")
        t1 = care.create_ticket(student=hv, ticket_category="ASSIGNMENT_HELP", title="Không mở được tài liệu bài 2",
                                description="Link tài liệu báo không có quyền truy cập.", performed_by=C)
        care.assign_ticket(ticket=t1, assignee=ta, performed_by=C, note="Chuyển Trợ giảng hỗ trợ bài tập")
        care.change_ticket_status(ticket=t1, new_status="RESOLVED", note="Đã cấp quyền tài liệu", performed_by=TA)
        care.create_ticket(student=enrollments[2].student, ticket_category="SCHEDULE", title="Xin đổi sang lớp tối thứ 7",
                           description="Đổi lịch làm việc.", performed_by=C)

        self._ensure_course_catalog(admin=admin, cskh=cskh, gv=gv, ta=ta)
        self._ensure_scenarios(admin=admin, cskh=cskh, gv=gv, ta=ta)
        self._distribute_staff(admin=admin, gv=gv, ta=ta)
        self.stdout.write(self.style.SUCCESS(
            "Đã tạo dữ liệu mẫu. Tài khoản (mật khẩu Demo@12345): demo_admin, demo_cskh, demo_gv, demo_ta, demo_gv_b, demo_ta_b, demo_hv và demo_hv_<ma_khoa>."))
