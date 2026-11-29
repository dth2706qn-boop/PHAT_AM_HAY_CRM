"""Kiểm thử TẤT CẢ URL khai báo trong dự án theo từng vai trò demo (không cần chạy server).

- Duyệt mọi URL pattern (resolver), thay tham số bằng ID có thật trong database demo.
- Gọi GET với từng tài khoản: Admin, CSKH, Giáo viên, Giáo viên không phân công, Trợ giảng, Học viên, khách chưa đăng nhập.
- Ghi nhận mã HTTP; mọi lỗi 500 là lỗi cần sửa. Kiểm tra thêm: 404, ID của người khác, POST trực tiếp trái quyền.

Chạy trên BẢN SAO database (một số trang ghi mốc "đã đọc"):
    cp db.sqlite3 /tmp/audit.sqlite3
    DJANGO_SQLITE_NAME=/tmp/audit.sqlite3 python tools/e2e/url_audit.py > docs/EVIDENCE/url_audit.txt
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()
from django.conf import settings  # noqa: E402
from django.test import Client  # noqa: E402
from django.urls import URLPattern, URLResolver, get_resolver  # noqa: E402

settings.ALLOWED_HOSTS = ["*"]
import logging  # noqa: E402
logging.disable(logging.CRITICAL)  # ẩn traceback 403/404 dự kiến trong log console

from apps.care.models import CareTicket, Conversation  # noqa: E402
from apps.crm.models import ConsultationLog, FacebookInboundMessage, Lead, PlacementAssessment  # noqa: E402
from apps.feedback.models import Feedback  # noqa: E402
from apps.learning.models import Assignment, AssignmentRecipient, Submission  # noqa: E402
from apps.pronunciation.models import PronunciationError  # noqa: E402
from apps.students.models import Student  # noqa: E402
from apps.training.models import Class, Course, Enrollment, Lesson, Session  # noqa: E402
from apps.accounts.models import Staff  # noqa: E402


def walk(resolver, prefix=""):
    for p in resolver.url_patterns:
        if isinstance(p, URLResolver):
            yield from walk(p, prefix + str(p.pattern))
        elif isinstance(p, URLPattern):
            yield prefix + str(p.pattern), p.name


hv = Student.objects.filter(user__username="demo_hv").first()
hv_rec = AssignmentRecipient.objects.filter(enrollment__student=hv, assignment__lesson__isnull=False, assignment__assignment_status="PUBLISHED").first()
hv_class = hv.enrollments.exclude(class_obj=None).values_list("class_obj", flat=True).first() if hv else None
gv_class = Class.objects.filter(staff_assignments__staff__staff_code="DEMO-GV").order_by("pk").first()
IDS = {
    "crm/<int:pk>/": Lead.objects.order_by("pk").first().pk,
    "crm/<int:lead_id>/": Lead.objects.filter(lead_status__in=["NEW", "CONSULTING"]).order_by("pk").first().pk,
    "consultations/<int:pk>/": ConsultationLog.objects.filter(interaction_type="CONSULTATION").first().pk,
    "assessments/<int:pk>/": PlacementAssessment.objects.order_by("pk").first().pk,
    "facebook/<int:pk>/": FacebookInboundMessage.objects.order_by("pk").first().pk,
    "students/<int:pk>/": hv.pk if hv else Student.objects.first().pk,
    "students/<int:student_id>/": hv.pk if hv else Student.objects.first().pk,
    "courses/<int:pk>/": Course.objects.order_by("pk").first().pk,
    "courses/<int:course_id>/": Course.objects.order_by("pk").first().pk,
    "lessons/<int:pk>/": Lesson.objects.order_by("pk").first().pk,
    "training/<int:pk>/": gv_class.pk,
    "training/<int:class_id>/": gv_class.pk,
    "sessions/<int:pk>/": gv_class.sessions.first().pk,
    "sessions/<int:session_id>/": gv_class.sessions.first().pk,
    "enrollments/<int:pk>/": Enrollment.objects.order_by("pk").first().pk,
    "enrollments/<int:enrollment_id>/": Enrollment.objects.exclude(class_obj=None).order_by("pk").first().pk,
    "learning/<int:pk>/": Assignment.objects.filter(class_obj=gv_class).first().pk if Assignment.objects.filter(class_obj=gv_class).exists() else Assignment.objects.first().pk,
    "submissions/<int:pk>/": Submission.objects.order_by("pk").first().pk,
    "feedback/<int:pk>/": Feedback.objects.order_by("pk").first().pk,
    "feedback/<int:feedback_id>/": Feedback.objects.filter(feedback_status="APPROVED", enrollment__student=hv).values_list("pk", flat=True).first() or 0,
    "pronunciation/<int:pk>/": PronunciationError.objects.first().pk,
    "tickets/<int:pk>/": CareTicket.objects.order_by("pk").first().pk,
    "conversations/<int:pk>/": Conversation.objects.order_by("pk").first().pk,
    "staff/<int:pk>/": Staff.objects.order_by("pk").first().pk,
    "khoa-hoc/<int:pk>/": Course.objects.filter(course_status="ACTIVE").order_by("pk").first().pk,
    "lop-hoc/<int:pk>/": hv_class or 0,
    "bai-hoc/<int:pk>/": Lesson.objects.order_by("pk").first().pk,
    "bai-tap/<int:recipient_id>/": hv_rec.pk if hv_rec else 0,
    "tin-nhan/<int:pk>/": Conversation.objects.filter(student=hv).values_list("pk", flat=True).first() or 0,
}


def fill(pattern):
    url = "/" + pattern
    for key, value in sorted(IDS.items(), key=lambda kv: -len(kv[0])):
        head, param = key.rsplit("<", 1)
        param = "<" + param.rstrip("/")
        if head in url and param in url[url.index(head):]:
            url = url.replace(head + param, head + str(value), 1)
    url = url.replace("<str:kind>", "audio").replace("<int:pk>", "1").replace("<int:lead_id>", "1")
    return url


ROLES = ["demo_admin", "demo_cskh", "demo_gv", "demo_gv2", "demo_ta", "demo_hv", None]
SKIP_GET = {"/accounts/logout/", "/crm/facebook/check-connection/"}
urls = []
for pattern, name in walk(get_resolver()):
    if pattern.startswith("admin/"):
        continue
    urls.append((fill(pattern), name))

errors = 0
print(f"{'URL':62} " + " ".join(f"{(r or 'khach')[:9]:>9}" for r in ROLES))
for url, name in sorted(set(urls)):
    if url in SKIP_GET:
        continue
    row = []
    for role in ROLES:
        c = Client(raise_request_exception=False)
        if role:
            c.login(username=role, password="Demo@12345")
        r = c.get(url)
        code = r.status_code
        if code >= 500:
            errors += 1
        row.append(str(code))
    print(f"{url:62} " + " ".join(f"{x:>9}" for x in row))

print("\n# Kiểm tra truy cập trái quyền / dữ liệu người khác / POST trực tiếp")
other = AssignmentRecipient.objects.exclude(enrollment__student=hv).first()
other_student = Student.objects.exclude(pk=hv.pk).filter(user__isnull=False).first()
other_class = Class.objects.exclude(pk=hv_class).first()
checks = [
    ("demo_hv", "GET", f"/hoc-vien/bai-tap/{other.pk}/", "bài tập của học viên khác"),
    ("demo_hv", "GET", f"/hoc-vien/lop-hoc/{other_class.pk}/", "lớp không tham gia"),
    ("demo_hv", "GET", f"/students/{other_student.pk}/", "hồ sơ học viên khác (trang nhân sự)"),
    ("demo_hv", "GET", "/crm/assessments/", "khu vực đánh giá đầu vào nội bộ"),
    ("demo_gv2", "GET", f"/training/{gv_class.pk}/", "lớp không được phân công"),
    ("demo_gv2", "GET", f"/crm/assessments/{IDS['assessments/<int:pk>/']}/", "yêu cầu đánh giá không được giao"),
    ("demo_gv2", "POST", f"/crm/assessments/{IDS['assessments/<int:pk>/']}/", "POST tiếp nhận yêu cầu không được giao"),
    ("demo_ta", "POST", f"/training/{gv_class.pk}/sessions/new/", "TA POST tạo buổi học"),
    ("demo_gv", "POST", f"/crm/{IDS['crm/<int:pk>/']}/", "GV POST sửa Lead"),
    ("demo_cskh", "GET", "/staff/", "CSKH vào quản trị nhân sự"),
    ("demo_admin", "GET", "/crm/facebook/", "Quản lý vào hộp thư Facebook (tác nghiệp CSKH)"),
    ("demo_nghiviec", "GET", "/dashboard/", "nhân sự đã nghỉ (INACTIVE) đăng nhập"),
    (None, "GET", "/crm/assessments/1/file/audio/", "khách tải file đánh giá"),
    (None, "POST", "/crm/facebook/webhook/", "webhook không có chữ ký"),
    ("demo_cskh", "GET", "/crm/999999/", "Lead không tồn tại (404)"),
    ("demo_hv", "GET", "/hoc-vien/lop-hoc/999999/", "lớp không tồn tại (404)"),
]
for role, method, url, label in checks:
    c = Client(raise_request_exception=False)
    logged = c.login(username=role, password="Demo@12345") if role else False
    r = c.get(url) if method == "GET" else c.post(url, {"accept": "1"})
    code = r.status_code
    if code >= 500:
        errors += 1
    note = f" (đăng nhập: {'được' if logged else 'bị từ chối'})" if role == "demo_nghiviec" else ""
    print(f"{(role or 'khach'):13} {method:4} {url:52} → {code}  {label}{note}")

print(f"\nTổng số URL pattern (không gồm /admin/): {len(set(urls))} · Lỗi 5xx: {errors}")
