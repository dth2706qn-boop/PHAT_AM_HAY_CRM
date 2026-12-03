"""Thông báo chung (chuông thông báo) cho nhân sự và học viên.

| Người nhận                     | Sự kiện                                                        |
|--------------------------------|----------------------------------------------------------------|
| Giáo viên / Trợ giảng của lớp  | Học viên nộp bài, nộp lại bài                                  |
| Học viên                       | Được giao bài tập mới; bài nộp đã được chấm; trung tâm trả lời |
| CSKH                           | Học viên nhắn tin (hội thoại nội bộ); tin nhắn Facebook mới    |
| Trợ giảng được giao Ticket học tập | Học viên nhắn tin trong hội thoại có Ticket đó             |

Trạng thái Chưa xem/Đã xem (read_at) độc lập với trạng thái nghiệp vụ. Tin nhắn của cùng một hội thoại được gom
vào một thông báo chưa xem (cập nhật nội dung + đưa lên đầu) để không làm ngập danh sách.
"""
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.urls import reverse
from django.utils import timezone

from .models import Notification, NotificationType

RECENT_LIMIT = 8


def _short(text, n=90):
    text = " ".join((text or "").split())
    return text if len(text) <= n else text[: n - 1] + "…"


def notify(users, *, kind, title, message, target_url="", submission=None, group_key=""):
    """Tạo thông báo "Chưa xem" cho từng người nhận.

    Có submission: cập nhật thông báo theo người nhận, lượt nộp và loại thông báo.
    Có group_key (không có submission): nếu người nhận còn một thông báo CHƯA XEM cùng khóa, cập nhật nội dung/thời gian và đưa lên đầu
    thay vì tạo thêm (ví dụ nhiều tin nhắn liên tiếp trong một hội thoại).
    """
    now = timezone.now()
    created = 0
    for user in {u for u in users if u is not None}:
        if submission is not None:
            # Một người nhận chỉ có một thông báo mỗi loại cho mỗi lượt nộp.
            # Khi công bố lại kết quả, cập nhật thông báo và đánh dấu chưa xem.
            _, was_created = Notification.objects.update_or_create(
                recipient=user, submission=submission, notification_type=kind,
                defaults={
                    "title": title[:255], "message": message,
                    "target_url": target_url, "group_key": group_key,
                    "created_at": now, "read_at": None,
                },
            )
            created += int(was_created)
            continue
        if group_key:
            existing = Notification.objects.filter(recipient=user, group_key=group_key, read_at__isnull=True).first()
            if existing:
                existing.title, existing.message, existing.created_at = title[:255], message, now
                existing.target_url = target_url or existing.target_url
                existing.save(update_fields=["title", "message", "created_at", "target_url"])
                continue
        Notification.objects.create(recipient=user, notification_type=kind, title=title[:255], message=message,
                                    target_url=target_url, submission=submission, group_key=group_key,
                                    created_at=now)
        created += 1
    return created


# ---------------------------------------------------------------------------
# Người nhận
# ---------------------------------------------------------------------------
def _active_users(**filters):
    return list(get_user_model().objects.filter(is_active=True, **filters).distinct())


def class_staff_users(class_obj):
    return _active_users(staff_profile__staff_status="ACTIVE",
                         staff_profile__class_assignments__class_obj=class_obj,
                         staff_profile__class_assignments__assignment_status="ACTIVE")


def cskh_users():
    return _active_users(groups__name="CSKH", staff_profile__staff_status="ACTIVE")


# ---------------------------------------------------------------------------
# Sự kiện
# ---------------------------------------------------------------------------
def notify_class_staff(*, submission, attempt):
    """Học viên nộp / nộp lại bài → GV & TA đang phụ trách lớp."""
    rec = submission.recipient
    a, student = rec.assignment, rec.enrollment.student
    resubmit = attempt > 1
    when = timezone.localtime(submission.submitted_at).strftime("%H:%M %d/%m/%Y")
    title = f"{student.full_name} {'nộp lại' if resubmit else 'nộp'} bài “{a.title}”"
    message = f"Lớp {a.class_obj.class_name} · nộp lúc {when}" + (f" · lần nộp thứ {attempt}" if resubmit else "")
    return notify(class_staff_users(a.class_obj), submission=submission, title=title, message=message,
                  kind=NotificationType.RESUBMISSION if resubmit else NotificationType.NEW_SUBMISSION,
                  target_url=reverse("feedback:submission_review", args=[submission.pk]))


def notify_student_new_assignment(recipient):
    """Giao bài tập → học viên nhận bài."""
    student = recipient.enrollment.student
    if not student.user_id:
        return 0
    a = recipient.assignment
    due = f" · hạn nộp {timezone.localtime(a.due_at):%H:%M %d/%m/%Y}" if a.due_at else ""
    return notify([student.user], kind=NotificationType.NEW_ASSIGNMENT, title=f"Bài tập mới: “{a.title}”",
                  message=f"Lớp {a.class_obj.class_name}{due}",
                  target_url=reverse("portal:assignment_detail", args=[recipient.pk]))


def notify_student_graded(feedback):
    """Nhận xét bài nộp được duyệt (Đã chấm) → học viên."""
    sub = feedback.submission
    if sub is None:
        return 0
    rec = sub.recipient
    student = rec.enrollment.student
    if not student.user_id:
        return 0
    score = f" · điểm {feedback.score:g}/10".replace(".", ",") if feedback.score is not None else ""
    return notify([student.user], kind=NotificationType.SUBMISSION_GRADED, submission=sub,
                  title=f"Bài “{rec.assignment.title}” đã được chấm",
                  message=f"Giáo viên đã nhận xét bài nộp của bạn{score}. Bạn có thể nộp lại để giáo viên đánh giá tiếp.",
                  target_url=reverse("portal:assignment_detail", args=[rec.pk]))


def notify_conversation_message(message):
    """Tin nhắn hội thoại nội bộ.

    - Học viên gửi → CSKH (+ Trợ giảng đang được giao Ticket học tập của hội thoại).
    - Nhân sự gửi → học viên.
    """
    conv = message.conversation
    student = conv.student
    sender = message.sender
    preview = _short(message.content or "[Tệp đính kèm]")
    if student.user_id and sender is not None and sender.pk == student.user_id:
        from apps.care.models import LEARNING_CATEGORIES
        staff_users = cskh_users() + _active_users(
            staff_profile__staff_status="ACTIVE",
            staff_profile__assigned_tickets__conversation=conv,
            staff_profile__assigned_tickets__ticket_category__in=LEARNING_CATEGORIES)
        return notify([u for u in staff_users if u.pk != sender.pk], kind=NotificationType.NEW_MESSAGE,
                      title=f"Tin nhắn mới từ {student.full_name}", message=preview,
                      target_url=reverse("care:conversation_detail", args=[conv.pk]), group_key=f"conv:{conv.pk}")
    if student.user_id:
        return notify([student.user], kind=NotificationType.STAFF_REPLY, title="Trung tâm đã trả lời tin nhắn của bạn",
                      message=preview, target_url=reverse("portal:conversation", args=[conv.pk]),
                      group_key=f"conv-reply:{conv.pk}")
    return 0


def notify_facebook_message(inbound):
    """Tin nhắn Facebook mới → CSKH (gom theo người gửi)."""
    name = inbound.sender_name or "Khách Facebook"
    return notify(cskh_users(), kind=NotificationType.FACEBOOK_MESSAGE, title=f"Tin nhắn Facebook mới từ {name}",
                  message=_short(inbound.content or f"[{inbound.attachment_type or 'Tệp đính kèm'}]"),
                  target_url=reverse("crm:facebook_detail", args=[inbound.pk]), group_key=f"fb:{inbound.sender_id}")


# ---------------------------------------------------------------------------
# Truy vấn / trạng thái
# ---------------------------------------------------------------------------
def notifications_for(user):
    return Notification.objects.filter(recipient=user)


def unread_notification_count(user):
    if not user.is_authenticated:
        return 0
    return Notification.objects.filter(recipient=user, read_at__isnull=True).count()


def mark_notification_read(*, notification, user):
    """Chưa xem → Đã xem. Không thay đổi trạng thái nghiệp vụ (ví dụ trạng thái chấm của bài nộp)."""
    if notification.recipient_id != user.pk:
        raise PermissionDenied("Thông báo không thuộc tài khoản của bạn.")
    if notification.read_at is None:
        notification.read_at = timezone.now()
        notification.save(update_fields=["read_at"])
    return notification


def mark_all_notifications_read(user):
    return Notification.objects.filter(recipient=user, read_at__isnull=True).update(read_at=timezone.now())
