"""Tầng nghiệp vụ D4 – Tiến trình 3.1 (giao bài) và 3.2 (tiếp nhận bài nộp)."""
from urllib.parse import urlparse

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from apps.core.rbac import RoleCode, get_student, has_role
from apps.core.services import is_class_staff, require_staff

from .models import Assignment, AssignmentRecipient, AssignmentStatus, AssignmentType, RecipientStatus, Submission, SubmissionStatus
# Thông báo (chuông) nằm ở notifications.py; tên cũ vẫn dùng được qua services.
from .notifications import (mark_all_notifications_read, mark_notification_read, notifications_for,  # noqa: F401
                            notify_class_staff, notify_student_new_assignment, unread_notification_count)


def validate_file_url(url: str):
    """Link https thuộc Google Drive/Cloud được cấu hình."""
    parsed = urlparse(url or "")
    if parsed.scheme != "https":
        return "Đường dẫn bài nộp phải dùng https."
    host = (parsed.hostname or "").lower()
    if not any(host == h or host.endswith("." + h) for h in settings.SUBMISSION_ALLOWED_URL_HOSTS):
        return "Chỉ chấp nhận link Google Drive/Cloud Storage được cấu hình."
    return None


def _require_class_teacher(user, class_obj):
    staff = require_staff(user, RoleCode.TEACHER, RoleCode.ADMIN,
                          message="Chỉ Giáo viên được phân công mới được giao bài.")
    if not is_class_staff(staff, class_obj, "TEACHER"):
        raise PermissionDenied("Người giao bài phải là giáo viên được phân công vào lớp.")
    return staff


def final_exam_ready(class_obj):
    return class_obj.sessions.filter(session_status="COMPLETED").count() >= class_obj.course.duration


def validate_final_exam(assignment):
    if assignment.assignment_type != AssignmentType.FINAL:
        return
    if not final_exam_ready(assignment.class_obj):
        raise ValidationError("Chỉ giao bài kiểm tra cuối khóa khi lớp đã học đủ số buổi theo chương trình.")
    if assignment.class_obj.class_status not in ("OPEN", "IN_PROGRESS"):
        raise ValidationError("Lớp phải đang hoạt động để giao bài kiểm tra cuối khóa.")
    existing = Assignment.objects.filter(class_obj=assignment.class_obj, assignment_type=AssignmentType.FINAL).exclude(assignment_status=AssignmentStatus.CANCELLED)
    if assignment.pk:
        existing = existing.exclude(pk=assignment.pk)
    if existing.exists():
        raise ValidationError("Lớp đã có bài kiểm tra cuối khóa. Hãy sử dụng bài đã tạo.")


@transaction.atomic
def save_assignment(*, assignment, performed_by):
    """Tạo/sửa bài tập nháp (Trợ giảng không có quyền giao/sửa nội dung chuyên môn)."""
    staff = _require_class_teacher(performed_by, assignment.class_obj)
    if not assignment.pk and assignment.assignment_type == AssignmentType.MIDTERM:
        raise ValidationError("Không còn tạo bài kiểm tra giữa khóa.")
    validate_final_exam(assignment)
    if assignment.session_id:
        if assignment.session.class_obj_id != assignment.class_obj_id:
            raise ValidationError({"session": "Buổi học phải thuộc đúng lớp được giao bài."})
        if assignment.session.session_status == "CANCELLED":
            raise ValidationError({"session": "Không gắn bài tập vào buổi học đã hủy."})
        if assignment.session.lesson_id and not assignment.lesson_id:
            assignment.lesson = assignment.session.lesson
    if not assignment.lesson_id and not assignment.is_pronunciation_test:
        raise ValidationError({"lesson": "Phải chọn bài học cụ thể trước khi lưu bài tập."})
    if assignment.lesson_id and assignment.lesson.course_id != assignment.class_obj.course_id:
        raise ValidationError({"lesson": "Bài học phải thuộc khóa học của lớp được chọn."})
    if assignment.pk and Assignment.objects.get(pk=assignment.pk).assignment_status != AssignmentStatus.DRAFT:
        raise ValidationError("Chỉ sửa bài tập ở trạng thái Nháp.")
    if not assignment.pk:
        assignment.created_by = staff
        assignment.assignment_status = AssignmentStatus.DRAFT
    # Học viên luôn được nộp lại không giới hạn số lần.
    assignment.allow_resubmission, assignment.max_attempts = True, None
    assignment.full_clean()
    assignment.save()
    return assignment




@transaction.atomic
def attach_lesson_to_legacy_assignment(*, assignment, lesson, performed_by):
    """Gắn bài học cho bài tập cũ chưa liên kết; không thay đổi nội dung hay người nhận."""
    _require_class_teacher(performed_by, assignment.class_obj)
    assignment = Assignment.objects.select_for_update().select_related("class_obj").get(pk=assignment.pk)
    if lesson.course_id != assignment.class_obj.course_id:
        raise ValidationError({"lesson": "Bài học phải thuộc khóa học của lớp được giao bài."})
    if assignment.lesson_id and assignment.lesson_id != lesson.pk:
        raise ValidationError("Bài tập đã được gắn với bài học khác; không tự ý thay đổi liên kết lịch sử.")
    assignment.lesson = lesson
    assignment.full_clean()
    assignment.save(update_fields=["lesson", "updated_at"])
    return assignment


def _eligible_enrollments(class_obj):
    return class_obj.enrollments.filter(enrollment_status="ACTIVE")


@transaction.atomic
def publish_assignment(*, assignment, performed_by):
    """Giao bài: tạo ASSIGNMENT_RECIPIENT cho mọi Enrollment ACTIVE của lớp (DB-09, DB-10)."""
    _require_class_teacher(performed_by, assignment.class_obj)
    validate_final_exam(assignment)
    if not assignment.lesson_id and not assignment.is_pronunciation_test:
        raise ValidationError("Không thể giao bài tập chưa gắn với một bài học cụ thể.")
    if assignment.lesson_id and assignment.lesson.course_id != assignment.class_obj.course_id:
        raise ValidationError("Bài học của bài tập không thuộc khóa học của lớp.")
    if assignment.assignment_status != AssignmentStatus.DRAFT:
        raise ValidationError("Chỉ giao bài tập đang ở trạng thái Nháp.")
    if assignment.class_obj.class_status not in ("OPEN", "IN_PROGRESS"):
        raise ValidationError("Lớp chưa mở – chưa thể giao bài.")
    now = timezone.now()
    if assignment.due_at and assignment.due_at < now:
        raise ValidationError("Hạn nộp phải sau thời điểm giao bài.")
    enrollments = list(_eligible_enrollments(assignment.class_obj))
    if not enrollments:
        raise ValidationError("Lớp chưa có học viên đang theo học.")
    assignment.assigned_at = now
    assignment.assignment_status = AssignmentStatus.PUBLISHED
    assignment.full_clean()
    assignment.save()
    for e in enrollments:
        rec, created = AssignmentRecipient.objects.get_or_create(assignment=assignment, enrollment=e,
                                                                 defaults={"assigned_at": now})
        if created:
            notify_student_new_assignment(rec)
    return assignment


@transaction.atomic
def sync_recipients(*, assignment, performed_by):
    """Bổ sung người nhận cho học viên vào lớp sau thời điểm giao bài."""
    _require_class_teacher(performed_by, assignment.class_obj)
    if assignment.assignment_status != AssignmentStatus.PUBLISHED:
        raise ValidationError("Bài tập chưa được giao.")
    created = 0
    for e in _eligible_enrollments(assignment.class_obj):
        rec, c = AssignmentRecipient.objects.get_or_create(assignment=assignment, enrollment=e)
        if c:
            notify_student_new_assignment(rec)
        created += c
    return created


@transaction.atomic
def set_assignment_status(*, assignment, new_status, performed_by):
    _require_class_teacher(performed_by, assignment.class_obj)
    allowed = {AssignmentStatus.DRAFT: {AssignmentStatus.CANCELLED},
               AssignmentStatus.PUBLISHED: {AssignmentStatus.CLOSED, AssignmentStatus.CANCELLED}}
    if new_status not in allowed.get(assignment.assignment_status, set()):
        raise ValidationError("Chuyển trạng thái bài tập không hợp lệ.")
    assignment.assignment_status = new_status
    assignment.save(update_fields=["assignment_status", "updated_at"])
    return assignment


@transaction.atomic
def submit(*, recipient, performed_by, file_url=None, submission_content=None):
    """3.2 – học viên nộp bài (DB-11, DB-12).

    Được nộp lại không giới hạn số lần. Mỗi lần nộp là một bản ghi Submission mới (không ghi đè/xóa lượt cũ);
    lần mới nhất là is_final và luôn ở trạng thái "Chưa chấm". Tự tạo thông báo cho GV/TA phụ trách lớp.
    """
    student = get_student(performed_by)
    recipient = AssignmentRecipient.objects.select_for_update().select_related(
        "assignment__class_obj", "enrollment").get(pk=recipient.pk)
    if student is None or recipient.enrollment.student_id != student.pk:
        raise PermissionDenied("Bạn chỉ được nộp bài của chính mình.")
    a = recipient.assignment
    if recipient.recipient_status != RecipientStatus.ASSIGNED:
        raise ValidationError("Lượt giao bài đã bị hủy.")
    if a.assignment_status != AssignmentStatus.PUBLISHED:
        raise ValidationError("Bài tập không còn mở để nộp.")
    if recipient.enrollment.enrollment_status != "ACTIVE":
        raise ValidationError("Lượt đăng ký không còn hiệu lực.")
    file_url = (file_url or "").strip() or None
    submission_content = (submission_content or "").strip() or None
    if not file_url and not submission_content:
        raise ValidationError("Cần link tệp bài nộp hoặc nội dung bài làm.")
    if file_url:
        err = validate_file_url(file_url)
        if err:
            raise ValidationError({"file_url": err})
    previous = recipient.submissions.exclude(submission_status=SubmissionStatus.CANCELLED).count()
    now = timezone.now()
    recipient.submissions.filter(is_final=True).update(is_final=False)
    sub = Submission(recipient=recipient, file_url=file_url, submission_content=submission_content,
                     submitted_at=now, is_final=True,
                     submission_status=SubmissionStatus.LATE if a.due_at and now > a.due_at else SubmissionStatus.SUBMITTED)
    sub.full_clean()
    sub.save()
    notify_class_staff(submission=sub, attempt=previous + 1)
    return sub


def remaining_attempts(recipient):
    """Không giới hạn số lần nộp – giữ hàm để các màn hình cũ vẫn dùng được (None = không giới hạn)."""
    return None


def pending_review_count(user):
    """Số bài (lượt nộp mới nhất) chưa chấm trong các lớp người dùng phụ trách."""
    qs = Submission.objects.filter(is_final=True, submission_status__in=Submission.PENDING_REVIEW_STATUSES)
    if not has_role(user, RoleCode.ADMIN):
        from apps.core.rbac import get_staff
        qs = qs.filter(recipient__assignment__class_obj__staff_assignments__staff=get_staff(user),
                       recipient__assignment__class_obj__staff_assignments__assignment_status="ACTIVE")
    return qs.distinct().count()


def assignments_for_staff(user):
    from apps.core.rbac import get_staff

    qs = Assignment.objects.select_related("class_obj", "created_by")
    if has_role(user, RoleCode.ADMIN):
        return qs
    staff = get_staff(user)
    return qs.filter(class_obj__staff_assignments__staff=staff,
                     class_obj__staff_assignments__assignment_status="ACTIVE").distinct()


# ---------------------------------------------------------------------------
# Trạng thái hiển thị của một lượt nhận bài – suy ra từ dữ liệu thật (không lưu trạng thái giả)
# ---------------------------------------------------------------------------
def submission_state(assignment, final, approved_feedback=None, now=None):
    """Trả dict mô tả tình trạng nộp/chấm của học viên cho một bài tập.

    - Chưa nộp / Chưa nộp – quá hạn (so với ASSIGNMENT.due_at)
    - Đúng hạn / Trễ hạn (SUBMISSION.submitted_at so với due_at)
    - Chưa chấm (SUBMITTED/LATE/UNDER_REVIEW) / Đã chấm (REVIEWED)
    - Điểm và nhận xét chỉ lấy từ Feedback đã duyệt.
    """
    now = now or timezone.now()
    due = assignment.due_at
    state = {"submitted": final is not None, "timing": None, "timing_label": "", "review": None,
             "review_label": "", "score": None, "comment": None, "submitted_at": None, "due_soon": False}
    if final is None:
        overdue = bool(due and now > due)
        state.update(code="OVERDUE" if overdue else "NOT_SUBMITTED",
                     label="Chưa nộp – quá hạn" if overdue else "Chưa nộp",
                     due_soon=bool(due and not overdue and (due - now).total_seconds() <= 72 * 3600))
        return state
    late = bool(due and final.submitted_at > due)
    reviewed = final.submission_status == SubmissionStatus.REVIEWED
    state.update(
        code="REVIEWED" if reviewed else "PENDING_REVIEW",
        label="Đã chấm" if reviewed else "Chưa chấm",
        timing="LATE" if late else "ON_TIME", timing_label="Trễ hạn" if late else "Đúng hạn",
        review="REVIEWED" if reviewed else "PENDING", review_label="Đã chấm" if reviewed else "Chưa chấm",
        submitted_at=final.submitted_at,
    )
    if approved_feedback is not None:
        state["score"] = approved_feedback.score
        state["comment"] = approved_feedback.content
    return state
