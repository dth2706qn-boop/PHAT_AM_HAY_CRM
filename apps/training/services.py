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

from .models import (WEEKDAY_CHOICES, AssignmentRole, Attendance, Class, ClassStaff, ClassStatus, Course, CourseStatus,
                     Enrollment, EnrollmentStatus, LessonStatus, PaymentStatus, Session, SessionStatus,
                     weekday_code_to_python)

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
# Tạo lớp & tự sinh lịch buổi học theo chương trình khóa học
# ---------------------------------------------------------------------------
def course_program(course):
    """Chương trình Buổi 1..N (N = course.duration): danh sách N phần tử, mỗi phần tử là
    Lesson đang sử dụng có lesson_number tương ứng hoặc None nếu buổi đó chưa có bài học.

    Lớp luôn được tạo ĐỦ N buổi theo thời lượng khóa học; buổi chưa có bài học vẫn được
    xếp lịch và sẽ tự gắn bài học khi Quản lý bổ sung bài vào chương trình.
    """
    total = course.duration
    by_number = {lesson.lesson_number: lesson for lesson in
                 course.lessons.filter(lesson_status=LessonStatus.ACTIVE, lesson_number__lte=total)}
    return [by_number.get(n) for n in range(1, total + 1)]


def program_gaps(course):
    """Các số buổi (1..N) chưa có bài học đang sử dụng trong chương trình."""
    return [n for n, lesson in enumerate(course_program(course), start=1) if lesson is None]


def program_notice(course):
    """Thông báo (không chặn) khi chương trình chưa đủ bài học cho mọi buổi."""
    gaps = [n for n, lesson in enumerate(course_program(course), start=1)
            if lesson is None or not (lesson.content or "").strip()]
    if not gaps:
        return None
    preview = ", ".join(str(n) for n in gaps[:10]) + ("…" if len(gaps) > 10 else "")
    return (f"Chương trình mới có {course.duration - len(gaps)}/{course.duration} buổi có nội dung "
            f"(cần bổ sung buổi {preview}). Lớp vẫn được xếp đủ {course.duration} buổi; "
            "khi bổ sung bài học, nội dung được dùng cho các buổi đã liên kết; bài mới tự gắn vào buổi tương ứng chưa học.")


def schedule_dates(start_date, day_codes, count):
    """`count` ngày học liên tiếp theo các thứ đã chọn, bắt đầu từ start_date (hoặc ngày phù hợp kế tiếp)."""
    from datetime import timedelta

    weekdays = {weekday_code_to_python(c) for c in day_codes}
    if not weekdays:
        raise ValidationError({"schedule_days": "Chọn ít nhất một thứ học trong tuần."})
    dates, day = [], start_date
    while len(dates) < count:
        if day.weekday() in weekdays:
            dates.append(day)
        day += timedelta(days=1)
    return dates


SCHEDULE_FIELDS = ("course_id", "start_date", "schedule_days", "class_start_time", "class_end_time")


@transaction.atomic
def save_class(*, class_obj, performed_by):
    """Tạo/cập nhật lớp. Lớp chưa có buổi học → tự sinh toàn bộ buổi theo chương trình khóa học.

    Trả về số buổi học vừa được tạo (0 nếu chỉ cập nhật thông tin lớp).
    """
    require_staff(performed_by, RoleCode.ADMIN, message="Chỉ Quản lý được tạo/cập nhật lớp học.")
    valid_codes = {code for code, _ in WEEKDAY_CHOICES}
    codes = sorted({c for c in (class_obj.schedule_days or "").split(",") if c}, key=int)
    if any(c not in valid_codes for c in codes):
        raise ValidationError({"schedule_days": "Thứ học không hợp lệ."})
    class_obj.schedule_days = ",".join(codes) or None

    if class_obj.pk and Session.objects.filter(class_obj_id=class_obj.pk).exists():
        old = Class.objects.get(pk=class_obj.pk)
        # Lớp cũ chưa lưu thứ học/giờ học được phép BỔ SUNG (không được đổi giá trị đã có).
        if any(getattr(old, f) != getattr(class_obj, f) and getattr(old, f) not in (None, "") for f in SCHEDULE_FIELDS):
            raise ValidationError("Lớp đã có lịch buổi học – không thể đổi khóa học, ngày bắt đầu, thứ học hoặc giờ học. "
                                  "Hãy điều chỉnh từng buổi học trong trang chi tiết lớp.")
        class_obj.end_date = old.end_date
        class_obj.full_clean()
        class_obj.save()
        return 0

    errors = {}
    if not class_obj.start_date:
        errors["start_date"] = "Nhập ngày bắt đầu để hệ thống sắp xếp lịch học."
    if not codes:
        errors["schedule_days"] = "Chọn ít nhất một thứ học trong tuần."
    if not class_obj.class_start_time:
        errors["class_start_time"] = "Nhập giờ bắt đầu."
    if not class_obj.class_end_time:
        errors["class_end_time"] = "Nhập giờ kết thúc."
    elif class_obj.class_start_time and class_obj.class_end_time <= class_obj.class_start_time:
        errors["class_end_time"] = "Giờ kết thúc phải sau giờ bắt đầu."
    if errors:
        raise ValidationError(errors)
    lessons = course_program(class_obj.course)
    dates = schedule_dates(class_obj.start_date, codes, len(lessons))
    class_obj.end_date = dates[-1]
    class_obj.full_clean()
    class_obj.save()
    Session.objects.bulk_create([
        Session(class_obj=class_obj, session_number=number, session_date=day,
                start_time=class_obj.class_start_time, end_time=class_obj.class_end_time, lesson=lesson)
        for number, (lesson, day) in enumerate(zip(lessons, dates), start=1)
    ])
    return len(dates)


def missing_session_count(class_obj):
    """Số buổi còn thiếu so với thời lượng khóa học (buổi đã hủy không được tính)."""
    active = class_obj.sessions.exclude(session_status=SessionStatus.CANCELLED).count()
    return max(class_obj.course.duration - active, 0)


@transaction.atomic
def fill_missing_sessions(*, class_obj, performed_by=None):
    """Bổ sung các buổi còn thiếu để lớp có đủ số buổi theo thời lượng khóa học.

    Buổi mới được xếp tiếp sau buổi cuối cùng hiện có, theo thứ học và giờ học của lớp
    (lớp cũ chưa lưu thứ học thì lấy theo các buổi đã có). Không sửa/xóa buổi hiện hữu.
    Trả về số buổi đã tạo. performed_by=None chỉ dùng cho lệnh quản trị chạy trên máy chủ.
    """
    from datetime import timedelta

    if performed_by is not None:
        require_staff(performed_by, RoleCode.ADMIN, message="Chỉ Quản lý được bổ sung buổi học cho lớp.")
    class_obj = Class.objects.select_for_update().select_related("course").get(pk=class_obj.pk)
    if class_obj.class_status in (ClassStatus.COMPLETED, ClassStatus.CANCELLED):
        raise ValidationError("Không bổ sung buổi học cho lớp đã kết thúc hoặc đã hủy.")
    missing = missing_session_count(class_obj)
    if missing == 0:
        return 0
    existing = list(class_obj.sessions.order_by("session_date", "start_time"))
    codes = [c for c in (class_obj.schedule_days or "").split(",") if c]
    if not codes:
        py_to_code = {weekday_code_to_python(c): c for c, _ in WEEKDAY_CHOICES}
        codes = sorted({py_to_code[s.session_date.weekday()] for s in existing}, key=int)
    if not codes:
        raise ValidationError("Lớp chưa có thứ học. Vui lòng cập nhật thứ học trong thông tin lớp trước khi bổ sung buổi.")
    start_time = class_obj.class_start_time or (existing[-1].start_time if existing else None)
    end_time = class_obj.class_end_time or (existing[-1].end_time if existing else None)
    if not start_time or not end_time:
        raise ValidationError("Lớp chưa có giờ học. Vui lòng cập nhật giờ học trong thông tin lớp trước khi bổ sung buổi.")
    if existing:
        first_day = existing[-1].session_date + timedelta(days=1)
    else:
        first_day = class_obj.start_date or timezone.localdate()
    dates = schedule_dates(first_day, codes, missing)
    offset = max([s.session_number for s in existing] + [0])
    Session.objects.bulk_create([
        Session(class_obj=class_obj, session_number=offset + i, session_date=day,
                start_time=start_time, end_time=end_time)
        for i, day in enumerate(dates, start=1)
    ])
    renumber_sessions(class_obj)
    link_program_lessons(class_obj)
    updates = {"end_date": dates[-1]}
    if not class_obj.start_date:
        updates["start_date"] = (existing[0].session_date if existing else dates[0])
    Class.objects.filter(pk=class_obj.pk).update(**updates)
    return len(dates)


def link_program_lessons(class_obj):
    """Gắn bài học của chương trình vào các buổi chưa có bài (chưa hủy, chưa học) theo số buổi."""
    program = course_program(class_obj.course)
    linked = 0
    for s in class_obj.sessions.filter(lesson__isnull=True, session_status=SessionStatus.SCHEDULED):
        lesson = program[s.session_number - 1] if s.session_number <= len(program) else None
        if lesson is not None:
            Session.objects.filter(pk=s.pk).update(lesson=lesson)
            linked += 1
    return linked


def link_lesson_to_sessions(lesson):
    """Khi Quản lý thêm/kích hoạt bài học: gắn vào các buổi cùng số thứ tự chưa có bài, chưa diễn ra."""
    if lesson.lesson_status != LessonStatus.ACTIVE or lesson.lesson_number > lesson.course.duration:
        return 0
    return Session.objects.filter(
        class_obj__course=lesson.course, session_number=lesson.lesson_number, lesson__isnull=True,
        session_status=SessionStatus.SCHEDULED,
    ).exclude(class_obj__class_status__in=[ClassStatus.COMPLETED, ClassStatus.CANCELLED]).update(lesson=lesson)


def _clean_meeting_link(url):
    from django.core.validators import URLValidator

    url = (url or "").strip()
    if not url:
        return None
    try:
        URLValidator(schemes=["https", "http"])(url)
    except ValidationError:
        raise ValidationError({"meeting_link": "Link học không hợp lệ (cần dạng https://...)."})
    if len(url) > 500:
        raise ValidationError({"meeting_link": "Link học quá dài (tối đa 500 ký tự)."})
    return url


def _require_link_editor(user, class_obj):
    staff = require_staff(user, *RoleCode.STAFF)
    if has_role(user, RoleCode.ADMIN, RoleCode.CSKH):
        return staff
    if ((has_role(user, RoleCode.TEACHER) and is_class_staff(staff, class_obj, "TEACHER"))
            or (has_role(user, RoleCode.TA) and is_class_staff(staff, class_obj, "TEACHING_ASSISTANT"))):
        return staff
    raise PermissionDenied("Chỉ nhân sự được phân công vào lớp mới được cập nhật link học.")


@transaction.atomic
def set_class_meeting_link(*, class_obj, url, performed_by):
    """Link chung của lớp – tự áp dụng cho mọi buổi chưa có link riêng (kể cả buổi thêm sau)."""
    _require_link_editor(performed_by, class_obj)
    class_obj.meeting_link = _clean_meeting_link(url)
    class_obj.save(update_fields=["meeting_link", "updated_at"])
    return class_obj


@transaction.atomic
def set_session_meeting_link(*, session, url, performed_by):
    """Link riêng của một buổi (ưu tiên hơn link chung); để trống = dùng lại link chung của lớp."""
    _require_link_editor(performed_by, session.class_obj)
    if session.session_status == SessionStatus.CANCELLED:
        raise ValidationError("Không cập nhật link của buổi đã hủy.")
    session.meeting_link = _clean_meeting_link(url)
    session.save(update_fields=["meeting_link"])
    return session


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
