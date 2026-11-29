"""
D7 – Chăm sóc và hỗ trợ học viên (ERD Bảng 19–23). Tiến trình DFD 4.1–4.3.

- CSKH: dịch vụ, đăng ký, học phí, lịch học, chuyển lớp, học bù, phản ánh.
- Trợ giảng: bài học, bài tập, phát âm, kỹ thuật trong buổi học.
CONVERSATION/MESSAGE là hội thoại nội bộ CRM; không gửi/nhận hai chiều với Facebook.
"""
from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.core.constraints import choices_check


class SupportScope(models.TextChoices):
    SERVICE = "SERVICE", "Hỗ trợ dịch vụ (CSKH)"
    LEARNING = "LEARNING", "Hỗ trợ học tập (Trợ giảng)"


class ConversationType(models.TextChoices):
    SERVICE_SUPPORT = "SERVICE_SUPPORT", "Hỗ trợ dịch vụ"
    LEARNING_SUPPORT = "LEARNING_SUPPORT", "Hỗ trợ học tập"


class ConversationChannel(models.TextChoices):
    CRM_CHAT = "CRM_CHAT", "Tin nhắn nội bộ CRM"
    FACEBOOK = "FACEBOOK", "Facebook Messenger"
    ZALO = "ZALO", "Zalo"
    PHONE = "PHONE", "Điện thoại"


class ConversationStatus(models.TextChoices):
    PENDING = "PENDING", "Chờ tiếp nhận"
    IN_PROGRESS = "IN_PROGRESS", "Đang xử lý"
    CLOSED = "CLOSED", "Đã đóng"


class Conversation(models.Model):
    """Bảng 19. CONVERSATION."""

    ConversationType = ConversationType
    Channel = ConversationChannel
    ConversationStatus = ConversationStatus

    conversation_id = models.BigAutoField(primary_key=True)
    student = models.ForeignKey("students.Student", on_delete=models.PROTECT, db_column="student_id",
                                related_name="conversations", verbose_name="Học viên")
    conversation_type = models.CharField("Loại hội thoại", max_length=30, choices=ConversationType.choices)
    subject = models.CharField("Chủ đề", max_length=200, null=True, blank=True)
    channel = models.CharField("Kênh trao đổi", max_length=30, choices=ConversationChannel.choices,
                               default=ConversationChannel.CRM_CHAT)
    created_by = models.ForeignKey("accounts.Staff", on_delete=models.PROTECT, null=True, blank=True, db_column="created_by",
                                   related_name="created_conversations", verbose_name="Nhân viên tạo (nếu có)")
    assigned_to = models.ForeignKey("accounts.Staff", on_delete=models.PROTECT, null=True, blank=True,
                                    db_column="assigned_to", related_name="assigned_conversations",
                                    verbose_name="Nhân viên phụ trách")
    # Lưu con trỏ tin nhắn cuối cùng đã đọc theo từng User ID; không cần tạo bảng đọc riêng.
    read_cursors = models.JSONField("Mốc đã đọc theo người dùng", default=dict, blank=True)
    conversation_status = models.CharField("Trạng thái", max_length=20, choices=ConversationStatus.choices,
                                           default=ConversationStatus.PENDING)
    started_at = models.DateTimeField("Bắt đầu", default=timezone.now)
    closed_at = models.DateTimeField("Kết thúc", null=True, blank=True)

    class Meta:
        db_table = "conversation"
        verbose_name = "Hội thoại"
        verbose_name_plural = "Hội thoại"
        ordering = ["-started_at"]
        constraints = [
            choices_check("conversation_type", ConversationType.choices, "conversation"),
            choices_check("channel", ConversationChannel.choices, "conversation"),
            choices_check("conversation_status", ConversationStatus.choices, "conversation"),
            models.CheckConstraint(
                condition=models.Q(conversation_status="CLOSED", closed_at__isnull=False)
                | models.Q(conversation_status__in=["PENDING", "IN_PROGRESS"], closed_at__isnull=True),
                name="ck_conversation_closed_at_consistent",
            ),
        ]

    def __str__(self):
        return f"#{self.conversation_id} {self.subject or self.get_conversation_type_display()} – {self.student.full_name}"


class MessageType(models.TextChoices):
    TEXT = "TEXT", "Văn bản"
    ATTACHMENT = "ATTACHMENT", "Tệp đính kèm"


class MessageStatus(models.TextChoices):
    SENT = "SENT", "Đã gửi"
    READ = "READ", "Đã xem"


class Message(models.Model):
    """Bảng 20. MESSAGE – sender là tài khoản Django (nhân viên hoặc học viên)."""

    MessageType = MessageType
    MessageStatus = MessageStatus

    message_id = models.BigAutoField(primary_key=True)
    conversation = models.ForeignKey(Conversation, on_delete=models.PROTECT, db_column="conversation_id",
                                     related_name="messages", verbose_name="Hội thoại")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, db_column="sender_id",
                               related_name="crm_messages", verbose_name="Người gửi")
    message_type = models.CharField("Loại tin nhắn", max_length=30, choices=MessageType.choices,
                                    default=MessageType.TEXT)
    content = models.TextField("Nội dung", null=True, blank=True)
    attachment_url = models.URLField("Tệp đính kèm (link)", max_length=1000, null=True, blank=True)
    sent_at = models.DateTimeField("Thời điểm gửi", default=timezone.now)
    message_status = models.CharField("Trạng thái", max_length=20, choices=MessageStatus.choices,
                                      default=MessageStatus.SENT)

    class Meta:
        db_table = "message"
        verbose_name = "Tin nhắn nội bộ"
        verbose_name_plural = "Tin nhắn nội bộ"
        ordering = ["sent_at", "message_id"]
        constraints = [
            choices_check("message_type", MessageType.choices, "message"),
            choices_check("message_status", MessageStatus.choices, "message"),
            models.CheckConstraint(
                condition=(models.Q(content__isnull=False) & ~models.Q(content=""))
                | (models.Q(attachment_url__isnull=False) & ~models.Q(attachment_url="")),
                name="ck_message_has_content_or_attachment",
            ),
        ]

    def __str__(self):
        return f"Tin #{self.message_id} – {self.sender}"


class TicketCategory(models.TextChoices):
    # Nhóm dịch vụ – CSKH
    REGISTRATION = "REGISTRATION", "Đăng ký / thông tin khóa học"
    TUITION = "TUITION", "Học phí"
    SCHEDULE = "SCHEDULE", "Lịch học"
    CLASS_TRANSFER = "CLASS_TRANSFER", "Chuyển lớp"
    MAKEUP_CLASS = "MAKEUP_CLASS", "Học bù"
    SERVICE_FEEDBACK = "SERVICE_FEEDBACK", "Phản ánh dịch vụ"
    # Nhóm học tập – Trợ giảng
    LESSON_QUESTION = "LESSON_QUESTION", "Thắc mắc bài học"
    ASSIGNMENT_HELP = "ASSIGNMENT_HELP", "Hỗ trợ bài tập"
    PRONUNCIATION_PRACTICE = "PRONUNCIATION_PRACTICE", "Luyện tập phát âm"
    TECHNICAL = "TECHNICAL", "Sự cố kỹ thuật trong buổi học"


SERVICE_CATEGORIES = {"REGISTRATION", "TUITION", "SCHEDULE", "CLASS_TRANSFER", "MAKEUP_CLASS", "SERVICE_FEEDBACK"}
LEARNING_CATEGORIES = {"LESSON_QUESTION", "ASSIGNMENT_HELP", "PRONUNCIATION_PRACTICE", "TECHNICAL"}


class Priority(models.TextChoices):
    LOW = "LOW", "Thấp"
    MEDIUM = "MEDIUM", "Trung bình"
    HIGH = "HIGH", "Cao"


class TicketStatus(models.TextChoices):
    NEW = "NEW", "Mới tiếp nhận"
    IN_PROGRESS = "IN_PROGRESS", "Đang xử lý"
    WAITING_RESPONSE = "WAITING_RESPONSE", "Chờ học viên phản hồi"
    RESOLVED = "RESOLVED", "Đã giải quyết"
    CLOSED = "CLOSED", "Đã đóng"


class CareTicket(models.Model):
    """Bảng 21. CARE_TICKET."""

    TicketCategory = TicketCategory
    Priority = Priority
    TicketStatus = TicketStatus
    OPEN_STATUSES = (TicketStatus.NEW, TicketStatus.IN_PROGRESS, TicketStatus.WAITING_RESPONSE)

    care_ticket_id = models.BigAutoField(primary_key=True)
    student = models.ForeignKey("students.Student", on_delete=models.PROTECT, db_column="student_id",
                                related_name="care_tickets", verbose_name="Học viên")
    conversation = models.ForeignKey(Conversation, on_delete=models.PROTECT, null=True, blank=True,
                                     db_column="conversation_id", related_name="tickets",
                                     verbose_name="Hội thoại liên quan")
    ticket_category = models.CharField("Nhóm yêu cầu", max_length=50, choices=TicketCategory.choices)
    title = models.CharField("Tiêu đề", max_length=200)
    description = models.TextField("Nội dung yêu cầu")
    priority = models.CharField("Mức ưu tiên", max_length=20, choices=Priority.choices, default=Priority.MEDIUM)
    assigned_to = models.ForeignKey("accounts.Staff", on_delete=models.PROTECT, null=True, blank=True,
                                    db_column="assigned_to", related_name="assigned_tickets",
                                    verbose_name="Nhân viên phụ trách")
    ticket_status = models.CharField("Trạng thái xử lý", max_length=30, choices=TicketStatus.choices,
                                     default=TicketStatus.NEW)
    created_at = models.DateTimeField("Thời điểm tạo", default=timezone.now)
    updated_at = models.DateTimeField("Thời điểm cập nhật", auto_now=True)
    resolved_at = models.DateTimeField("Thời điểm hoàn tất", null=True, blank=True)
    due_at = models.DateTimeField("Hạn xử lý", null=True, blank=True)

    class Meta:
        db_table = "care_ticket"
        verbose_name = "Yêu cầu hỗ trợ (Care Ticket)"
        verbose_name_plural = "Yêu cầu hỗ trợ (Care Ticket)"
        ordering = ["-created_at"]
        constraints = [
            choices_check("ticket_category", TicketCategory.choices, "care_ticket"),
            choices_check("priority", Priority.choices, "care_ticket"),
            choices_check("ticket_status", TicketStatus.choices, "care_ticket"),
            models.CheckConstraint(
                condition=models.Q(ticket_status__in=["RESOLVED", "CLOSED"], resolved_at__isnull=False)
                | models.Q(ticket_status__in=["NEW", "IN_PROGRESS", "WAITING_RESPONSE"], resolved_at__isnull=True),
                name="ck_care_ticket_resolved_at_consistent",
            ),
        ]

    def __str__(self):
        return f"CT{self.care_ticket_id} – {self.title}"

    @property
    def is_overdue(self):
        return bool(self.due_at and self.ticket_status in self.OPEN_STATUSES and self.due_at < timezone.now())

    @property
    def scope(self):
        return SupportScope.LEARNING if self.ticket_category in LEARNING_CATEGORIES else SupportScope.SERVICE

    @property
    def scope_label(self):
        return SupportScope(self.scope).label


class TicketHistory(models.Model):
    """Bảng 22. TICKET_HISTORY – chỉ thêm, ghi cùng transaction với CARE_TICKET."""

    ticket_history_id = models.BigAutoField(primary_key=True)
    care_ticket = models.ForeignKey(CareTicket, on_delete=models.PROTECT, db_column="care_ticket_id",
                                    related_name="history", verbose_name="Ticket")
    old_status = models.CharField("Trạng thái trước", max_length=30, choices=TicketStatus.choices,
                                  null=True, blank=True)
    new_status = models.CharField("Trạng thái sau", max_length=30, choices=TicketStatus.choices)
    changed_by = models.ForeignKey("accounts.Staff", on_delete=models.PROTECT, db_column="changed_by",
                                   related_name="ticket_changes", verbose_name="Người thực hiện")
    change_note = models.TextField("Ghi chú", null=True, blank=True)
    changed_at = models.DateTimeField("Thời điểm", default=timezone.now)
    old_assigned_to = models.ForeignKey("accounts.Staff", on_delete=models.PROTECT, null=True, blank=True,
                                        db_column="old_assigned_to", related_name="ticket_handover_from",
                                        verbose_name="Phụ trách cũ")
    new_assigned_to = models.ForeignKey("accounts.Staff", on_delete=models.PROTECT, null=True, blank=True,
                                        db_column="new_assigned_to", related_name="ticket_handover_to",
                                        verbose_name="Phụ trách mới")

    class Meta:
        db_table = "ticket_history"
        verbose_name = "Lịch sử xử lý ticket"
        verbose_name_plural = "Lịch sử xử lý ticket"
        ordering = ["changed_at", "ticket_history_id"]
        constraints = [
            choices_check("new_status", TicketStatus.choices, "ticket_history"),
        ]

    def __str__(self):
        return f"CT{self.care_ticket_id}: {self.old_status or '∅'} → {self.new_status}"


class ActivityType(models.TextChoices):
    # Hoạt động CSKH
    PERIODIC_CARE = "PERIODIC_CARE", "Chăm sóc định kỳ"
    SERVICE_SUPPORT = "SERVICE_SUPPORT", "Hỗ trợ dịch vụ"
    SCHEDULE_REMINDER = "SCHEDULE_REMINDER", "Nhắc lịch học / học bù"
    RE_ENROLLMENT_CARE = "RE_ENROLLMENT_CARE", "Tư vấn tái đăng ký"
    # Hoạt động hỗ trợ học tập – Trợ giảng
    LEARNING_SUPPORT = "LEARNING_SUPPORT", "Hỗ trợ bài học / bài tập"
    PRONUNCIATION_SUPPORT = "PRONUNCIATION_SUPPORT", "Hỗ trợ luyện phát âm"
    TECHNICAL_SUPPORT = "TECHNICAL_SUPPORT", "Hỗ trợ kỹ thuật buổi học"


CSKH_ACTIVITY_TYPES = {"PERIODIC_CARE", "SERVICE_SUPPORT", "SCHEDULE_REMINDER", "RE_ENROLLMENT_CARE"}
TA_ACTIVITY_TYPES = {"LEARNING_SUPPORT", "PRONUNCIATION_SUPPORT", "TECHNICAL_SUPPORT"}


class CareActivity(models.Model):
    """Bảng 23. CARE_ACTIVITY – BẢNG LEGACY (chỉ lưu trữ).

    Phân hệ Care hiện chỉ gồm Conversation và Care Ticket. Bảng được giữ nguyên để bảo toàn
    lịch sử chăm sóc cũ; không còn màn hình tạo/sửa và không được ghi mới từ giao diện.
    """

    ActivityType = ActivityType

    care_activity_id = models.BigAutoField(primary_key=True)
    student = models.ForeignKey("students.Student", on_delete=models.PROTECT, db_column="student_id",
                                related_name="care_activities", verbose_name="Học viên")
    care_ticket = models.ForeignKey(CareTicket, on_delete=models.PROTECT, null=True, blank=True,
                                    db_column="care_ticket_id", related_name="activities",
                                    verbose_name="Ticket liên quan")
    conversation = models.ForeignKey(Conversation, on_delete=models.PROTECT, null=True, blank=True,
                                    db_column="conversation_id", related_name="activities",
                                    verbose_name="Hội thoại liên quan")
    performed_by = models.ForeignKey("accounts.Staff", on_delete=models.PROTECT, db_column="performed_by",
                                     related_name="care_activities", verbose_name="Người thực hiện")
    activity_type = models.CharField("Loại hoạt động", max_length=50, choices=ActivityType.choices)
    content = models.TextField("Nội dung chăm sóc")
    result = models.TextField("Kết quả", null=True, blank=True)
    next_action_at = models.DateTimeField("Dự kiến thực hiện tiếp", null=True, blank=True)
    activity_at = models.DateTimeField("Thời điểm thực hiện", default=timezone.now)

    class Meta:
        db_table = "care_activity"
        verbose_name = "Hoạt động chăm sóc"
        verbose_name_plural = "Hoạt động chăm sóc"
        ordering = ["-activity_at"]
        constraints = [choices_check("activity_type", ActivityType.choices, "care_activity")]

    def __str__(self):
        return f"{self.get_activity_type_display()} – {self.student.full_name}"
