"""Tầng nghiệp vụ D6 – danh mục lỗi (2.1/Quản lý) và ghi nhận lỗi đã xác nhận (3.3/Giáo viên)."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from apps.core.rbac import RoleCode
from apps.core.services import require_staff, staff_teaches_student

from .models import (ErrorStatus, ImprovementStatus, PronunciationError, PronunciationHistory,
                     StudentPronunciationError, StudentPronunciationProfile)


@transaction.atomic
def save_catalog_error(*, error, performed_by):
    """Chỉ Quản lý thêm/sửa/ngừng danh mục (DFD EE-05 → 3.0 → D6)."""
    staff = require_staff(performed_by, RoleCode.ADMIN, message="Chỉ Quản lý được cập nhật danh mục lỗi.")
    if not error.pk:
        error.created_by = staff
    error.full_clean()
    error.save()
    return error


def _require_teacher_of(user, student):
    staff = require_staff(user, RoleCode.TEACHER, message="Chỉ Giáo viên được xác nhận lỗi phát âm (DB-25).")
    if not staff_teaches_student(staff, student, "TEACHER"):
        raise PermissionDenied("Giáo viên phải được phân công vào lớp của học viên.")
    return staff


@transaction.atomic
def record_student_error(*, student, pronunciation_error, performed_by, note=None, source_submission=None):
    """Ghi nhận lỗi; nếu lỗi cùng mã đang theo dõi → bổ sung ghi chú, không tạo trùng."""
    staff = _require_teacher_of(performed_by, student)
    if pronunciation_error.error_status != ErrorStatus.ACTIVE:
        raise ValidationError("Lỗi trong danh mục đã ngừng sử dụng.")
    if source_submission is not None and source_submission.recipient.enrollment.student_id != student.pk:
        raise ValidationError("Bài nộp căn cứ phải thuộc đúng học viên.")
    profile, _ = StudentPronunciationProfile.objects.get_or_create(student=student)
    now = timezone.now()
    open_err = profile.errors.exclude(current_status=ImprovementStatus.IMPROVED) \
        .filter(pronunciation_error=pronunciation_error).first()
    if open_err:
        if note:
            open_err.note = f"{open_err.note or ''}\n[{timezone.localtime(now):%d/%m/%Y}] {note}".strip()
        open_err.last_reviewed_at = now
        open_err.save(update_fields=["note", "last_reviewed_at", "updated_at"])
        result = open_err
    else:
        result = StudentPronunciationError(pronunciation_profile=profile, pronunciation_error=pronunciation_error,
                                           identified_by=staff, identified_at=now, note=note,
                                           source_submission=source_submission)
        result.full_clean()
        result.save()
        PronunciationHistory.objects.create(student_pronunciation_error=result, old_status=None,
                                            new_status=ImprovementStatus.NEW, note=note, updated_by=staff,
                                            updated_at=now, evidence_submission=source_submission)
    profile.last_reviewed_at = now
    profile.save(update_fields=["last_reviewed_at", "updated_at"])
    return result


@transaction.atomic
def change_error_status(*, student_error, new_status, performed_by, note=None, evidence_submission=None):
    """NEW → IMPROVING → IMPROVED; cập nhật + ghi lịch sử trong cùng transaction (DB-20).

    ``evidence_submission``: bài nộp giáo viên dựa vào để kết luận học viên đã tiến bộ
    (thường là lần nộp lại); được lưu vào lịch sử để học viên/quản lý mở lại được.
    """
    err = StudentPronunciationError.objects.select_for_update().get(pk=student_error.pk)
    student = err.pronunciation_profile.student
    staff = _require_teacher_of(performed_by, student)
    if evidence_submission is not None and evidence_submission.recipient.enrollment.student_id != student.pk:
        raise ValidationError("Bài nộp làm căn cứ phải thuộc đúng học viên.")
    if new_status not in StudentPronunciationError.ALLOWED_TRANSITIONS.get(err.current_status, set()):
        raise ValidationError(f"Không thể chuyển {err.current_status} → {new_status} (NEW → IMPROVING → IMPROVED).")
    now = timezone.now()
    old = err.current_status
    err.current_status, err.last_reviewed_at = new_status, now
    err.save(update_fields=["current_status", "last_reviewed_at", "updated_at"])
    PronunciationHistory.objects.create(student_pronunciation_error=err, old_status=old, new_status=new_status,
                                        note=note, updated_by=staff, updated_at=now,
                                        evidence_submission=evidence_submission)
    return err


@transaction.atomic
def confirm_profile(*, student, summary, performed_by):
    staff = _require_teacher_of(performed_by, student)
    profile, _ = StudentPronunciationProfile.objects.get_or_create(student=student)
    now = timezone.now()
    profile.summary = (summary or "").strip() or None
    profile.confirmed_by, profile.confirmed_at, profile.last_reviewed_at = staff, now, now
    profile.full_clean()
    profile.save()
    return profile
