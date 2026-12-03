"""
Tầng nghiệp vụ D7 – Tiến trình 4.2 (tiếp nhận, phân loại) và 4.3 (xử lý yêu cầu hỗ trợ).

Phân công theo phạm vi:
- Nhóm dịch vụ (SERVICE) → CSKH.  - Nhóm học tập (LEARNING) → Trợ giảng của lớp học viên.
CSKH có thể chuyển yêu cầu nhóm học tập cho Trợ giảng (DFD 4.2).
"""
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from apps.core.rbac import RoleCode, get_staff, get_student, has_role
from apps.core.services import require_staff, staff_teaches_student

from .models import (LEARNING_CATEGORIES, SERVICE_CATEGORIES, CareTicket,
                     Conversation, ConversationStatus, ConversationType, Message, SupportScope, TicketHistory,
                     TicketStatus)


# ---------------------------------------------------------------------------
# Quyền truy cập theo phạm vi
# ---------------------------------------------------------------------------
def staff_can_access_student(user, student):
    if has_role(user, RoleCode.CSKH):
        return True
    staff = get_staff(user)
    return has_role(user, RoleCode.TA, RoleCode.TEACHER) and staff_teaches_student(staff, student)


def _has_assigned_learning_ticket(user, conv):
    """Trợ giảng được vào hội thoại khi có Ticket học tập liên kết đang/đã giao cho mình."""
    staff = get_staff(user)
    if not staff or not has_role(user, RoleCode.TA):
        return False
    return conv.tickets.filter(
        ticket_category__in=LEARNING_CATEGORIES,
        assigned_to=staff,
    ).exists()


def can_view_conversation(user, conv):
    """Conversation là kênh chat dài hạn; quyền TA phát sinh từ Ticket được giao."""
    student = get_student(user)
    if student is not None and student.pk == conv.student_id:
        return True
    if has_role(user, RoleCode.ADMIN):
        return True
    if has_role(user, RoleCode.CSKH):
        return True
    if has_role(user, RoleCode.TA):
        return _has_assigned_learning_ticket(user, conv)
    return False


def conversation_unread_count(user, conversation):
    """Đếm tin nhắn chưa đọc của riêng user, không tính tin do chính user gửi."""
    cursor = (conversation.read_cursors or {}).get(str(user.pk), 0)
    return conversation.messages.filter(message_id__gt=cursor).exclude(sender=user).count()


@transaction.atomic
def mark_conversation_read(*, conversation, user):
    """Cập nhật mốc đọc riêng user trong JSONField hiện có của CONVERSATION."""
    if not can_view_conversation(user, conversation):
        raise PermissionDenied("Bạn không có quyền đọc hội thoại này.")
    last_id = conversation.messages.order_by("-message_id").values_list("message_id", flat=True).first() or 0
    locked = Conversation.objects.select_for_update().get(pk=conversation.pk)
    cursors = dict(locked.read_cursors or {})
    cursors[str(user.pk)] = max(int(cursors.get(str(user.pk), 0) or 0), int(last_id))
    locked.read_cursors = cursors
    locked.save(update_fields=["read_cursors"])
    conversation.read_cursors = cursors
    return last_id


def can_view_ticket(user, ticket):
    student = get_student(user)
    if student is not None and ticket.student_id == student.pk:
        return True
    if has_role(user, RoleCode.CSKH, RoleCode.ADMIN):
        return True
    staff = get_staff(user)
    return staff is not None and ticket.assigned_to_id == staff.pk


def _history(ticket, staff, old_status, new_status, note=None, old_assignee=None, new_assignee=None):
    TicketHistory.objects.create(care_ticket=ticket, old_status=old_status, new_status=new_status, changed_by=staff,
                                 change_note=note, old_assigned_to=old_assignee, new_assigned_to=new_assignee)


# ---------------------------------------------------------------------------
# Hội thoại nội bộ (CONVERSATION / MESSAGE)
# ---------------------------------------------------------------------------
@transaction.atomic
def open_conversation(*, student, conversation_type, subject, performed_by, channel="CRM_CHAT", first_message=None):
    """Nhân sự mở hội thoại với học viên (CONVERSATION.created_by → STAFF, NN)."""
    # Conversation do học viên khởi tạo; nhân sự chỉ mở hộ thay khi CSKH cần.
    staff = require_staff(performed_by, RoleCode.CSKH,
                          message="Chỉ CSKH có thể mở hội thoại thay học viên.")
    if conversation_type != ConversationType.SERVICE_SUPPORT:
        raise ValidationError("Trao đổi học tập phải đi qua Conversation của học viên và được mở quyền bằng Ticket.")
    conv = Conversation(student=student, conversation_type=conversation_type, subject=subject,
                        channel=channel, created_by=staff, conversation_status=ConversationStatus.IN_PROGRESS)
    conv.full_clean()
    conv.save()
    if first_message:
        send_message(conversation=conv, performed_by=performed_by, content=first_message)
    return conv


@transaction.atomic
def student_open_conversation(*, student, conversation_type, first_message, performed_by, subject=None):
    """Gửi tin vào một Conversation CRM duy nhất, lâu dài của học viên."""
    linked_student = get_student(performed_by)
    if linked_student is None or linked_student.pk != student.pk or not has_role(performed_by, RoleCode.STUDENT):
        raise PermissionDenied("Chỉ học viên có thể nhắn tin trong hội thoại của chính mình.")
    if student.student_status != "ACTIVE":
        raise ValidationError("Hồ sơ học viên đang ngừng hoạt động.")
    if conversation_type != ConversationType.SERVICE_SUPPORT:
        raise ValidationError("Học viên nhắn tin đến trung tâm; Ticket học tập sẽ liên kết Trợ giảng khi CSKH phân công.")

    # Không tạo hội thoại mới mỗi lần học viên nhắn. Tái sử dụng hội thoại CRM
    # lâu dài gần nhất của học viên; subject và assigned_to không tham gia luồng.
    conv = (
        Conversation.objects.select_for_update()
        .filter(student=student, channel="CRM_CHAT")
        .order_by("-started_at", "-conversation_id")
        .first()
    )
    if conv is None:
        conv = Conversation(
            student=student,
            conversation_type=ConversationType.SERVICE_SUPPORT,
            subject=None,
            channel="CRM_CHAT",
            created_by=None,
            assigned_to=None,
            conversation_status=ConversationStatus.IN_PROGRESS,
        )
        conv.full_clean()
        conv.save()
    send_message(conversation=conv, performed_by=performed_by, content=first_message)
    return conv


@transaction.atomic
def send_message(*, conversation, performed_by, content=None, attachment_url=None):
    if not can_view_conversation(performed_by, conversation):
        raise PermissionDenied("Bạn không tham gia hội thoại này.")
    # Conversation không có vòng đời tiếp nhận/đóng; trạng thái cũ trong DB chỉ
    # được giữ để tương thích dữ liệu lịch sử, không chi phối quyền gửi tin.
    if conversation.channel != "CRM_CHAT":
        raise ValidationError("Chỉ gửi tin nhắn trong hội thoại nội bộ CRM (Facebook: CSKH phản hồi trực tiếp trên Facebook).")
    content = (content or "").strip() or None
    attachment_url = (attachment_url or "").strip() or None
    if not content and not attachment_url:
        raise ValidationError("Tin nhắn phải có nội dung hoặc tệp đính kèm.")
    msg = Message(conversation=conversation, sender=performed_by, content=content, attachment_url=attachment_url,
                  message_type="ATTACHMENT" if attachment_url and not content else "TEXT")
    msg.full_clean()
    msg.save()
    from apps.learning.notifications import notify_conversation_message
    notify_conversation_message(msg)
    return msg


def accept_conversation(*, conversation, performed_by):
    raise ValidationError("Conversation là kênh nhắn tin lâu dài, không có thao tác tiếp nhận. Hãy phân công Ticket nếu cần giao việc.")


def assign_conversation(*, conversation, assignee, performed_by):
    raise ValidationError("Không phân công Conversation. Hãy tạo hoặc phân công Care Ticket liên kết.")


def close_conversation(*, conversation, performed_by):
    raise ValidationError("Conversation không đóng khi hoàn tất Ticket; chỉ cập nhật trạng thái Ticket.")


def reopen_conversation(*, conversation, performed_by):
    raise ValidationError("Conversation luôn duy trì để trao đổi; không cần mở lại.")


# ---------------------------------------------------------------------------
# Care Ticket
# ---------------------------------------------------------------------------
@transaction.atomic
def create_ticket(*, student, ticket_category, title, description, performed_by, priority="MEDIUM",
                  conversation=None, due_at=None):
    """CSKH tạo Ticket từ hội thoại/nguồn tiếp nhận rồi phân công cho nhân sự xử lý."""
    staff = require_staff(performed_by, RoleCode.CSKH,
                          message="CSKH tạo Ticket và phân công cho bộ phận xử lý; học viên gửi yêu cầu ban đầu qua hội thoại.")
    if not staff_can_access_student(performed_by, student):
        raise PermissionDenied("Bạn không phụ trách học viên này.")
    if student.student_status != "ACTIVE":
        raise ValidationError("Hồ sơ học viên đang ngừng hoạt động.")
    if conversation is not None and conversation.student_id != student.pk:
        raise ValidationError("Hội thoại phải thuộc đúng học viên.")
    ticket = CareTicket(student=student, ticket_category=ticket_category, title=title, description=description,
                        priority=priority, conversation=conversation, due_at=due_at)
    ticket.full_clean()
    ticket.save()
    if staff is not None:
        _history(ticket, staff, None, TicketStatus.NEW, "Tạo yêu cầu hỗ trợ")
    return ticket


def _validate_assignee(ticket, assignee):
    if assignee.staff_status != "ACTIVE" or not assignee.user.is_active:
        raise ValidationError("Nhân sự phụ trách phải có STAFF và tài khoản đang hoạt động.")
    if ticket.scope == SupportScope.LEARNING:
        if not (has_role(assignee.user, RoleCode.TA) and staff_teaches_student(assignee, ticket.student, "TEACHING_ASSISTANT")):
            raise ValidationError("Yêu cầu học tập phải giao cho Trợ giảng của lớp học viên.")
    elif not has_role(assignee.user, RoleCode.CSKH):
        raise ValidationError("Yêu cầu dịch vụ phải giao cho CSKH.")


@transaction.atomic
def assign_ticket(*, ticket, assignee, performed_by, note=None, new_category=None):
    """Phân loại lại / phân công (DB-26: lưu người phụ trách cũ & mới cùng transaction)."""
    # [UI-REDESIGN] Chỉ CSKH điều phối ticket; Quản lý theo dõi qua báo cáo tổng hợp.
    staff = require_staff(performed_by, RoleCode.CSKH, RoleCode.ADMIN, message="Chỉ CSKH hoặc Quản lý được phân công yêu cầu.")
    ticket = CareTicket.objects.select_for_update().get(pk=ticket.pk)
    if ticket.ticket_status == TicketStatus.CLOSED:
        raise ValidationError("Ticket đã đóng.")
    if new_category:
        ticket.ticket_category = new_category
    _validate_assignee(ticket, assignee)
    old_assignee, old_status = ticket.assigned_to, ticket.ticket_status
    ticket.assigned_to = assignee
    if ticket.ticket_status == TicketStatus.NEW:
        ticket.ticket_status = TicketStatus.IN_PROGRESS
    ticket.full_clean()
    ticket.save()
    _history(ticket, staff, old_status, ticket.ticket_status, note or "Phân công xử lý", old_assignee, assignee)
    return ticket


ALLOWED_TICKET_TRANSITIONS = {
    TicketStatus.NEW: {TicketStatus.IN_PROGRESS, TicketStatus.CLOSED},
    TicketStatus.IN_PROGRESS: {TicketStatus.WAITING_RESPONSE, TicketStatus.RESOLVED},
    TicketStatus.WAITING_RESPONSE: {TicketStatus.IN_PROGRESS, TicketStatus.RESOLVED},
    TicketStatus.RESOLVED: {TicketStatus.CLOSED, TicketStatus.IN_PROGRESS},
    TicketStatus.CLOSED: set(),
}


@transaction.atomic
def change_ticket_status(*, ticket, new_status, performed_by, note=None):
    staff = require_staff(performed_by, RoleCode.CSKH, RoleCode.TA, RoleCode.ADMIN)
    ticket = CareTicket.objects.select_for_update().get(pk=ticket.pk)
    if not (has_role(performed_by, RoleCode.CSKH, RoleCode.ADMIN) or ticket.assigned_to_id == staff.pk):
        raise PermissionDenied("Chỉ người phụ trách hoặc CSKH được cập nhật ticket.")
    if new_status not in ALLOWED_TICKET_TRANSITIONS[ticket.ticket_status]:
        raise ValidationError(f"Không thể chuyển {ticket.get_ticket_status_display()} → {TicketStatus(new_status).label}.")
    if new_status in (TicketStatus.RESOLVED,) and not (note or "").strip():
        raise ValidationError("Cần ghi kết quả xử lý khi đánh dấu đã giải quyết.")
    old = ticket.ticket_status
    ticket.ticket_status = new_status
    if new_status in (TicketStatus.RESOLVED, TicketStatus.CLOSED):
        ticket.resolved_at = ticket.resolved_at or timezone.now()
    else:
        ticket.resolved_at = None
    ticket.full_clean()
    ticket.save()
    _history(ticket, staff, old, new_status, note)
    return ticket


def tickets_for_user(user):
    qs = CareTicket.objects.select_related("student", "assigned_to")
    if has_role(user, RoleCode.CSKH, RoleCode.ADMIN):
        return qs
    staff = get_staff(user)
    if has_role(user, RoleCode.TA) and staff:
        return qs.filter(assigned_to=staff)
    return qs.none()




@transaction.atomic
def set_ticket_due(*, ticket, due_at, performed_by):
    """CSKH đặt/đổi hạn xử lý; ghi lịch sử để theo dõi trách nhiệm."""
    staff = require_staff(performed_by, RoleCode.CSKH, message="Chỉ CSKH được đặt hạn xử lý.")
    if ticket.ticket_status in (TicketStatus.RESOLVED, TicketStatus.CLOSED):
        raise ValidationError("Yêu cầu đã hoàn tất.")
    old = ticket.due_at
    ticket.due_at = due_at
    ticket.save(update_fields=["due_at", "updated_at"])
    from django.utils import timezone as tz
    fmt = lambda d: tz.localtime(d).strftime("%d/%m/%Y %H:%M") if d else "không đặt"
    _history(ticket, staff, ticket.ticket_status, ticket.ticket_status, f"Hạn xử lý: {fmt(old)} → {fmt(due_at)}")
    return ticket
