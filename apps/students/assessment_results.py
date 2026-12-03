"""Điểm trung bình bài luyện tập và điểm cuối khóa chính thức theo từng Enrollment."""
from decimal import Decimal, ROUND_HALF_UP
from apps.crm.models import AssessmentStatus
from apps.feedback.models import FeedbackStatus
from apps.learning.models import AssignmentType
from apps.learning.services import final_exam_ready


def pronunciation_comparisons(student, *, only_class_ids=None):
    enrollments = student.enrollments.select_related("course", "class_obj", "entry_assessment", "entry_assessment__evaluated_by")
    if only_class_ids is not None:
        enrollments = enrollments.filter(class_obj_id__in=only_class_ids)
    rows = []
    for enrollment in enrollments.exclude(enrollment_status__in=["CANCELLED", "PENDING"]):
        entry = enrollment.entry_assessment
        if entry and (entry.assessment_status != AssessmentStatus.COMPLETED or entry.pronunciation_score is None):
            entry = None
        results = enrollment.feedbacks.filter(
            feedback_status=FeedbackStatus.APPROVED, feedback_type="SUBMISSION", score__isnull=False,
            reviewed_at__gte=enrollment.created_at, submission__recipient__enrollment=enrollment,
            submission__recipient__assignment__class_obj_id=enrollment.class_obj_id,
            submission__recipient__recipient_status="ASSIGNED",
        ).exclude(submission__submission_status="CANCELLED").exclude(
            submission__recipient__assignment__assignment_status="CANCELLED"
        ).select_related("reviewed_by", "submission__recipient__assignment").order_by(
            "-submission__submitted_at", "-submission_id", "-reviewed_at", "-pk")
        # Một điểm chính thức gần nhất theo lần nộp cho mỗi bài; lần nộp mới chưa chấm không xóa điểm cũ.
        latest = {}
        for result in results:
            latest.setdefault(result.submission.recipient.assignment_id, result)
        practice = [r for r in latest.values() if r.submission.recipient.assignment.assignment_type == AssignmentType.PRACTICE]
        final = None
        if enrollment.class_obj_id and final_exam_ready(enrollment.class_obj):
            final = next((r for r in latest.values() if r.submission.recipient.assignment.assignment_type == AssignmentType.FINAL), None)
        average = (sum((r.score for r in practice), Decimal("0")) / len(practice)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP) if practice else None
        score = final.score if final else average
        label = "Kết quả kiểm tra cuối khóa" if final else (f"Trung bình {len(practice)} bài đã chấm" if practice else "Chưa có bài được chấm")
        delta = score - entry.pronunciation_score if entry and score is not None else None
        rows.append({"enrollment": enrollment, "entry": entry, "after": final, "after_score": score,
                     "after_label": label, "practice_results": practice, "delta": delta})
    return rows
