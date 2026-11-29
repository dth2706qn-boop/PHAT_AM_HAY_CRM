"""
Tầng nghiệp vụ D3 – Tiến trình 2.1–2.4.

- Đăng ký khóa học (cả tái đăng ký = Enrollment mới cho Student sẵn có).
- Xếp lớp theo sĩ số min/max; danh sách chờ (WAITLISTED) – quyết định đã chốt:
  xếp vào lớp chưa mở → giữ chỗ (class_id) nhưng vẫn WAITLISTED; mở lớp → ACTIVE.
- Phân công nhân sự, lập lịch buổi học, điểm danh theo Enrollment.
"""
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from apps.core.rbac import RoleCode, has_role
from apps.core.services import is_class_staff, require_staff

from .models import (AssignmentRole, Attendance, Class, ClassStaff, ClassStatus, Course, CourseStatus, Enrollment, EnrollmentStatus,
                     PaymentStatus, Session, SessionStatus)

STAFF_TYPE_FOR_ROLE = {AssignmentRole.TEACHER: "TEACHER", AssignmentRole.TEACHING_ASSISTANT: "TEACHING_ASSISTANT"}
GROUP_FOR_ROLE = {AssignmentRole.TEACHER: RoleCode.TEACHER, AssignmentRole.TEACHING_ASSISTANT: RoleCode.TA}


# ---------------------------------------------------------------------------
# Đăng ký khóa học
# ---------------------------------------------------------------------------
def admit_converted_lead(*, lead, course, confirmed_by, confirmed_at, performed_by, tuition_fee=None,
                         existing_student=None, student_data=None):
    """DFD 2.2 – nhận đăng ký đã xác nhận từ 1.4: tạo/liên kết hồ sơ học viên (D2) và ghi danh (D3).

    Chỉ được gọi từ crm.services.convert_lead (đã kiểm quyền + bằng chứng thanh toán, trong cùng transaction).
    Trả về (student, enrollment, ghi chú liên kết).
    """
    require_staff(performed_by, RoleCode.ADMIN, RoleCode.CSKH,
                  message="Chỉ CSKH/Quản lý đang hoạt động được tạo đăng ký từ Lead.")
    from apps.students.models import Student
    if existing_student is not None:
        student = existing_student
        link_note = f"Liên kết với hồ sơ học viên sẵn có {student.code}."
    else:
        data = {"full_name": lead.full_name, "phone": lead.phone, "email": lead.email}
        data.update(student_data or {})
        student = Student(converted_from_lead=lead, **data)
        student.full_clean()
        student.save()
        link_note = f"Tạo hồ sơ học viên mới {student.code}."
    if student.enrollments.filter(course=course, enrollment_status__in=Enrollment.EFFECTIVE_STATUSES).exists():
        raise ValidationError("Học viên đang có lượt đăng ký hiệu lực cho khóa học này.")
    enrollment = Enrollment(
        student=student, course=course,
        tuition_fee=course.tuition_fee if tuition_fee is None else tuition_fee,
        payment_status=PaymentStatus.PAID, enrollment_status=EnrollmentStatus.WAITLISTED,
        confirmed_by=confirmed_by, confirmed_at=confirmed_at,
    )
    enrollment.full_clean()
    enrollment.save()
    return student, enrollment, link_note


@transaction.atomic
def create_enrollment(*, student, course, performed_by, tuition_fee=None):
    """Tạo đăng ký (PENDING) cho học viên sẵn có – dùng cho đăng ký trực tiếp / tái đăng ký."""
    # [UI-REDESIGN] Đăng ký/tái đăng ký do CSKH thực hiện theo P1/P2.
    require_staff(performed_by, RoleCode.CSKH)
    if course.course_status != "ACTIVE":
        raise ValidationError("Chỉ khóa học đang hoạt động mới được dùng để tạo đăng ký mới.")
    if student.student_status != "ACTIVE":
        raise ValidationError("Hồ sơ học viên đang ngừng hoạt động.")
    if student.enrollments.filter(course=course, enrollment_status__in=[EnrollmentStatus.PENDING,
                                                                       *Enrollment.EFFECTIVE_STATUSES]).exists():
        raise ValidationError("Học viên đã có lượt đăng ký đang xử lý/hiệu lực cho khóa học này.")
    enrollment = Enrollment(student=student, course=course,
                            tuition_fee=course.tuition_fee if tuition_fee is None else tuition_fee)
    enrollment.full_clean()
    enrollment.save()
    return enrollment


@transaction.atomic
def confirm_payment(*, enrollment, performed_by):
    """Xác nhận thanh toán (payment_status độc lập với enrollment_status)."""
    # [UI-REDESIGN] Chỉ CSKH xác nhận thanh toán; Quản lý theo dõi qua báo cáo.
    staff = require_staff(performed_by, RoleCode.CSKH,
                          message="Chỉ CSKH được xác nhận thanh toán.")
    if enrollment.enrollment_status == EnrollmentStatus.CANCELLED:
        raise ValidationError("Lượt đăng ký đã hủy.")
    if enrollment.payment_status == PaymentStatus.PAID:
        raise ValidationError("Lượt đăng ký đã được xác nhận thanh toán.")
    enrollment.payment_status = PaymentStatus.PAID
    if enrollment.confirmed_by_id is None:
        enrollment.confirmed_by, enrollment.confirmed_at = staff, timezone.now()
    enrollment.full_clean()
    enrollment.save()
    return enrollment


@transaction.atomic
def confirm_enrollment(*, enrollment, performed_by):
    """PENDING → WAITLISTED: xác nhận đăng ký (yêu cầu đã xác nhận thanh toán – giả định A-05)."""
    staff = require_staff(performed_by, RoleCode.CSKH)
    if enrollment.enrollment_status != EnrollmentStatus.PENDING:
        raise ValidationError("Chỉ xác nhận lượt đăng ký đang chờ (PENDING).")
    if enrollment.payment_status != PaymentStatus.PAID:
        raise ValidationError("Cần xác nhận thanh toán trước khi xác nhận đăng ký.")
    enrollment.enrollment_status = EnrollmentStatus.WAITLISTED
    enrollment.confirmed_by, enrollment.confirmed_at = staff, timezone.now()
    enrollment.full_clean()
    enrollment.save()
    return enrollment


@transaction.atomic
def cancel_enrollment(*, enrollment, performed_by):
    require_staff(performed_by, RoleCode.CSKH)
    if enrollment.enrollment_status in (EnrollmentStatus.COMPLETED, EnrollmentStatus.CANCELLED):
        raise ValidationError("Không thể hủy lượt đăng ký đã hoàn thành/đã hủy.")
    enrollment.enrollment_status = EnrollmentStatus.CANCELLED
    enrollment.save(update_fields=["enrollment_status", "updated_at"])
    return enrollment


# ---------------------------------------------------------------------------
# Xếp lớp & danh sách chờ (DFD 2.2, DB-04, DB-05, DB-06)
# ---------------------------------------------------------------------------
@transaction.atomic
def place_in_class(*, enrollment, class_obj, performed_by):
    # [UI-REDESIGN] DFD giao CSKH xếp lớp; Quản lý chỉ quyết định mở lớp.
    require_staff(performed_by, RoleCode.CSKH, message="Chỉ CSKH được xếp lớp.")
    enrollment = Enrollment.objects.select_for_update().get(pk=enrollment.pk)
    class_obj = Class.objects.select_for_update().get(pk=class_obj.pk)
    if enrollment.enrollment_status != EnrollmentStatus.WAITLISTED:
        raise ValidationError("Chỉ xếp lớp cho lượt đăng ký đã xác nhận và đang ở danh sách chờ.")
    if enrollment.class_obj_id == class_obj.pk:
        raise ValidationError("Học viên đã được xếp vào lớp này.")
    if class_obj.course_id != enrollment.course_id:
        raise ValidationError("Lớp phải thuộc đúng khóa học đã đăng ký.")
    if class_obj.class_status in (ClassStatus.COMPLETED, ClassStatus.CANCELLED):
        raise ValidationError("Lớp đã kết thúc/đã hủy.")
    if class_obj.headcount >= class_obj.max_capacity:
        raise ValidationError(f"Lớp đã đủ sĩ số tối đa ({class_obj.max_capacity}); học viên tiếp tục ở danh sách chờ.")
    enrollment.class_obj = class_obj
    if class_obj.class_status in Class.RUNNING_STATUSES:
        if Enrollment.objects.filter(student=enrollment.student, enrollment_status=EnrollmentStatus.ACTIVE) \
                .exclude(pk=enrollment.pk).exists():
            raise ValidationError("Học viên đang theo học một lớp khác; cần hoàn thành hoặc hủy đăng ký đó trước.")
        enrollment.enrollment_status = EnrollmentStatus.ACTIVE
    enrollment.full_clean()
    enrollment.save()
    if class_obj.class_status == ClassStatus.PLANNED:
        class_obj.class_status = ClassStatus.WAITING
        class_obj.save(update_fields=["class_status", "updated_at"])
    return enrollment


@transaction.atomic
def remove_from_class(*, enrollment, performed_by):
    """Trả lượt đăng ký về danh sách chờ (chưa xếp lớp) – ví dụ chuyển lớp."""
    require_staff(performed_by, RoleCode.CSKH)
    if enrollment.enrollment_status not in Enrollment.EFFECTIVE_STATUSES or not enrollment.class_obj_id:
        raise ValidationError("Lượt đăng ký không ở trong lớp.")
    if enrollment.attendances.exists() and enrollment.enrollment_status == EnrollmentStatus.ACTIVE:
        # Giữ lịch sử điểm danh – vẫn cho chuyển lớp nhưng cảnh báo ở giao diện
        pass
    enrollment.class_obj = None
    enrollment.enrollment_status = EnrollmentStatus.WAITLISTED
    enrollment.save(update_fields=["class_obj", "enrollment_status", "updated_at"])
    return enrollment


def class_open_blockers(class_obj):
    errors = []
    if not class_obj.staff_assignments.filter(assignment_role=AssignmentRole.TEACHER, assignment_status="ACTIVE").exists():
        errors.append("Lớp chưa có giáo viên được phân công.")
    if not class_obj.sessions.exists():
        errors.append("Lớp chưa có lịch buổi học.")
    if class_obj.headcount < class_obj.min_capacity:
        errors.append(f"Sĩ số hiện tại {class_obj.headcount} < tối thiểu {class_obj.min_capacity}.")
    return errors


@transaction.atomic
def open_class(*, class_obj, performed_by):
    """Quản lý quyết định mở lớp; Enrollment giữ chỗ (WAITLISTED) → ACTIVE."""
    require_staff(performed_by, RoleCode.ADMIN, message="Chỉ Quản lý được quyết định mở lớp.")
    if class_obj.class_status not in Class.PRE_OPEN_STATUSES:
        raise ValidationError("Chỉ mở lớp đang ở trạng thái Dự kiến/Chờ đủ điều kiện.")
    errors = class_open_blockers(class_obj)
    if errors:
        raise ValidationError(errors)
    class_obj.class_status = ClassStatus.OPEN
    class_obj.save(update_fields=["class_status", "updated_at"])
    skipped = []
    for e in class_obj.enrollments.filter(enrollment_status=EnrollmentStatus.WAITLISTED).select_related("student"):
        if Enrollment.objects.filter(student=e.student, enrollment_status=EnrollmentStatus.ACTIVE).exists():
            skipped.append(e)
            continue
        e.enrollment_status = EnrollmentStatus.ACTIVE
        e.save(update_fields=["enrollment_status", "updated_at"])
    return skipped


@transaction.atomic
def change_class_status(*, class_obj, new_status, performed_by):
    """IN_PROGRESS / COMPLETED / CANCELLED (mở lớp dùng open_class)."""
    require_staff(performed_by, RoleCode.ADMIN, message="Chỉ Quản lý được đổi trạng thái lớp.")
    allowed = {
        ClassStatus.OPEN: {ClassStatus.IN_PROGRESS, ClassStatus.CANCELLED},
        ClassStatus.IN_PROGRESS: {ClassStatus.COMPLETED},
        ClassStatus.PLANNED: {ClassStatus.CANCELLED},
        ClassStatus.WAITING: {ClassStatus.CANCELLED},
    }
    if new_status not in allowed.get(class_obj.class_status, set()):
        raise ValidationError(f"Không thể chuyển lớp từ {class_obj.get_class_status_display()} sang {ClassStatus(new_status).label}.")
    class_obj.class_status = new_status
    class_obj.save(update_fields=["class_status", "updated_at"])
    if new_status == ClassStatus.COMPLETED:
        class_obj.enrollments.filter(enrollment_status=EnrollmentStatus.ACTIVE) \
            .update(enrollment_status=EnrollmentStatus.COMPLETED, updated_at=timezone.now())
    if new_status == ClassStatus.CANCELLED:
        class_obj.enrollments.filter(enrollment_status__in=Enrollment.EFFECTIVE_STATUSES) \
            .update(enrollment_status=EnrollmentStatus.WAITLISTED, class_obj=None, updated_at=timezone.now())
    return class_obj


# ---------------------------------------------------------------------------
# Phân công nhân sự (DFD 2.3)
# ---------------------------------------------------------------------------
@transaction.atomic
def assign_staff(*, class_obj, staff, assignment_role, performed_by):
    manager = require_staff(performed_by, RoleCode.ADMIN, message="Chỉ Quản lý được phân công nhân sự.")
    if staff.staff_status != "ACTIVE" or not staff.user.is_active:
        raise ValidationError("Nhân sự được phân công phải có STAFF và tài khoản đang hoạt động.")
    if staff.staff_type != STAFF_TYPE_FOR_ROLE[assignment_role] or not has_role(staff.user, GROUP_FOR_ROLE[assignment_role]):
        raise ValidationError("Loại nhân sự/vai trò tài khoản không phù hợp với vai trò trong lớp.")
    if class_obj.class_status in (ClassStatus.COMPLETED, ClassStatus.CANCELLED):
        raise ValidationError("Lớp đã kết thúc/đã hủy.")
    if ClassStaff.objects.filter(class_obj=class_obj, staff=staff, assignment_role=assignment_role,
                                 assignment_status="ACTIVE").exists():
        raise ValidationError("Nhân sự đã được phân công vai trò này trong lớp.")
    cs = ClassStaff(class_obj=class_obj, staff=staff, assignment_role=assignment_role, assigned_by=manager)
    cs.full_clean()
    cs.save()
    return cs


@transaction.atomic
def end_staff_assignment(*, class_staff, performed_by):
    require_staff(performed_by, RoleCode.ADMIN)
    class_staff.assignment_status = "INACTIVE"
    class_staff.save(update_fields=["assignment_status"])
    return class_staff


# ---------------------------------------------------------------------------
# Buổi học & điểm danh (DFD 2.4)
# ---------------------------------------------------------------------------
@transaction.atomic
def save_session(*, session, performed_by):
    # Quản lý hoặc Giáo viên được phân công vào lớp được lập/cập nhật buổi học; CSKH chỉ xếp lớp.
    staff = require_staff(performed_by, RoleCode.ADMIN, RoleCode.TEACHER,
                          message="Chỉ Quản lý hoặc Giáo viên phụ trách được quản lý lịch buổi học.")
    cls = session.class_obj
    if not has_role(performed_by, RoleCode.ADMIN) and not is_class_staff(staff, cls, "TEACHER"):
        raise PermissionDenied("Giáo viên chỉ quản lý buổi học của lớp mình được phân công.")
    if cls.class_status in (ClassStatus.COMPLETED, ClassStatus.CANCELLED):
        raise ValidationError("Không tạo/sửa buổi học cho lớp đã kết thúc hoặc đã hủy.")
    if cls.start_date and session.session_date < cls.start_date or cls.end_date and session.session_date > cls.end_date:
        raise ValidationError({"session_date": "Ngày học phải nằm trong thời gian hoạt động của lớp."})
    if not session.session_number:
        session.session_number = (cls.sessions.order_by("-session_number")
                                  .values_list("session_number", flat=True).first() or 0) + 1
    session.full_clean()
    session.save()
    renumber_sessions(cls)
    session.refresh_from_db(fields=["session_number"])
    return session


def renumber_sessions(class_obj):
    """Đánh lại số buổi theo ngày học; buổi đã hủy KHÔNG được tính.

    Buổi đang diễn ra/đã học được đánh 1..n theo (ngày, giờ bắt đầu). Buổi đã
    hủy được xếp số sau cùng (chỉ để giữ ràng buộc duy nhất) và giao diện hiển
    thị là "Buổi hủy" thay vì số buổi. Ví dụ buổi 7 bị hủy thì buổi học kế tiếp
    trở thành buổi 7.
    """
    rows = list(class_obj.sessions.order_by("session_date", "start_time", "pk"))
    ordered = ([s for s in rows if s.session_status != SessionStatus.CANCELLED]
               + [s for s in rows if s.session_status == SessionStatus.CANCELLED])
    wanted = {s.pk: i for i, s in enumerate(ordered, start=1)}
    changed = [s for s in ordered if s.session_number != wanted[s.pk]]
    if not changed:
        return
    # Hai bước để không vi phạm UNIQUE(class_id, session_number) giữa chừng.
    offset = max([s.session_number for s in rows] + [len(rows)]) + 1
    for i, s in enumerate(changed):
        Session.objects.filter(pk=s.pk).update(session_number=offset + i)
    for s in changed:
        Session.objects.filter(pk=s.pk).update(session_number=wanted[s.pk])


@transaction.atomic
def record_attendance(*, session, enrollment, status, performed_by, notes=None):
    """[UI-REDESIGN] Trợ giảng phụ trách điểm danh theo DFD; kiểm tra ENROLLMENT.class_id = SESSION.class_id."""
    staff = require_staff(performed_by, RoleCode.TA, message="Chỉ Trợ giảng được ghi nhận điểm danh.")
    if not is_class_staff(staff, session.class_obj, "TEACHING_ASSISTANT"):
        raise PermissionDenied("Bạn không được phân công Trợ giảng vào lớp này.")
    if enrollment.class_obj_id != session.class_obj_id:
        raise ValidationError("Học viên không thuộc lớp tổ chức buổi học này.")
    if enrollment.enrollment_status not in (EnrollmentStatus.ACTIVE, EnrollmentStatus.COMPLETED):
        raise ValidationError("Chỉ điểm danh lượt đăng ký đang theo học.")
    if session.session_status == SessionStatus.CANCELLED:
        raise ValidationError("Buổi học đã hủy.")
    att = Attendance.objects.filter(session=session, enrollment=enrollment).first() \
        or Attendance(session=session, enrollment=enrollment)
    att.attendance_status, att.recorded_by, att.recorded_at, att.notes = status, staff, timezone.now(), notes
    att.full_clean()
    att.save()
    return att


def classes_for_user(user):
    """Lớp mà người dùng được xem: Quản lý/CSKH tất cả; GV/TA lớp được phân công."""
    from apps.core.rbac import get_staff

    qs = Class.objects.select_related("course")
    if has_role(user, RoleCode.ADMIN, RoleCode.CSKH):
        return qs
    staff = get_staff(user)
    return qs.filter(staff_assignments__staff=staff, staff_assignments__assignment_status="ACTIVE").distinct()


def training_overview(user):
    """Số liệu tổng quan đào tạo tính trực tiếp từ database trong phạm vi lớp người dùng được xem."""
    from datetime import timedelta

    from django.db.models import Count

    classes = classes_for_user(user)
    class_ids = list(classes.values_list("pk", flat=True))
    status_counts = dict(Class.objects.filter(pk__in=class_ids).values_list("class_status").annotate(n=Count("pk")))
    today = timezone.localdate()
    sessions = Session.objects.filter(class_obj_id__in=class_ids)
    upcoming = sessions.filter(session_status=SessionStatus.SCHEDULED, session_date__gte=today,
                               session_date__lte=today + timedelta(days=7)).select_related("class_obj", "lesson") \
        .order_by("session_date", "start_time")
    enrollments = Enrollment.objects.filter(class_obj_id__in=class_ids)
    from apps.learning.models import Submission
    return {
        "active_courses": Course.objects.filter(course_status=CourseStatus.ACTIVE).count(),
        "total_classes": len(class_ids),
        "running_classes": status_counts.get("OPEN", 0) + status_counts.get("IN_PROGRESS", 0),
        "preopen_classes": status_counts.get("PLANNED", 0) + status_counts.get("WAITING", 0),
        "completed_classes": status_counts.get("COMPLETED", 0),
        "upcoming_count": upcoming.count(),
        "upcoming": list(upcoming[:6]),
        "sessions_done": sessions.filter(session_status=SessionStatus.COMPLETED).count(),
        "active_students": enrollments.filter(enrollment_status=EnrollmentStatus.ACTIVE).values("student").distinct().count(),
        "waitlist_unplaced": Enrollment.objects.filter(enrollment_status=EnrollmentStatus.WAITLISTED,
                                                       class_obj__isnull=True).count()
        if has_role(user, RoleCode.ADMIN, RoleCode.CSKH) else None,
        "pending_review": Submission.objects.filter(
            is_final=True, submission_status__in=Submission.PENDING_REVIEW_STATUSES,
            recipient__assignment__class_obj_id__in=class_ids).count(),
    }
