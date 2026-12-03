from django.urls import reverse

from apps.core.rbac import RoleCode, get_role_codes

BELL_ROLES = {RoleCode.CSKH, RoleCode.TEACHER, RoleCode.TA, RoleCode.STUDENT}


def notification_badges(request):
    """Chuông thông báo chung: số chưa xem + vài thông báo mới nhất (CSKH, GV, TA, Học viên)."""
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return {}
    roles = get_role_codes(user)
    if not roles & BELL_ROLES:
        return {}
    from . import notifications, services

    is_staff_bell = bool(roles & {RoleCode.CSKH, RoleCode.TEACHER, RoleCode.TA})
    data = {
        "show_notification_bell": True,
        "notification_unread_count": notifications.unread_notification_count(user),
        "notification_recent": list(notifications.notifications_for(user)[: notifications.RECENT_LIMIT]),
        "notification_list_url": reverse("learning:notification_list" if is_staff_bell else "portal:notifications"),
    }
    if roles & {RoleCode.TEACHER, RoleCode.TA}:
        data["pending_review_count"] = services.pending_review_count(user)
    return data
