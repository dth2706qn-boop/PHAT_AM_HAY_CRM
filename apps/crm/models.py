"""
D1 – Lead và Nhật ký tư vấn (ERD Bảng 1–3). Tiến trình DFD 1.1–1.4.
"""
import os
import re
import uuid

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from apps.core.constraints import choices_check


def normalize_phone(phone: str) -> str:
    """Chuẩn hóa số điện thoại để kiểm tra trùng (ERD Bảng 1, ràng buộc 6)."""
    digits = re.sub(r"\D", "", phone or "")
    if digits.startswith("84") and len(digits) >= 11:
        digits = "0" + digits[2:]
    return digits


class LeadSource(models.TextChoices):
    FACEBOOK = "FACEBOOK", "Facebook"
    ZALO = "ZALO", "Zalo"
    WEBSITE = "WEBSITE", "Website"
    PHONE = "PHONE", "Điện thoại"
    WALK_IN = "WALK_IN", "Đến trực tiếp"
    REFERRAL = "REFERRAL", "Giới thiệu"
    OTHER = "OTHER", "Khác"


class LeadStatus(models.TextChoices):
    NEW = "NEW", "Mới"
    CONSULTING = "CONSULTING", "Đang tư vấn"
    REGISTERED = "REGISTERED", "Đã xác nhận đăng ký & thanh toán"
    CONVERTED = "CONVERTED", "Đã chuyển đổi"
    NOT_CONTINUING = "NOT_CONTINUING", "Không tiếp tục"


class Lead(models.Model):
    """Bảng 1. LEAD."""

    LeadSource = LeadSource
    LeadStatus = LeadStatus

    lead_id = models.BigAutoField(primary_key=True)
    full_name = models.CharField("Họ và tên", max_length=150)
    phone = models.CharField("Số điện thoại", max_length=20, db_index=True)
    email = models.EmailField("Email", null=True, blank=True)
    lead_source = models.CharField("Nguồn Lead", max_length=50, choices=LeadSource.choices)
    learning_need = models.TextField("Nhu cầu học tập", null=True, blank=True)
    initial_assessment = models.TextField("Đánh giá đầu vào", null=True, blank=True)
    lead_status = models.CharField("Trạng thái Lead", max_length=30,
                                   choices=LeadStatus.choices, default=LeadStatus.NEW)
    assigned_to = models.ForeignKey(
        "accounts.Staff", on_delete=models.PROTECT, null=True, blank=True,
        db_column="assigned_to", related_name="assigned_leads", verbose_name="CSKH phụ trách",
    )
    created_at = models.DateTimeField("Thời điểm tạo", default=timezone.now)
    updated_at = models.DateTimeField("Cập nhật gần nhất", auto_now=True)

    class Meta:
        db_table = "lead"
        verbose_name = "Khách hàng tiềm năng (Lead)"
        verbose_name_plural = "Khách hàng tiềm năng (Lead)"
        ordering = ["-created_at"]
        constraints = [
            choices_check("lead_status", LeadStatus.choices, "lead"),
            choices_check("lead_source", LeadSource.choices, "lead"),
        ]
        indexes = [models.Index(fields=["lead_status"], name="ix_lead_status")]

    def __str__(self):
        return f"L{self.lead_id:05d} – {self.full_name}" if self.lead_id else self.full_name

    @property
    def normalized_phone(self):
        return normalize_phone(self.phone)


class InteractionType(models.TextChoices):
    CONSULTATION = "CONSULTATION", "Tư vấn"
    FOLLOW_UP = "FOLLOW_UP", "Theo dõi / nhắc lịch"
    PLACEMENT_TEST = "PLACEMENT_TEST", "Kiểm tra đầu vào"
    REGISTRATION_CONFIRMED = "REGISTRATION_CONFIRMED", "Xác nhận đăng ký & thanh toán"
    OTHER = "OTHER", "Khác"


class Channel(models.TextChoices):
    PHONE = "PHONE", "Điện thoại"
    ZALO = "ZALO", "Zalo"
    FACEBOOK = "FACEBOOK", "Facebook Messenger"
    EMAIL = "EMAIL", "Email"
    IN_PERSON = "IN_PERSON", "Trực tiếp"
    OTHER = "OTHER", "Khác"


class ConsultationLog(models.Model):
    """Bảng 2. CONSULTATION_LOG – mỗi lần tư vấn là một bản ghi mới (không ghi đè)."""

    InteractionType = InteractionType
    Channel = Channel

    consultation_log_id = models.BigAutoField(primary_key=True)
    lead = models.ForeignKey(Lead, on_delete=models.PROTECT, db_column="lead_id",
                             related_name="consultation_logs", verbose_name="Lead")
    performed_by = models.ForeignKey("accounts.Staff", on_delete=models.PROTECT, db_column="performed_by",
                                     related_name="consultation_logs", verbose_name="Nhân viên thực hiện")
    interaction_type = models.CharField("Loại tương tác", max_length=50, choices=InteractionType.choices)
    channel = models.CharField("Kênh tương tác", max_length=30, choices=Channel.choices)
    content = models.TextField("Nội dung trao đổi")
    result = models.TextField("Kết quả tư vấn", null=True, blank=True)
    next_follow_up_at = models.DateTimeField("Dự kiến liên hệ tiếp", null=True, blank=True)
    interaction_at = models.DateTimeField("Thời điểm tương tác", default=timezone.now)
    # Theo dõi chỉnh sửa: bản gốc được giữ ở CONSULTATION_LOG_REVISION, không ghi đè mất lịch sử.
    updated_at = models.DateTimeField("Thời điểm chỉnh sửa gần nhất", null=True, blank=True)
    updated_by = models.ForeignKey("accounts.Staff", on_delete=models.PROTECT, null=True, blank=True,
                                   db_column="updated_by", related_name="edited_consultation_logs",
                                   verbose_name="Người chỉnh sửa gần nhất")

    class Meta:
        db_table = "consultation_log"
        verbose_name = "Nhật ký tư vấn"
        verbose_name_plural = "Nhật ký tư vấn"
        ordering = ["-interaction_at"]
        constraints = [
            choices_check("interaction_type", InteractionType.choices, "consultation_log"),
            choices_check("channel", Channel.choices, "consultation_log"),
        ]

    def __str__(self):
        return f"{self.lead} – {self.get_interaction_type_display()}"


class VerificationStatus(models.TextChoices):
    UNVERIFIED = "UNVERIFIED", "Chưa xác minh"
    LEAD = "LEAD", "Đã xác minh – Lead"
    STUDENT = "STUDENT", "Đã xác minh – Học viên"
    IGNORED = "IGNORED", "Không xử lý (spam/không liên quan)"


class InquiryType(models.TextChoices):
    REGISTRATION_CONFIRM = "REGISTRATION_CONFIRM", "Xác nhận đăng ký"
    INFO_CONFIRM = "INFO_CONFIRM", "Xác nhận thông tin"
    COURSE_CONSULT = "COURSE_CONSULT", "Tư vấn khóa học"
    TUITION = "TUITION", "Hỏi học phí"
    SCHEDULE = "SCHEDULE", "Hỏi lịch học"
    CURRICULUM = "CURRICULUM", "Hỏi chương trình học"
    OTHER = "OTHER", "Khác"


class FacebookInboundMessage(models.Model):
    """Bảng 3. FACEBOOK_INBOUND_MESSAGE – chỉ lưu tin nhắn ĐẾN (không gửi từ CRM)."""

    VerificationStatus = VerificationStatus

    facebook_message_id = models.BigAutoField(primary_key=True)
    external_message_id = models.CharField("Mã tin nhắn gốc (mid)", max_length=255, unique=True)
    sender_id = models.CharField("ID người gửi (PSID)", max_length=255, db_index=True)
    sender_name = models.CharField("Tên người gửi", max_length=150, null=True, blank=True)
    content = models.TextField("Nội dung", null=True, blank=True)
    attachment_url = models.URLField("Tệp đính kèm", max_length=1000, null=True, blank=True)
    received_at = models.DateTimeField("Thời điểm nhận", default=timezone.now)
    verification_status = models.CharField("Trạng thái xác minh", max_length=30,
                                           choices=VerificationStatus.choices,
                                           default=VerificationStatus.UNVERIFIED)
    linked_lead = models.ForeignKey(Lead, on_delete=models.PROTECT, null=True, blank=True,
                                    db_column="linked_lead_id", related_name="facebook_messages",
                                    verbose_name="Lead liên kết")
    linked_student = models.ForeignKey("students.Student", on_delete=models.PROTECT, null=True, blank=True,
                                       db_column="linked_student_id", related_name="facebook_messages",
                                       verbose_name="Học viên liên kết")
    conversation = models.ForeignKey("care.Conversation", on_delete=models.PROTECT, null=True, blank=True,
                                     db_column="conversation_id", related_name="facebook_messages",
                                     verbose_name="Hội thoại nội bộ liên kết")
    attachment_type = models.CharField("Loại tệp đính kèm", max_length=30, null=True, blank=True)
    inquiry_type = models.CharField("Nhóm nội dung", max_length=30, choices=InquiryType.choices,
                                    null=True, blank=True)
    acknowledged_at = models.DateTimeField("Thời điểm CSKH tiếp nhận", null=True, blank=True)
    acknowledged_by = models.ForeignKey("accounts.Staff", on_delete=models.PROTECT, null=True, blank=True,
                                        db_column="acknowledged_by", related_name="acknowledged_facebook_messages",
                                        verbose_name="CSKH tiếp nhận")
    # Dữ liệu mô phỏng do seed_demo tạo – luôn hiển thị nhãn DEMO, không lẫn với tin đồng bộ thật.
    is_demo = models.BooleanField("Dữ liệu DEMO", default=False)

    class Meta:
        db_table = "facebook_inbound_message"
        verbose_name = "Tin nhắn Facebook đến"
        verbose_name_plural = "Tin nhắn Facebook đến"
        ordering = ["-received_at"]
        constraints = [
            choices_check("verification_status", VerificationStatus.choices, "facebook_inbound_message"),
            models.CheckConstraint(
                condition=models.Q(inquiry_type__isnull=True)
                | models.Q(inquiry_type__in=[v for v, _ in InquiryType.choices]),
                name="ck_fb_msg_inquiry_type_valid",
            ),
            # DB-14: không đồng thời liên kết Lead và Student
            models.CheckConstraint(
                condition=models.Q(linked_lead__isnull=True) | models.Q(linked_student__isnull=True),
                name="ck_fb_msg_not_both_lead_student",
            ),
            # Conversation chỉ gắn khi đã xác định là học viên
            models.CheckConstraint(
                condition=models.Q(conversation__isnull=True) | models.Q(linked_student__isnull=False),
                name="ck_fb_msg_conversation_requires_student",
            ),
            # Trạng thái xác minh nhất quán với liên kết
            models.CheckConstraint(
                condition=(
                    models.Q(verification_status="LEAD", linked_lead__isnull=False)
                    | models.Q(verification_status="STUDENT", linked_student__isnull=False)
                    | models.Q(verification_status__in=["UNVERIFIED", "IGNORED"],
                               linked_lead__isnull=True, linked_student__isnull=True)
                ),
                name="ck_fb_msg_status_matches_link",
            ),
        ]

    def __str__(self):
        return f"FB {self.sender_name or self.sender_id} – {self.received_at:%d/%m %H:%M}"



# ---------------------------------------------------------------------------
# Lịch sử chỉnh sửa Nhật ký tư vấn
# ---------------------------------------------------------------------------
class ConsultationLogRevision(models.Model):
    """Ảnh chụp nội dung TRƯỚC và SAU mỗi lần CSKH sửa một dòng Nhật ký tư vấn (chỉ thêm mới)."""

    revision_id = models.BigAutoField(primary_key=True)
    consultation_log = models.ForeignKey(ConsultationLog, on_delete=models.PROTECT, db_column="consultation_log_id",
                                         related_name="revisions", verbose_name="Nhật ký tư vấn")
    edited_by = models.ForeignKey("accounts.Staff", on_delete=models.PROTECT, db_column="edited_by",
                                  related_name="consultation_log_revisions", verbose_name="Người chỉnh sửa")
    edited_at = models.DateTimeField("Thời điểm chỉnh sửa", default=timezone.now)
    old_content = models.TextField("Nội dung trước")
    old_result = models.TextField("Kết quả trước", null=True, blank=True)
    old_next_follow_up_at = models.DateTimeField("Hẹn liên hệ trước", null=True, blank=True)
    new_content = models.TextField("Nội dung sau")
    new_result = models.TextField("Kết quả sau", null=True, blank=True)
    new_next_follow_up_at = models.DateTimeField("Hẹn liên hệ sau", null=True, blank=True)
    edit_reason = models.CharField("Lý do chỉnh sửa", max_length=255, null=True, blank=True)

    class Meta:
        db_table = "consultation_log_revision"
        verbose_name = "Lịch sử chỉnh sửa nhật ký tư vấn"
        verbose_name_plural = "Lịch sử chỉnh sửa nhật ký tư vấn"
        ordering = ["-edited_at", "-revision_id"]

    def __str__(self):
        return f"Sửa nhật ký #{self.consultation_log_id} lúc {self.edited_at:%d/%m/%Y %H:%M}"


# ---------------------------------------------------------------------------
# Đánh giá đầu vào (CSKH ↔ Giáo viên)
# ---------------------------------------------------------------------------
class AssessmentStatus(models.TextChoices):
    WAITING_WORK = "WAITING_WORK", "Chờ bài test"
    PENDING = "PENDING", "Chờ đánh giá"
    ACCEPTED = "ACCEPTED", "Đã tiếp nhận"
    IN_PROGRESS = "IN_PROGRESS", "Đang đánh giá"
    COMPLETED = "COMPLETED", "Đã có kết quả"
    CANCELLED = "CANCELLED", "Đã hủy"


def assessment_upload_path(instance, filename):
    """Tệp lưu trong MEDIA_ROOT/assessments/<năm>/<tháng>/ với tên ngẫu nhiên (không lộ tên gốc)."""
    ext = os.path.splitext(filename)[1].lower()[:10]
    now = timezone.now()
    return f"assessments/{now:%Y}/{now:%m}/{uuid.uuid4().hex}{ext}"


SCORE_VALIDATORS = [MinValueValidator(0), MaxValueValidator(10)]


class PlacementAssessment(models.Model):
    """Yêu cầu đánh giá đầu vào: CSKH gửi bài làm/ghi âm của Lead, Giáo viên được phân công đánh giá."""

    AssessmentStatus = AssessmentStatus
    OPEN_STATUSES = (AssessmentStatus.WAITING_WORK, AssessmentStatus.PENDING, AssessmentStatus.ACCEPTED, AssessmentStatus.IN_PROGRESS)

    assessment_id = models.BigAutoField(primary_key=True)
    lead = models.ForeignKey(Lead, on_delete=models.PROTECT, db_column="lead_id",
                             related_name="placement_assessments", verbose_name="Lead")
    requested_by = models.ForeignKey("accounts.Staff", on_delete=models.PROTECT, db_column="requested_by",
                                     related_name="requested_assessments", verbose_name="CSKH gửi yêu cầu")
    assigned_teacher = models.ForeignKey("accounts.Staff", on_delete=models.PROTECT, db_column="assigned_teacher", null=True, blank=True,
                                         related_name="assigned_assessments", verbose_name="Giáo viên phụ trách")
    request_note = models.TextField("Nội dung cần đánh giá")
    candidate_work = models.TextField("Bài làm của ứng viên (văn bản)", null=True, blank=True)
    audio_file = models.FileField("File ghi âm", upload_to=assessment_upload_path, max_length=255,
                                  null=True, blank=True)
    audio_url = models.URLField("Link ghi âm (Drive/Cloud)", max_length=1000, null=True, blank=True)
    attachment_file = models.FileField("Tài liệu đính kèm", upload_to=assessment_upload_path, max_length=255,
                                       null=True, blank=True)
    attachment_url = models.URLField("Link tài liệu (Drive/Cloud)", max_length=1000, null=True, blank=True)
    assessment_status = models.CharField("Trạng thái", max_length=20, choices=AssessmentStatus.choices,
                                         default=AssessmentStatus.PENDING)
    requested_at = models.DateTimeField("Thời điểm gửi yêu cầu", default=timezone.now)
    accepted_at = models.DateTimeField("Thời điểm tiếp nhận", null=True, blank=True)
    started_at = models.DateTimeField("Thời điểm bắt đầu đánh giá", null=True, blank=True)
    evaluated_at = models.DateTimeField("Thời điểm đánh giá", null=True, blank=True)
    result_sent_at = models.DateTimeField("Thời điểm gửi kết quả", null=True, blank=True)
    cancelled_at = models.DateTimeField("Thời điểm hủy", null=True, blank=True)
    cancel_reason = models.CharField("Lý do hủy", max_length=255, null=True, blank=True)
    evaluated_by = models.ForeignKey("accounts.Staff", on_delete=models.PROTECT, null=True, blank=True,
                                     db_column="evaluated_by", related_name="evaluated_assessments",
                                     verbose_name="Người đánh giá")
    pronunciation_score = models.DecimalField("Điểm phát âm (0–10)", max_digits=4, decimal_places=1,
                                              null=True, blank=True, validators=SCORE_VALIDATORS)
    english_score = models.DecimalField("Điểm năng lực tiếng Anh (0–10)", max_digits=4, decimal_places=1,
                                        null=True, blank=True, validators=SCORE_VALIDATORS)
    pronunciation_result = models.TextField("Nhận xét phát âm", null=True, blank=True)
    english_result = models.TextField("Nhận xét năng lực tiếng Anh", null=True, blank=True)
    recommended_level = models.CharField("Trình độ đề xuất", max_length=50, null=True, blank=True)
    recommended_course = models.ForeignKey("training.Course", on_delete=models.PROTECT, null=True, blank=True,
                                           db_column="recommended_course_id", related_name="recommended_in_assessments",
                                           verbose_name="Khóa học đề xuất")
    teacher_comment = models.TextField("Nhận xét chung của Giáo viên", null=True, blank=True)
    updated_at = models.DateTimeField("Cập nhật gần nhất", auto_now=True)

    class Meta:
        db_table = "placement_assessment"
        verbose_name = "Yêu cầu đánh giá đầu vào"
        verbose_name_plural = "Yêu cầu đánh giá đầu vào"
        ordering = ["assessment_id"]
        indexes = [models.Index(fields=["assigned_teacher", "assessment_status"], name="ix_assess_teacher_status")]
        constraints = [
            choices_check("assessment_status", AssessmentStatus.choices, "placement_assessment"),
            models.CheckConstraint(
                condition=(models.Q(pronunciation_score__isnull=True)
                           | models.Q(pronunciation_score__gte=0, pronunciation_score__lte=10)),
                name="ck_assess_pron_score_range"),
            models.CheckConstraint(
                condition=(models.Q(english_score__isnull=True)
                           | models.Q(english_score__gte=0, english_score__lte=10)),
                name="ck_assess_english_score_range"),
            # Đã có kết quả: phải có người đánh giá, thời điểm đánh giá và thời điểm gửi kết quả.
            models.CheckConstraint(
                condition=~models.Q(assessment_status="COMPLETED")
                | models.Q(evaluated_by__isnull=False, evaluated_at__isnull=False, result_sent_at__isnull=False),
                name="ck_assess_completed_has_result"),
            models.CheckConstraint(
                condition=~models.Q(assessment_status="CANCELLED") | models.Q(cancelled_at__isnull=False),
                name="ck_assess_cancelled_has_time"),
            models.CheckConstraint(condition=models.Q(assessment_status__in=["WAITING_WORK", "CANCELLED"]) |
                                   models.Q(assigned_teacher__isnull=False), name="ck_assess_teacher_when_sent"),
            models.UniqueConstraint(fields=["lead"], condition=models.Q(assessment_status="WAITING_WORK"),
                                    name="uq_assess_waiting_work_per_lead"),
            # Một Lead không có hai yêu cầu đang mở cho cùng một Giáo viên.
            models.UniqueConstraint(
                fields=["lead", "assigned_teacher"],
                condition=models.Q(assessment_status__in=["PENDING", "ACCEPTED", "IN_PROGRESS"]),
                name="uq_assess_open_per_lead_teacher"),
        ]

    def __str__(self):
        return f"ĐG{self.assessment_id:05d} – {self.lead.full_name}" if self.assessment_id else "Yêu cầu đánh giá"

    @property
    def code(self):
        return f"ĐG{self.assessment_id:05d}"

    @property
    def is_open(self):
        return self.assessment_status in self.OPEN_STATUSES

    @property
    def has_audio(self):
        return bool(self.audio_file or self.audio_url)


class AssessmentAction(models.TextChoices):
    CREATED = "CREATED", "Tạo yêu cầu"
    WORK_UPDATED = "WORK_UPDATED", "Bổ sung bài ghi âm"
    WORK_SENT = "WORK_SENT", "Gửi bài cho Giáo viên"
    ACCEPTED = "ACCEPTED", "Giáo viên tiếp nhận"
    STARTED = "STARTED", "Bắt đầu đánh giá"
    DRAFT_SAVED = "DRAFT_SAVED", "Lưu nháp kết quả"
    RESULT_SENT = "RESULT_SENT", "Gửi kết quả cho CSKH"
    REOPENED = "REOPENED", "Mở lại để chỉnh sửa"
    REASSIGNED = "REASSIGNED", "Đổi Giáo viên phụ trách"
    CANCELLED = "CANCELLED", "Hủy yêu cầu"


class PlacementAssessmentHistory(models.Model):
    """Lịch sử xử lý yêu cầu đánh giá đầu vào – chỉ thêm mới, kèm ảnh chụp kết quả trước khi sửa."""

    history_id = models.BigAutoField(primary_key=True)
    assessment = models.ForeignKey(PlacementAssessment, on_delete=models.PROTECT, db_column="assessment_id",
                                   related_name="history", verbose_name="Yêu cầu đánh giá")
    action = models.CharField("Thao tác", max_length=20, choices=AssessmentAction.choices)
    old_status = models.CharField("Trạng thái trước", max_length=20, choices=AssessmentStatus.choices,
                                  null=True, blank=True)
    new_status = models.CharField("Trạng thái sau", max_length=20, choices=AssessmentStatus.choices)
    performed_by = models.ForeignKey("accounts.Staff", on_delete=models.PROTECT, db_column="performed_by",
                                     related_name="assessment_actions", verbose_name="Người thực hiện")
    note = models.TextField("Ghi chú", null=True, blank=True)
    snapshot = models.JSONField("Kết quả trước khi thay đổi", null=True, blank=True)
    created_at = models.DateTimeField("Thời điểm", default=timezone.now)

    class Meta:
        db_table = "placement_assessment_history"
        verbose_name = "Lịch sử đánh giá đầu vào"
        verbose_name_plural = "Lịch sử đánh giá đầu vào"
        ordering = ["created_at", "history_id"]
        constraints = [choices_check("action", AssessmentAction.choices, "placement_assessment_history")]

    def __str__(self):
        return f"{self.assessment} – {self.get_action_display()}"


# ---------------------------------------------------------------------------
# Facebook Messenger – tin nhắn gửi đi và nhật ký webhook
# ---------------------------------------------------------------------------
class OutboundSource(models.TextChoices):
    CRM = "CRM", "Gửi từ CRM"
    PAGE_ECHO = "PAGE_ECHO", "Trang trả lời ngoài CRM"


class SendStatus(models.TextChoices):
    PENDING = "PENDING", "Đang gửi"
    SENT = "SENT", "Đã gửi"
    FAILED = "FAILED", "Gửi thất bại"
    BLOCKED = "BLOCKED", "Không gửi (ngoài chính sách)"


class DeliveryStatus(models.TextChoices):
    UNKNOWN = "UNKNOWN", "Chưa có xác nhận"
    DELIVERED = "DELIVERED", "Đã nhận"
    READ = "READ", "Đã xem"


class FacebookOutboundMessage(models.Model):
    """Tin nhắn trả lời gửi tới khách qua Graph API (Send API). Chỉ SENT khi Meta trả message_id."""

    SendStatus = SendStatus
    DeliveryStatus = DeliveryStatus

    outbound_id = models.BigAutoField(primary_key=True)
    recipient_psid = models.CharField("PSID người nhận", max_length=255, db_index=True)
    content = models.TextField("Nội dung")
    source = models.CharField("Nguồn", max_length=20, choices=OutboundSource.choices, default=OutboundSource.CRM)
    sent_by = models.ForeignKey("accounts.Staff", on_delete=models.PROTECT, null=True, blank=True,
                                db_column="sent_by", related_name="facebook_replies", verbose_name="CSKH gửi")
    reply_to = models.ForeignKey(FacebookInboundMessage, on_delete=models.PROTECT, null=True, blank=True,
                                 db_column="reply_to_id", related_name="replies", verbose_name="Trả lời tin")
    linked_lead = models.ForeignKey(Lead, on_delete=models.PROTECT, null=True, blank=True,
                                    db_column="linked_lead_id", related_name="facebook_replies",
                                    verbose_name="Lead liên kết")
    linked_student = models.ForeignKey("students.Student", on_delete=models.PROTECT, null=True, blank=True,
                                       db_column="linked_student_id", related_name="facebook_replies",
                                       verbose_name="Học viên liên kết")
    messaging_type = models.CharField("Loại gửi (messaging_type)", max_length=20, default="RESPONSE")
    message_tag = models.CharField("Message tag", max_length=40, null=True, blank=True)
    send_status = models.CharField("Trạng thái gửi", max_length=20, choices=SendStatus.choices,
                                   default=SendStatus.PENDING)
    delivery_status = models.CharField("Trạng thái nhận", max_length=20, choices=DeliveryStatus.choices,
                                       default=DeliveryStatus.UNKNOWN)
    external_message_id = models.CharField("Message ID do Meta trả về", max_length=255, unique=True,
                                           null=True, blank=True)
    error_code = models.CharField("Mã lỗi", max_length=30, null=True, blank=True)
    error_message = models.TextField("Chi tiết lỗi", null=True, blank=True)
    created_at = models.DateTimeField("Thời điểm tạo", default=timezone.now)
    sent_at = models.DateTimeField("Thời điểm gửi thành công", null=True, blank=True)
    delivered_at = models.DateTimeField("Thời điểm khách nhận", null=True, blank=True)
    read_at = models.DateTimeField("Thời điểm khách xem", null=True, blank=True)
    is_demo = models.BooleanField("Dữ liệu DEMO", default=False)

    class Meta:
        db_table = "facebook_outbound_message"
        verbose_name = "Tin nhắn Facebook gửi đi"
        verbose_name_plural = "Tin nhắn Facebook gửi đi"
        ordering = ["created_at", "outbound_id"]
        constraints = [
            choices_check("source", OutboundSource.choices, "facebook_outbound_message"),
            choices_check("send_status", SendStatus.choices, "facebook_outbound_message"),
            choices_check("delivery_status", DeliveryStatus.choices, "facebook_outbound_message"),
            # Không bao giờ đánh dấu SENT nếu Meta chưa trả message_id (trừ dữ liệu DEMO).
            models.CheckConstraint(
                condition=~models.Q(send_status="SENT") | models.Q(external_message_id__isnull=False)
                | models.Q(is_demo=True),
                name="ck_fb_out_sent_has_mid"),
            models.CheckConstraint(
                condition=models.Q(linked_lead__isnull=True) | models.Q(linked_student__isnull=True),
                name="ck_fb_out_not_both_lead_student"),
        ]

    def __str__(self):
        return f"FB→{self.recipient_psid} #{self.outbound_id} ({self.get_send_status_display()})"


class WebhookProcessStatus(models.TextChoices):
    PROCESSED = "PROCESSED", "Đã xử lý"
    IGNORED = "IGNORED", "Bỏ qua"
    FAILED = "FAILED", "Lỗi xử lý"


class FacebookWebhookEvent(models.Model):
    """Nhật ký sự kiện webhook Meta – khóa duy nhất theo sự kiện để không xử lý trùng khi Meta gửi lại."""

    webhook_event_id = models.BigAutoField(primary_key=True)
    event_key = models.CharField("Khóa sự kiện", max_length=128, unique=True)
    event_type = models.CharField("Loại sự kiện", max_length=30)
    sender_psid = models.CharField("PSID", max_length=255, null=True, blank=True, db_index=True)
    payload = models.JSONField("Nội dung sự kiện")
    process_status = models.CharField("Kết quả xử lý", max_length=20, choices=WebhookProcessStatus.choices,
                                      default=WebhookProcessStatus.PROCESSED)
    error_message = models.TextField("Lỗi", null=True, blank=True)
    delivery_count = models.PositiveIntegerField("Số lần Meta gửi", default=1)
    received_at = models.DateTimeField("Nhận lần đầu", default=timezone.now)
    last_received_at = models.DateTimeField("Nhận gần nhất", default=timezone.now)

    class Meta:
        db_table = "facebook_webhook_event"
        verbose_name = "Sự kiện webhook Facebook"
        verbose_name_plural = "Sự kiện webhook Facebook"
        ordering = ["-received_at", "-webhook_event_id"]
        constraints = [choices_check("process_status", WebhookProcessStatus.choices, "facebook_webhook_event")]

    def __str__(self):
        return f"{self.event_type} {self.event_key[:12]}…"
