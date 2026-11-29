from apps.core.rbac import RoleCode, get_staff, has_role
from . import services
from .models import Conversation, ConversationType


def care_unread_count(request):
    """Số tin nhắn chưa đọc trong phạm vi nhân viên hiện tại; không tạo Notification."""
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return {"care_unread_count": 0}
    if has_role(user, RoleCode.ADMIN):
        qs = Conversation.objects.filter(channel="CRM_CHAT")
    elif has_role(user, RoleCode.CSKH):
        qs = Conversation.objects.filter(channel="CRM_CHAT")
    elif has_role(user, RoleCode.TA):
        staff = get_staff(user)
        from .models import LEARNING_CATEGORIES
        qs = Conversation.objects.filter(
            channel="CRM_CHAT",
            tickets__ticket_category__in=LEARNING_CATEGORIES,
            tickets__assigned_to=staff,
        ).distinct()
    else:
        return {"care_unread_count": 0}
    total = 0
    for conv in qs.only("pk", "student_id", "conversation_type", "read_cursors"):
        total += services.conversation_unread_count(user, conv)
    return {"care_unread_count": total}
