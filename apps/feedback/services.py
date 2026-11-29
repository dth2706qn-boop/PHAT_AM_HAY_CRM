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


def _class_of(enrollment):
    if not enrollment.class_obj_id:
        raise ValidationError("Lượt đăng ký chưa được xếp lớp.")
    return enrollment.class_obj


@transaction.atomic
def create_feedback(*, enrollment, performed_by, content, learning_progress=None, submission=None,
                    submit_for_review=False, score=None):
    staff = require_staff(performed_by, RoleCode.TEACHER, RoleCode.TA)
    cls = _class_of(enrollment)
    if not is_class_staff(staff, cls):
        raise PermissionDenied("Người soạn phản hồi phải được phân công vào lớp của học viên.")
    if submission is not None and submission.recipient.enrollment_id != enrollment.pk:
        raise ValidationError("Bài nộp không thuộc lượt đăng ký được đánh giá.")
    if score is not None and not (0 <= score <= 10):
        raise ValidationError({"score": "Điểm phải trong khoảng 0–10."})
    fb = Feedback(enrollment=enrollment, created_by=staff, content=content, learning_progress=learning_progress,
                  submission=submission, score=score,
                  feedback_type=FeedbackType.SUBMISSION if submission else FeedbackType.PROGRESS,
                  feedback_status=FeedbackStatus.PENDING_REVIEW if submit_for_review else FeedbackStatus.DRAFT)
    fb.full_clean()
    fb.save()
    if submission is not None and submission.submission_status in ("SUBMITTED", "LATE"):
        submission.submission_status = "UNDER_REVIEW"
        submission.save(update_fields=["submission_status"])
    return fb


@transaction.atomic
def update_feedback(*, feedback, performed_by, content, learning_progress=None, score=None):
    staff = require_staff(performed_by, RoleCode.TEACHER, RoleCode.TA)
    if feedback.feedback_status not in (FeedbackStatus.DRAFT, FeedbackStatus.REJECTED):
        raise ValidationError("Phản hồi đang chờ duyệt/đã duyệt – không ghi đè. Hãy tạo phản hồi mới.")
    if feedback.created_by_id != staff.pk and not is_class_staff(staff, _class_of(feedback.enrollment), "TEACHER"):
        raise PermissionDenied("Bạn không được sửa phản hồi này.")
    if score is not None and not (0 <= score <= 10):
        raise ValidationError({"score": "Điểm phải trong khoảng 0–10."})
    feedback.content, feedback.learning_progress, feedback.score = content, learning_progress, score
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
def approve_feedback(*, feedback, performed_by, content=None):
    staff = _require_reviewer(performed_by, feedback)
    if feedback.feedback_status not in (FeedbackStatus.DRAFT, FeedbackStatus.PENDING_REVIEW):
        raise ValidationError("Phản hồi không ở trạng thái chờ duyệt.")
    if content is not None:
        feedback.content = content
    feedback.feedback_status = FeedbackStatus.APPROVED
    feedback.reviewed_by, feedback.reviewed_at = staff, timezone.now()
    feedback.full_clean()
    feedback.save()
    if feedback.submission_id:
        sub = feedback.submission
        sub.submission_status = "REVIEWED"
        sub.save(update_fields=["submission_status"])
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
