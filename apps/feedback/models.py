"""
D5 – Đánh giá và phản hồi (ERD Bảng 14). Tiến trình DFD 3.3, 3.4.
feedback_status quản lý quy trình duyệt nhận xét, KHÔNG phải trạng thái cải thiện lỗi phát âm.
"""
from django.db import models
from django.utils import timezone

from apps.core.constraints import choices_check


class FeedbackType(models.TextChoices):
    SUBMISSION = "SUBMISSION", "Nhận xét bài nộp"
    PROGRESS = "PROGRESS", "Nhận xét tổng quan quá trình học"


class FeedbackStatus(models.TextChoices):
    DRAFT = "DRAFT", "Đang soạn"
    PENDING_REVIEW = "PENDING_REVIEW", "Chờ giáo viên duyệt"
    APPROVED = "APPROVED", "Đã duyệt"
    REJECTED = "REJECTED", "Bị từ chối duyệt"


class Feedback(models.Model):
    """Bảng 14. FEEDBACK – gắn với một Enrollment; submission_id NULL = nhận xét tổng quan."""

    FeedbackType = FeedbackType
    FeedbackStatus = FeedbackStatus

    feedback_id = models.BigAutoField(primary_key=True)
    proposed_error_ids = models.JSONField("Mã định danh lỗi đề xuất", default=list, blank=True)
    confirmed_error_ids = models.JSONField("Mã định danh lỗi đã xác nhận", default=list, blank=True)
    enrollment = models.ForeignKey("training.Enrollment", on_delete=models.PROTECT, db_column="enrollment_id",
                                   related_name="feedbacks", verbose_name="Lượt đăng ký được đánh giá")
    created_by = models.ForeignKey("accounts.Staff", on_delete=models.PROTECT, db_column="created_by",
                                   related_name="created_feedbacks", verbose_name="Người soạn")
    reviewed_by = models.ForeignKey("accounts.Staff", on_delete=models.PROTECT, null=True, blank=True,
                                    db_column="reviewed_by", related_name="reviewed_feedbacks",
                                    verbose_name="Giáo viên duyệt")
    feedback_type = models.CharField("Loại phản hồi", max_length=30, choices=FeedbackType.choices)
    content = models.TextField("Nội dung đánh giá")
    learning_progress = models.TextField("Nhận xét tiến độ học tập", null=True, blank=True)
    score = models.DecimalField("Điểm (thang 10)", max_digits=4, decimal_places=1, null=True, blank=True)
    pronunciation_score = models.DecimalField("Điểm phát âm sau học (thang 10)", max_digits=4, decimal_places=1,
                                               null=True, blank=True)
    feedback_status = models.CharField("Trạng thái phản hồi", max_length=20,
                                       choices=FeedbackStatus.choices, default=FeedbackStatus.DRAFT)
    reviewed_at = models.DateTimeField("Thời điểm duyệt", null=True, blank=True)
    student_read_at = models.DateTimeField(
    "Thời điểm học viên xem feedback",
    null=True,
    blank=True,
    editable=False,
)
    created_at = models.DateTimeField("Thời điểm tạo", default=timezone.now)
    updated_at = models.DateTimeField("Thời điểm cập nhật", auto_now=True)
    submission = models.ForeignKey("learning.Submission", on_delete=models.PROTECT, null=True, blank=True,
                                   db_column="submission_id", related_name="feedbacks",
                                   verbose_name="Bài nộp được đánh giá")


    class Meta:
        db_table = "feedback"
        verbose_name = "Phản hồi / đánh giá"
        verbose_name_plural = "Phản hồi / đánh giá"
        ordering = ["-created_at"]
        constraints = [
            choices_check("feedback_type", FeedbackType.choices, "feedback"),
            choices_check("feedback_status", FeedbackStatus.choices, "feedback"),
            models.CheckConstraint(condition=models.Q(score__isnull=True) | models.Q(score__gte=0, score__lte=10),
                                   name="ck_feedback_score_range"),
            models.CheckConstraint(condition=models.Q(pronunciation_score__isnull=True) |
                                   models.Q(feedback_type="PROGRESS", pronunciation_score__gte=0, pronunciation_score__lte=10),
                                   name="ck_feedback_pronunciation_score"),
            # Ràng buộc 10: đã duyệt phải có người duyệt và thời điểm duyệt
            models.CheckConstraint(
                condition=~models.Q(feedback_status__in=["APPROVED", "REJECTED"])
                | models.Q(reviewed_by__isnull=False, reviewed_at__isnull=False),
                name="ck_feedback_reviewed_has_reviewer",
            ),
            # Loại phản hồi nhất quán với submission_id
            models.CheckConstraint(
                condition=models.Q(feedback_type="SUBMISSION", submission__isnull=False)
                | models.Q(feedback_type="PROGRESS", submission__isnull=True),
                name="ck_feedback_type_matches_submission",
            ),
        ]

    def __str__(self):
        return f"Feedback #{self.feedback_id} – {self.get_feedback_status_display()}"

    @property
    def is_visible_to_student(self):
        return self.feedback_status == FeedbackStatus.APPROVED
