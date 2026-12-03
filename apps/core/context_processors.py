from .rbac import RoleCode, get_role_codes, get_staff, get_student, is_student_user


def user_roles(request):
    """Vai trò, hồ sơ nhân sự/học viên của tài khoản – dùng để ẩn/hiện menu."""
    user = getattr(request, "user", None)
    roles = get_role_codes(user) if user else set()
    staff = get_staff(user) if user and user.is_authenticated else None
    student = get_student(user) if user and user.is_authenticated else None
    display_name = (staff.staff_name if staff else None) or (student.full_name if student else None)
    if user and user.is_authenticated and not display_name:
        display_name = user.get_full_name() or user.username
    # [UI-REDESIGN] Chỉ CSKH cần badge số tin Facebook chưa xác minh.
    fb_unverified = 0
    if RoleCode.CSKH in roles:
        from apps.crm.models import FacebookInboundMessage
        # Số hội thoại (PSID) còn tin chưa được CSKH tiếp nhận.
        fb_unverified = FacebookInboundMessage.objects.filter(acknowledged_at__isnull=True).values("sender_id").distinct().count()
    pending_assessments = 0
    if RoleCode.TEACHER in roles and staff is not None:
        from django.db.models import Q
        from apps.crm.models import PlacementAssessment
        pending_assessments = PlacementAssessment.objects.filter(
            assigned_teacher=staff, assessment_status__in=["PENDING", "ACCEPTED", "IN_PROGRESS"]).exclude(
                (Q(audio_file__isnull=True) | Q(audio_file="")) & (Q(audio_url__isnull=True) | Q(audio_url=""))).count()
    return {
        "pending_assessment_count": pending_assessments,
        "fb_unverified_count": fb_unverified,
        "user_role_codes": sorted(roles),
        "user_role_labels": [RoleCode.LABELS[r] for r in sorted(roles)],
        "is_admin_role": RoleCode.ADMIN in roles,
        "is_cskh_role": RoleCode.CSKH in roles,
        "is_teacher_role": RoleCode.TEACHER in roles,
        "is_ta_role": RoleCode.TA in roles,
        "is_student_role": RoleCode.STUDENT in roles,
        "is_student_only": bool(user and is_student_user(user)),
        "current_staff": staff,
        "current_student": student,
        "display_name": display_name or "",
    }
