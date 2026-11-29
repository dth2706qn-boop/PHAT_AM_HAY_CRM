import logging

from django import template
from django.utils import timezone

from apps.core.rbac import (
    RoleCode,
    get_student,
    has_role,
)
from apps.feedback.models import Feedback
from apps.learning.models import AssignmentRecipient
from apps.training.models import Enrollment, Session

register = template.Library()
logger = logging.getLogger(__name__)


def _first(queryset, *ordering):
    """Lấy bản ghi đầu tiên an toàn.

    Luôn tạo truy vấn mới với order_by() rồi mới cắt [:1] và chuyển thành list,
    nên không bao giờ gặp lỗi "Cannot reorder a query once a slice has been taken"
    (lỗi này xảy ra khi gọi .first()/.order_by() trên queryset đã bị cắt).
    """
    rows = list(queryset.order_by(*ordering)[:1])
    return rows[0] if rows else None


def _unread_total(user, student):
    from apps.care import services as care_services
    from apps.care.models import Conversation

    conversations = Conversation.objects.filter(student=student, channel="CRM_CHAT").only("pk", "read_cursors")
    return sum(care_services.conversation_unread_count(user, c) for c in conversations)


@register.simple_tag(takes_context=True)
def unread_conversation_count(context):
    """Tổng tin nhắn chưa đọc của học viên; dùng làm dấu đỏ trên liên kết Tin nhắn."""
    request = context.get("request")
    if request is None or not getattr(request, "user", None) or not request.user.is_authenticated:
        return 0
    if not has_role(request.user, RoleCode.STUDENT):
        return 0
    student = get_student(request.user)
    if student is None:
        return 0
    try:
        return _unread_total(request.user, student)
    except Exception:  # Không để huy hiệu tin nhắn làm sập cả trang.
        logger.exception("Không đếm được tin nhắn chưa đọc của học viên %s", student.pk)
        return 0


def _sidebar_data(request, student, data):
    data["sidebar_student"] = student
    data["sidebar_unread"] = _unread_total(request.user, student)
    data["sidebar_open_tickets"] = student.care_tickets.filter(
        ticket_status__in=["NEW", "IN_PROGRESS", "WAITING_RESPONSE"]
    ).count()

    # Khóa học ACTIVE của chính học viên
    enrollment = _first(
        Enrollment.objects.filter(student=student, enrollment_status="ACTIVE").select_related("course", "class_obj"),
        "enrollment_id",
    )
    data["sidebar_enrollment"] = enrollment

    # Hai buổi học sắp tới
    if enrollment and enrollment.class_obj_id:
        sessions = list(
            Session.objects.filter(
                class_obj_id=enrollment.class_obj_id,
                session_status="SCHEDULED",
                session_date__gte=timezone.localdate(),
            ).select_related("lesson").order_by("session_date", "start_time")[:2]
        )
        data["sidebar_sessions"] = sessions
        data["sidebar_next"] = sessions[0] if sessions else None

    # Bài tập chưa có bài nộp cuối
    data["sidebar_todo"] = _first(
        AssignmentRecipient.objects.filter(
            enrollment__student=student,
            recipient_status="ASSIGNED",
            assignment__assignment_status="PUBLISHED",
        ).exclude(submissions__is_final=True).select_related("assignment"),
        "assignment__due_at", "pk",
    )

    # Feedback đã duyệt mới nhất
    data["sidebar_feedback"] = _first(
        Feedback.objects.filter(enrollment__student=student, feedback_status="APPROVED"),
        "-reviewed_at", "-pk",
    )


@register.inclusion_tag("portal/_shared_sidebar.html")
def student_sidebar(request):
    """
    Sidebar chung trên mọi trang của cổng học viên.

    Chỉ hiển thị dữ liệu của tài khoản học viên đang đăng nhập. Nếu một truy vấn
    của sidebar lỗi, lỗi được ghi vào log và sidebar hiển thị phần còn lại –
    trang chính của học viên vẫn mở được.
    """
    data = {
        "sidebar_student": None,
        "sidebar_enrollment": None,
        "sidebar_sessions": [],
        "sidebar_next": None,
        "sidebar_todo": None,
        "sidebar_feedback": None,
        "sidebar_unread": 0,
        "sidebar_open_tickets": 0,
    }

    if request is None or not request.user.is_authenticated:
        return data
    if not has_role(request.user, RoleCode.STUDENT):
        return data

    student = get_student(request.user)
    if student is None:
        return data

    try:
        _sidebar_data(request, student, data)
    except Exception:
        logger.exception("Sidebar cổng học viên lỗi (học viên %s)", student.pk)
    return data
