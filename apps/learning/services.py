"""Tầng nghiệp vụ D4 – Tiến trình 3.1 (giao bài) và 3.2 (tiếp nhận bài nộp)."""
from urllib.parse import urlparse

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from apps.core.rbac import RoleCode, get_student, has_role
from apps.core.services import is_class_staff, require_staff

from .models import Assignment, AssignmentRecipient, AssignmentStatus, RecipientStatus, Submission, SubmissionStatus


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


@transaction.atomic
def save_assignment(*, assignment, performed_by):
    """Tạo/sửa bài tập nháp (Trợ giảng không có quyền giao/sửa nội dung chuyên môn)."""
    staff = _require_class_teacher(performed_by, assignment.class_obj)
    if assignment.session_id:
        if assignment.session.class_obj_id != assignment.class_obj_id:
            raise ValidationError({"session": "Buổi học phải thuộc đúng lớp được giao bài."})
        if assignment.session.session_status == "CANCELLED":
            raise ValidationError({"session": "Không gắn bài tập vào buổi học đã hủy."})
        if assignment.session.lesson_id and not assignment.lesson_id:
            assignment.lesson = assignment.session.lesson
    if not assignment.lesson_id:
        raise ValidationError({"lesson": "Phải chọn bài học cụ thể trước khi lưu bài tập."})
    if assignment.lesson.course_id != assignment.class_obj.course_id:
        raise ValidationError({"lesson": "Bài học phải thuộc khóa học của lớp được chọn."})
    if assignment.pk and Assignment.objects.get(pk=assignment.pk).assignment_status != AssignmentStatus.DRAFT:
        raise ValidationError("Chỉ sửa bài tập ở trạng thái Nháp.")
    if not assignment.pk:
        assignment.created_by = staff
        assignment.assignment_status = AssignmentStatus.DRAFT
    if assignment.max_attempts is not None and not assignment.allow_resubmission and assignment.max_attempts > 1:
        raise ValidationError({"max_attempts": "Không cho nộp lại thì chỉ được nộp 1 lần."})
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
    if not assignment.lesson_id:
        raise ValidationError("Không thể giao bài tập chưa gắn với một bài học cụ thể.")
    if assignment.lesson.course_id != assignment.class_obj.course_id:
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
        AssignmentRecipient.objects.get_or_create(assignment=assignment, enrollment=e, defaults={"assigned_at": now})
    return assignment


@transaction.atomic
def sync_recipients(*, assignment, performed_by):
    """Bổ sung người nhận cho học viên vào lớp sau thời điểm giao bài."""
    _require_class_teacher(performed_by, assignment.class_obj)
    if assignment.assignment_status != AssignmentStatus.PUBLISHED:
        raise ValidationError("Bài tập chưa được giao.")
    created = 0
    for e in _eligible_enrollments(assignment.class_obj):
        _, c = AssignmentRecipient.objects.get_or_create(assignment=assignment, enrollment=e)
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
    """3.2 – học viên nộp bài (DB-11, DB-12). Mỗi lần nộp là bản ghi mới; lần mới nhất là is_final."""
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
    used = recipient.submissions.exclude(submission_status=SubmissionStatus.CANCELLED).count()
    limit = a.effective_max_attempts()
    if used and not a.allow_resubmission:
        raise ValidationError("Bài tập không cho phép nộp lại.")
    if limit is not None and used >= limit:
        raise ValidationError(f"Đã đạt số lần nộp tối đa ({limit}).")
    now = timezone.now()
    recipient.submissions.filter(is_final=True).update(is_final=False)
    sub = Submission(recipient=recipient, file_url=file_url, submission_content=submission_content,
                     submitted_at=now, is_final=True,
                     submission_status=SubmissionStatus.LATE if a.due_at and now > a.due_at else SubmissionStatus.SUBMITTED)
    sub.full_clean()
    sub.save()
    return sub


def remaining_attempts(recipient):
    limit = recipient.assignment.effective_max_attempts()
    if limit is None:
        return None
    used = recipient.submissions.exclude(submission_status=SubmissionStatus.CANCELLED).count()
    return max(limit - used, 0)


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
    - Chờ chấm (SUBMITTED/LATE/UNDER_REVIEW) / Đã chấm (REVIEWED)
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
        label="Đã chấm" if reviewed else "Chờ chấm",
        timing="LATE" if late else "ON_TIME", timing_label="Trễ hạn" if late else "Đúng hạn",
        review="REVIEWED" if reviewed else "PENDING", review_label="Đã chấm" if reviewed else "Chờ chấm",
        submitted_at=final.submitted_at,
    )
    if approved_feedback is not None:
        state["score"] = approved_feedback.score
        state["comment"] = approved_feedback.content
    return state
