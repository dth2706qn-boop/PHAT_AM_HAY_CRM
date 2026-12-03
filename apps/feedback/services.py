"""
Tầng nghiệp vụ D5 – Tiến trình 3.3/3.4.

Quy trình: DRAFT → PENDING_REVIEW → APPROVED | REJECTED (→ sửa lại thành DRAFT).
- Trợ giảng soạn nháp và gửi duyệt; Giáo viên phụ trách duyệt/từ chối hoặc tự soạn & duyệt.
- Chỉ APPROVED mới hiển thị cho học viên. Đã duyệt thì không ghi đè (tạo phản hồi mới).
"""
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from apps.core.rbac import RoleCode
from apps.core.services import is_class_staff, require_staff

from .models import Feedback, FeedbackStatus, FeedbackType


_UNCHANGED = object()


def _validated_errors(ids, submission):
    from apps.pronunciation.models import PronunciationError
    if ids is None:
        ids = []
    if not isinstance(ids, (list, tuple)) or any(type(i) is not int for i in ids):
        raise ValidationError({"proposed_error_ids": "Danh sách lỗi không hợp lệ."})
    ids = list(dict.fromkeys(ids))
    if ids and submission is None:
        raise ValidationError("Chỉ đề xuất lỗi khi đánh giá một bài nộp.")
    errors = list(PronunciationError.objects.filter(pk__in=ids, error_status="ACTIVE"))
    if len(errors) != len(ids):
        raise ValidationError({"proposed_error_ids": "Có mã lỗi không tồn tại hoặc đã ngừng sử dụng. Vui lòng chọn lại."})
    return ids, errors


def _class_of(enrollment):
    if not enrollment.class_obj_id:
        raise ValidationError("Lượt đăng ký chưa được xếp lớp.")
    return enrollment.class_obj


@transaction.atomic
def create_feedback(*, enrollment, performed_by, content, learning_progress=None, submission=None,
                    submit_for_review=False, score=None, pronunciation_score=None, proposed_error_ids=None):
    staff = require_staff(performed_by, RoleCode.TEACHER, RoleCode.TA)
    cls = _class_of(enrollment)
    if not is_class_staff(staff, cls):
        raise PermissionDenied("Người soạn phản hồi phải được phân công vào lớp của học viên.")
    if submission is not None and submission.recipient.enrollment_id != enrollment.pk:
        raise ValidationError("Bài nộp không thuộc lượt đăng ký được đánh giá.")
    if score is not None and not (0 <= score <= 10):
        raise ValidationError({"score": "Điểm phải trong khoảng 0–10."})
    if pronunciation_score is not None and (submission is not None or enrollment.enrollment_status not in ("ACTIVE", "COMPLETED")):
        raise ValidationError({"pronunciation_score": "Chỉ ghi điểm phát âm tổng quan cho học viên đang học hoặc đã hoàn thành khóa."})
    fb = Feedback(enrollment=enrollment, created_by=staff, content=content, learning_progress=learning_progress,
                  submission=submission, score=score, pronunciation_score=pronunciation_score,
                  feedback_type=FeedbackType.SUBMISSION if submission else FeedbackType.PROGRESS,
                  feedback_status=FeedbackStatus.PENDING_REVIEW if submit_for_review else FeedbackStatus.DRAFT)
    fb.proposed_error_ids, _ = _validated_errors(proposed_error_ids, submission)
    fb.full_clean()
    fb.save()
    if submission is not None and submission.submission_status in ("SUBMITTED", "LATE"):
        submission.submission_status = "UNDER_REVIEW"
        submission.save(update_fields=["submission_status"])
    return fb


@transaction.atomic
def update_feedback(*, feedback, performed_by, content, learning_progress=None, score=None, pronunciation_score=None, proposed_error_ids=None):
    staff = require_staff(performed_by, RoleCode.TEACHER, RoleCode.TA)
    if feedback.feedback_status not in (FeedbackStatus.DRAFT, FeedbackStatus.REJECTED):
        raise ValidationError("Phản hồi đang chờ duyệt/đã duyệt – không ghi đè. Hãy tạo phản hồi mới.")
    if not is_class_staff(staff, _class_of(feedback.enrollment)):
        raise PermissionDenied("Bạn không được phân công vào lớp này.")
    if feedback.created_by_id != staff.pk and not is_class_staff(staff, _class_of(feedback.enrollment), "TEACHER"):
        raise PermissionDenied("Bạn không được sửa phản hồi này.")
    if score is not None and not (0 <= score <= 10):
        raise ValidationError({"score": "Điểm phải trong khoảng 0–10."})
    if pronunciation_score is not None and (feedback.submission_id or feedback.enrollment.enrollment_status not in ("ACTIVE", "COMPLETED")):
        raise ValidationError({"pronunciation_score": "Chỉ ghi điểm phát âm tổng quan cho học viên đang học hoặc đã hoàn thành khóa."})
    feedback.content, feedback.learning_progress, feedback.score = content, learning_progress, score
    feedback.pronunciation_score = pronunciation_score
    if proposed_error_ids is not None:
        feedback.proposed_error_ids, _ = _validated_errors(proposed_error_ids, feedback.submission)
    feedback.feedback_status = FeedbackStatus.DRAFT
    feedback.reviewed_by, feedback.reviewed_at = None, None
    feedback.full_clean()
    feedback.save()
    return feedback


@transaction.atomic
def submit_for_review(*, feedback, performed_by):
    staff = require_staff(performed_by, RoleCode.TEACHER, RoleCode.TA)
    if feedback.feedback_status not in (FeedbackStatus.DRAFT, FeedbackStatus.REJECTED):
        raise ValidationError("Chỉ gửi duyệt phản hồi nháp.")
    if not is_class_staff(staff, _class_of(feedback.enrollment)):
        raise PermissionDenied("Bạn không được phân công vào lớp này.")
    if feedback.created_by_id != staff.pk and not is_class_staff(staff, _class_of(feedback.enrollment), "TEACHER"):
        raise PermissionDenied("Bạn không được gửi duyệt phản hồi của người khác.")
    feedback.feedback_status = FeedbackStatus.PENDING_REVIEW
    feedback.reviewed_by, feedback.reviewed_at = None, None
    feedback.save(update_fields=["feedback_status", "reviewed_by", "reviewed_at", "updated_at"])
    return feedback


def _require_reviewer(user, feedback):
    staff = require_staff(user, RoleCode.TEACHER, message="Chỉ Giáo viên được duyệt phản hồi.")
    if not is_class_staff(staff, _class_of(feedback.enrollment), "TEACHER"):
        raise PermissionDenied("Chỉ giáo viên phụ trách lớp mới được duyệt phản hồi.")
    return staff


@transaction.atomic
def approve_feedback(*, feedback, performed_by, content=None, score=_UNCHANGED,
                     learning_progress=_UNCHANGED, proposed_error_ids=None):
    original = feedback
    feedback = Feedback.objects.select_for_update().get(pk=feedback.pk)
    staff = _require_reviewer(performed_by, feedback)
    if feedback.feedback_status not in (FeedbackStatus.DRAFT, FeedbackStatus.PENDING_REVIEW):
        raise ValidationError("Phản hồi không ở trạng thái chờ duyệt.")
    if score is not _UNCHANGED:
        feedback.score = score
    if learning_progress is not _UNCHANGED:
        feedback.learning_progress = learning_progress
    selected = feedback.proposed_error_ids if proposed_error_ids is None else proposed_error_ids
    feedback.confirmed_error_ids, confirmed_errors = _validated_errors(selected, feedback.submission)
    if feedback.submission_id and feedback.submission.recipient.assignment.assignment_type == "FINAL" and feedback.score is None:
        raise ValidationError({"score": "Cần nhập điểm cuối khóa trước khi công bố."})
    if content is not None:
        feedback.content = content
    feedback.feedback_status = FeedbackStatus.APPROVED
    feedback.reviewed_by, feedback.reviewed_at = staff, timezone.now()
    feedback.full_clean()
    feedback.save()
    if feedback.submission_id:
        sub = feedback.submission
        from apps.pronunciation.services import record_student_error
        for error in confirmed_errors:
            record_student_error(student=feedback.enrollment.student, pronunciation_error=error,
                                 performed_by=performed_by, source_submission=sub)
        sub.submission_status = "REVIEWED"
        sub.save(update_fields=["submission_status"])
        from apps.learning.notifications import notify_student_graded
        notify_student_graded(feedback)
    original.refresh_from_db()
    return feedback


@transaction.atomic
def reject_feedback(*, feedback, performed_by):
    staff = _require_reviewer(performed_by, feedback)
    if feedback.feedback_status != FeedbackStatus.PENDING_REVIEW:
        raise ValidationError("Chỉ từ chối phản hồi đang chờ duyệt.")
    feedback.feedback_status = FeedbackStatus.REJECTED
    feedback.reviewed_by, feedback.reviewed_at = staff, timezone.now()
    feedback.save(update_fields=["feedback_status", "reviewed_by", "reviewed_at", "updated_at"])
    return feedback
