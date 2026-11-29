"""Dashboard theo vai trò và báo cáo quản trị, truy vấn trực tiếp dữ liệu CRM."""
from datetime import datetime, time

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q
from django.db.models.functions import TruncMonth
from django.shortcuts import redirect, render
from django.utils import timezone

from apps.care.models import CareTicket
from apps.care.services import tickets_for_user
from apps.core.rbac import RoleCode, get_role_codes, get_staff, is_student_user, role_required
from apps.crm.models import Lead, LeadSource, LeadStatus
from apps.feedback.models import Feedback
from apps.learning.models import Submission
from apps.students.models import Student, StudentStatus
from apps.training.models import (
    Attendance, AttendanceStatus, Class, ClassStatus, Course, CourseStatus,
    Enrollment, EnrollmentStatus, PaymentStatus, Session,
)


def _staff_active_classes(staff):
    if not staff:
        return Class.objects.none()
    return Class.objects.filter(
        staff_assignments__staff=staff,
        staff_assignments__assignment_status="ACTIVE",
    ).distinct()


@login_required
def home_router(request):
    """Học viên vào Portal; nhân sự vào Dashboard."""
    if is_student_user(request.user):
        return redirect("portal:home")
    return redirect("dashboard:home")


@login_required
def home(request):
    """[UI-REDESIGN] Dashboard theo vai trò: tổng quan ngắn, tác vụ đúng DFD."""
    user = request.user
    if is_student_user(user):
        return redirect("portal:home")

    roles = get_role_codes(user)
    if not (roles & set(RoleCode.STAFF)):
        raise PermissionDenied("Chỉ nhân sự đang hoạt động mới được truy cập Dashboard.")

    staff = get_staff(user, required=True)
    is_admin = RoleCode.ADMIN in roles
    is_cskh = RoleCode.CSKH in roles
    is_teacher = RoleCode.TEACHER in roles
    is_ta = RoleCode.TA in roles
    cards = []
    management_kpis = []
    today = timezone.localdate()

    # [UI-REDESIGN] Quản lý chỉ theo dõi P1/P2 và dữ liệu tổng hợp D2/D3.
    # Không đưa D4/D5 (bài tập, chấm bài) hoặc D7 (hội thoại, ticket) vào dashboard quản lý.
    if is_admin:
        lead_qs = Lead.objects.all()
        active_students = Student.objects.filter(student_status=StudentStatus.ACTIVE)
        active_classes = Class.objects.filter(class_status__in=Class.RUNNING_STATUSES)
        unplaced_enrollments = Enrollment.objects.filter(
            enrollment_status=EnrollmentStatus.WAITLISTED, class_obj__isnull=True
        )
        from django.db.models import F
        classes_needing_attention = Class.objects.filter(
            class_status__in=(ClassStatus.PLANNED, ClassStatus.WAITING)
        ).annotate(
            effective_size=Count("enrollments", filter=Q(
                enrollments__enrollment_status__in=Enrollment.EFFECTIVE_STATUSES
            ), distinct=True)
        ).filter(effective_size__lt=F("min_capacity"))

        management_kpis = [
            ("Lead mới", lead_qs.filter(lead_status=LeadStatus.NEW).count(), "dashboard:reports", "", "i-users"),
            ("Học viên hoạt động", active_students.count(), "dashboard:reports", "", "i-user"),
            ("Lớp đang vận hành", active_classes.count(), "training:class_list", "", "i-calendar"),
            ("Chưa được xếp lớp", unplaced_enrollments.count(), "dashboard:reports", "", "i-list"),
        ]
        cards = [
            ("Lead chờ xác nhận", lead_qs.filter(lead_status=LeadStatus.REGISTERED).count(), "dashboard:reports", "", "i-users"),
            ("Lớp cần xem xét mở", classes_needing_attention.count(), "training:class_list", "", "i-calendar"),
        ]

    # [UI-REDESIGN] CSKH theo dõi đúng các việc thuộc P1/P4, không thấy dữ liệu toàn trung tâm không cần thiết.
    if is_cskh:
        cards += [
            ("Lead mới", Lead.objects.filter(lead_status=LeadStatus.NEW).count(), "crm:lead_list", "?lead_status=NEW", "i-users"),
            ("Lead đang tư vấn", Lead.objects.filter(lead_status=LeadStatus.CONSULTING).count(), "crm:lead_list", "?lead_status=CONSULTING", "i-users"),
            ("Lead chờ xác nhận", Lead.objects.filter(lead_status=LeadStatus.REGISTERED).count(), "crm:lead_list", "?lead_status=REGISTERED", "i-list"),
            ("Yêu cầu hỗ trợ đang mở", CareTicket.objects.filter(ticket_status__in=CareTicket.OPEN_STATUSES).count(), "care:ticket_list", "", "i-heart"),
        ]

    # [UI-REDESIGN] Giáo viên và Trợ giảng chỉ nhận số liệu trong lớp được phân công.
    if (is_teacher or is_ta) and staff:
        my_classes = _staff_active_classes(staff).filter(class_status__in=Class.RUNNING_STATUSES)
        pending_submissions = Submission.objects.filter(
            is_final=True, recipient__assignment__class_obj__in=my_classes,
            submission_status__in=Submission.PENDING_REVIEW_STATUSES,
        ).count()
        cards += [
            ("Lớp được phân công", my_classes.count(), "training:class_list", "", "i-calendar"),
            ("Bài nộp cần xử lý", pending_submissions, "feedback:review_queue", "", "i-headphones"),
        ]
        if is_teacher:
            cards.append(("Feedback chờ duyệt", Feedback.objects.filter(
                enrollment__class_obj__in=my_classes, feedback_status="PENDING_REVIEW",
            ).count(), "feedback:pending_list", "?feedback_status=PENDING_REVIEW", "i-clipboard"))
        if is_ta:
            cards.append(("Yêu cầu học tập đang mở", tickets_for_user(user).filter(
                ticket_status__in=CareTicket.OPEN_STATUSES,
            ).count(), "care:ticket_list", "", "i-heart"))

    # [UI-REDESIGN] Lịch sắp tới: Quản lý/CSKH xem toàn trung tâm; GV/TA chỉ xem lớp được giao.
    upcoming = Session.objects.filter(
        session_date__gte=today, session_status="SCHEDULED",
    ).select_related("class_obj")
    if not (is_admin or is_cskh):
        my_classes = _staff_active_classes(staff)
        upcoming = upcoming.filter(class_obj__in=my_classes)
    upcoming = upcoming.order_by("session_date", "start_time")[:5]

    return render(request, "dashboard/home.html", {
        "cards": cards,
        "management_kpis": management_kpis,
        "is_management_dashboard": is_admin,
        "is_cskh_dashboard": is_cskh,
        "is_teacher_dashboard": is_teacher,
        "is_ta_dashboard": is_ta,
        "upcoming": upcoming,
    })


def _parse_date(value):
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def _date_filter(queryset, field, start_date, end_date, *, date_field=False):
    """Lọc inclusive theo ngày; DateTimeField dùng mốc đầu ngày kế tiếp để tránh mất dữ liệu."""
    filters = {}
    if date_field:
        if start_date:
            filters[f"{field}__gte"] = start_date
        if end_date:
            filters[f"{field}__lte"] = end_date
    else:
        tz = timezone.get_current_timezone()
        if start_date:
            filters[f"{field}__gte"] = timezone.make_aware(datetime.combine(start_date, time.min), tz)
        if end_date:
            next_day = end_date + timedelta(days=1)
            filters[f"{field}__lt"] = timezone.make_aware(datetime.combine(next_day, time.min), tz)
    return queryset.filter(**filters)


def _counts(queryset, field, choices):
    """Đếm theo một trường trên queryset đã lọc; không JOIN thêm bảng quan hệ."""
    raw = dict(queryset.values(field).annotate(n=Count("pk", distinct=True)).values_list(field, "n"))
    total = sum(raw.values())
    if not total:
        return []
    return [(label, raw.get(value, 0), round(raw.get(value, 0) * 100 / total))
            for value, label in choices]


def _monthly_counts(queryset, field):
    rows = list(queryset.annotate(month=TruncMonth(field)).values("month").annotate(total=Count("pk", distinct=True)).order_by("month"))
    maximum = max((row["total"] for row in rows), default=0)
    return [(row["month"].strftime("%m/%Y") if row["month"] else "Chưa xác định", row["total"], round(row["total"] * 100 / maximum) if maximum else 0) for row in rows]


def _apply_common_filters(queryset, request, *, date_field=None, date_is_field=False,
                          course_field=None, class_field=None, status_field=None, staff_field=None):
    start_date = _parse_date(request.GET.get("from"))
    end_date = _parse_date(request.GET.get("to"))
    if start_date and end_date and start_date > end_date:
        start_date, end_date = end_date, start_date
    if date_field:
        queryset = _date_filter(queryset, date_field, start_date, end_date, date_field=date_is_field)
    course_id = request.GET.get("course")
    class_id = request.GET.get("class")
    status = request.GET.get("status")
    staff_id = request.GET.get("staff")
    if course_field and course_id and course_id.isdigit():
        queryset = queryset.filter(**{course_field: course_id})
    if class_field and class_id and class_id.isdigit():
        queryset = queryset.filter(**{class_field: class_id})
    if status_field and status:
        queryset = queryset.filter(**{status_field: status})
    if staff_field and staff_id and staff_id.isdigit():
        queryset = queryset.filter(**{staff_field: staff_id})
    return queryset


@role_required(RoleCode.ADMIN)
def reports(request):
    """[UI-REDESIGN] Báo cáo quản trị bám luồng tổng hợp P1/P2 -> EE-05 trong DFD."""
    leads = _apply_common_filters(
        Lead.objects.all(), request, date_field="created_at", status_field="lead_status", staff_field="assigned_to",
    )
    enrollments = _apply_common_filters(
        Enrollment.objects.all(), request, date_field="registration_date", date_is_field=True,
        course_field="course_id", class_field="class_obj_id", staff_field="confirmed_by_id",
    )
    students = _apply_common_filters(
        Student.objects.all(), request, date_field="created_at", status_field="student_status",
        course_field="enrollments__course_id", class_field="enrollments__class_obj_id",
    ).distinct()
    courses = _apply_common_filters(
        Course.objects.all(), request, date_field="created_at", status_field="course_status", course_field="pk",
    )
    classes = _apply_common_filters(
        Class.objects.all(), request, date_field="created_at", course_field="course_id",
        class_field="pk", status_field="class_status", staff_field="staff_assignments__staff_id",
    ).distinct()
    attendance = _apply_common_filters(
        Attendance.objects.select_related("session", "enrollment"), request,
        date_field="recorded_at", course_field="session__class_obj__course_id",
        class_field="session__class_obj_id", status_field="attendance_status", staff_field="recorded_by_id",
    )

    lead_total = leads.count()
    lead_converted = leads.filter(lead_status=LeadStatus.CONVERTED).count()
    attendance_total = attendance.count()
    present_total = attendance.filter(
        attendance_status__in=(AttendanceStatus.PRESENT, AttendanceStatus.LATE)
    ).count()
    class_rows = classes.annotate(
        enrollment_count=Count("enrollments", filter=Q(
            enrollments__enrollment_status__in=Enrollment.EFFECTIVE_STATUSES
        ), distinct=True)
    ).select_related("course").order_by("class_name")

    context = {
        "f_from": request.GET.get("from", ""), "f_to": request.GET.get("to", ""),
        "f_course": request.GET.get("course", ""), "f_class": request.GET.get("class", ""),
        "courses_filter": Course.objects.order_by("course_name"),
        "classes_filter": Class.objects.select_related("course").order_by("class_name"),
        "lead_total": lead_total, "lead_converted": lead_converted,
        "conversion_rate": round(lead_converted * 100 / lead_total, 1) if lead_total else None,
        "lead_by_status": _counts(leads, "lead_status", LeadStatus.choices),
        "lead_by_month": _monthly_counts(leads, "created_at"),
        "lead_by_source": _counts(leads, "lead_source", LeadSource.choices),
        "student_total": students.count(),
        "student_by_status": _counts(students, "student_status", StudentStatus.choices),
        "enrollment_total": enrollments.count(),
        "enroll_by_status": _counts(enrollments, "enrollment_status", EnrollmentStatus.choices),
        "enroll_by_payment": _counts(enrollments, "payment_status", PaymentStatus.choices),
        "course_total": courses.count(),
        "course_by_status": _counts(courses, "course_status", CourseStatus.choices),
        "class_total": classes.count(),
        "class_by_status": _counts(classes, "class_status", ClassStatus.choices),
        "class_rows": class_rows,
        "attendance_rate": round(present_total * 100 / attendance_total, 1) if attendance_total else None,
        "attendance_total": attendance_total,
        "attendance_by_status": _counts(attendance, "attendance_status", AttendanceStatus.choices),
        "attendance_by_month": _monthly_counts(attendance, "recorded_at"),
    }
    return render(request, "dashboard/reports.html", context)

