"""
Student 360° (DFD 4.1) – tổng hợp từ D1–D7 theo quyền; KHÔNG ghi bản ghi mới.
"""
from apps.core.rbac import RoleCode, get_staff, has_role
from apps.core.services import staff_teaches_student


def can_view_student(user, student):
    # Quản lý được xem toàn bộ hồ sơ để giám sát.
    if has_role(user, RoleCode.ADMIN):
        return True

    # CSKH được xem và tác nghiệp trên toàn bộ hồ sơ.
    if has_role(user, RoleCode.CSKH):
        return True

    # Giáo viên và Trợ giảng chỉ xem học viên thuộc lớp được phân công.
    if has_role(user, RoleCode.TEACHER, RoleCode.TA):
        return staff_teaches_student(get_staff(user), student)

    return False

def student_360(student, *, only_class_ids=None):
    """Hồ sơ 360°. ``only_class_ids`` (GV/TA): chỉ dữ liệu học tập của các lớp đó."""
    from django.utils import timezone

    from apps.feedback.models import Feedback
    from apps.learning.models import AssignmentRecipient, Submission
    from apps.learning.services import submission_state
    from apps.training.models import Attendance, Session

    class_ids = list(student.enrollments.filter(enrollment_status__in=["ACTIVE", "WAITLISTED", "COMPLETED"],
                                                class_obj__isnull=False).values_list("class_obj_id", flat=True))
    if only_class_ids is not None:
        class_ids = [c for c in class_ids if c in set(only_class_ids)]
    upcoming = Session.objects.filter(class_obj_id__in=class_ids, session_date__gte=timezone.localdate(),
                                      session_status="SCHEDULED").select_related("class_obj", "lesson") \
        .order_by("session_date", "start_time")[:8]
    approved = {f.submission_id: f for f in Feedback.objects.filter(
        enrollment__student=student, feedback_status="APPROVED", submission__isnull=False)}
    assignment_rows = []
    recipients = AssignmentRecipient.objects.filter(enrollment__student=student, recipient_status="ASSIGNED") \
        .exclude(assignment__assignment_status__in=["DRAFT", "CANCELLED"]) \
        .select_related("assignment__class_obj", "assignment__session").prefetch_related("submissions") \
        .order_by("-assignment__assigned_at")
    if only_class_ids is not None:
        recipients = recipients.filter(assignment__class_obj_id__in=only_class_ids)
    recipients = recipients[:30]
    for r in recipients:
        final = next((x for x in r.submissions.all() if x.is_final), None)
        assignment_rows.append({"r": r, "a": r.assignment, "final": final,
                                "state": submission_state(r.assignment, final, approved.get(final.pk) if final else None)})

    enrollments = student.enrollments.select_related("course", "class_obj", "confirmed_by")
    attendances = Attendance.objects.filter(enrollment__student=student)
    submissions = Submission.objects.filter(recipient__enrollment__student=student)
    feedbacks = Feedback.objects.filter(enrollment__student=student)
    if only_class_ids is not None:
        enrollments = enrollments.filter(class_obj_id__in=only_class_ids)
        attendances = attendances.filter(session__class_obj_id__in=only_class_ids)
        submissions = submissions.filter(recipient__assignment__class_obj_id__in=only_class_ids)
        feedbacks = feedbacks.filter(enrollment__class_obj_id__in=only_class_ids)
    profile = getattr(student, "pronunciation_profile", None)
    from .assessment_results import pronunciation_comparisons
    return {
        "pronunciation_comparisons": pronunciation_comparisons(student, only_class_ids=only_class_ids),
        "student": student,
        "lead": student.converted_from_lead,
        "consultation_logs": student.converted_from_lead.consultation_logs.select_related("performed_by")
        if student.converted_from_lead_id else [],
        "enrollments": enrollments,
        "attendances": attendances
        .select_related("session__class_obj").order_by("-session__session_date")[:30],
        "submissions": submissions
        .select_related("recipient__assignment").order_by("-submitted_at")[:30],
        "feedbacks": feedbacks
        .select_related("submission__recipient__assignment", "created_by", "reviewed_by"),
        "profile": profile,
        "pron_errors": profile.errors.select_related("pronunciation_error", "identified_by") if profile else [],
        "tickets": student.care_tickets.select_related("assigned_to"),
        "conversations": student.conversations.select_related("created_by"),
        "facebook_messages": student.facebook_messages.all()[:20],
        "upcoming_sessions": upcoming,
        "assignment_rows": assignment_rows,
    }
