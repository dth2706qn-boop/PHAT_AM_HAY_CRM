"""
D4 – Bài tập và Bài nộp (ERD Bảng 11–13). Tiến trình DFD 3.1, 3.2.
Tệp âm thanh/video lưu ở Google Drive/Cloud; hệ thống chỉ lưu đường dẫn.
"""
from django.db import models
from django.utils import timezone

from apps.core.constraints import choices_check


class AssignmentStatus(models.TextChoices):
    DRAFT = "DRAFT", "Nháp"
    PUBLISHED = "PUBLISHED", "Đã giao"
    CLOSED = "CLOSED", "Đã đóng"
    CANCELLED = "CANCELLED", "Đã hủy"


class Assignment(models.Model):
    """Bảng 11. ASSIGNMENT."""

    AssignmentStatus = AssignmentStatus

    assignment_id = models.BigAutoField(primary_key=True)
    class_obj = models.ForeignKey("training.Class", on_delete=models.PROTECT, db_column="class_id",
                                  related_name="assignments", verbose_name="Lớp")
    lesson = models.ForeignKey("training.Lesson", on_delete=models.SET_NULL, null=True, blank=True,
                               db_column="lesson_id", related_name="assignments", verbose_name="Bài học liên quan")
    # Buổi học cụ thể của lớp (Class → Session → Assignment → Submission). Nullable để bảo toàn bài tập cũ.
    session = models.ForeignKey("training.Session", on_delete=models.PROTECT, null=True, blank=True,
                                db_column="session_id", related_name="assignments", verbose_name="Buổi học")
    created_by = models.ForeignKey("accounts.Staff", on_delete=models.PROTECT, db_column="created_by",
                                   related_name="created_assignments", verbose_name="Giáo viên giao bài")
    title = models.CharField("Tên bài tập", max_length=200)
    description = models.TextField("Yêu cầu ngắn gọn", null=True, blank=True)
    instructions = models.TextField("Hướng dẫn chi tiết", null=True, blank=True)
    expected_output = models.TextField("Sản phẩm cần nộp", null=True, blank=True)
    grading_criteria = models.TextField("Tiêu chí đánh giá", null=True, blank=True)
    attachment_url = models.URLField("Tài liệu hướng dẫn / tài liệu mẫu", max_length=1000, null=True, blank=True)
    assigned_at = models.DateTimeField("Thời điểm giao", default=timezone.now)
    due_at = models.DateTimeField("Hạn nộp", null=True, blank=True)
    assignment_status = models.CharField("Trạng thái bài tập", max_length=20,
                                         choices=AssignmentStatus.choices, default=AssignmentStatus.DRAFT)
    allow_resubmission = models.BooleanField("Cho phép nộp lại", default=False)
    max_attempts = models.PositiveIntegerField("Số lần nộp tối đa", null=True, blank=True,
                                               help_text="Tổng số lần nộp, gồm lần đầu. Để trống = không giới hạn.")
    created_at = models.DateTimeField("Ngày tạo", default=timezone.now)
    updated_at = models.DateTimeField("Ngày cập nhật", auto_now=True)

    class Meta:
        db_table = "assignment"
        verbose_name = "Bài tập"
        verbose_name_plural = "Bài tập"
        ordering = ["-assigned_at"]
        constraints = [
            choices_check("assignment_status", AssignmentStatus.choices, "assignment"),
            models.CheckConstraint(condition=models.Q(max_attempts__isnull=True) | models.Q(max_attempts__gte=1),
                                   name="ck_assignment_max_attempts_positive"),
            models.CheckConstraint(condition=models.Q(due_at__isnull=True) | models.Q(due_at__gte=models.F("assigned_at")),
                                   name="ck_assignment_due_after_assigned"),
        ]

    def __str__(self):
        return self.title

    def clean(self):
        from django.core.exceptions import ValidationError
        errors = {}
        if not self.lesson_id:
            errors["lesson"] = "Bắt buộc chọn bài học cụ thể cho bài tập."
        elif self.class_obj_id and self.lesson.course_id != self.class_obj.course_id:
            errors["lesson"] = "Bài tập chỉ được gắn với bài học thuộc khóa học của lớp."
        if self.session_id and self.class_obj_id and self.session.class_obj_id != self.class_obj_id:
            errors["session"] = "Buổi học phải thuộc đúng lớp được giao bài."
        if errors:
            raise ValidationError(errors)

    def effective_max_attempts(self):
        """None = không giới hạn (ERD Bảng 11, ràng buộc 6–9)."""
        if not self.allow_resubmission:
            return 1
        return self.max_attempts


class RecipientStatus(models.TextChoices):
    ASSIGNED = "ASSIGNED", "Đã giao"
    CANCELLED = "CANCELLED", "Đã hủy giao"


class AssignmentRecipient(models.Model):
    """Bảng 12. ASSIGNMENT_RECIPIENT."""

    RecipientStatus = RecipientStatus

    recipient_id = models.BigAutoField(primary_key=True)
    assignment = models.ForeignKey(Assignment, on_delete=models.PROTECT, db_column="assignment_id",
                                   related_name="recipients", verbose_name="Bài tập")
    enrollment = models.ForeignKey("training.Enrollment", on_delete=models.PROTECT, db_column="enrollment_id",
                                   related_name="assignment_recipients", verbose_name="Lượt đăng ký")
    assigned_at = models.DateTimeField("Thời điểm giao", default=timezone.now)
    recipient_status = models.CharField("Trạng thái nhận bài", max_length=20,
                                        choices=RecipientStatus.choices, default=RecipientStatus.ASSIGNED)

    class Meta:
        db_table = "assignment_recipient"
        verbose_name = "Lượt nhận bài"
        verbose_name_plural = "Lượt nhận bài"
        constraints = [
            choices_check("recipient_status", RecipientStatus.choices, "assignment_recipient"),
            models.UniqueConstraint(fields=["assignment", "enrollment"], name="uq_recipient_assignment_enrollment"),
        ]

    def __str__(self):
        return f"{self.assignment} → {self.enrollment.student.full_name}"


class SubmissionStatus(models.TextChoices):
    SUBMITTED = "SUBMITTED", "Đã nộp"
    LATE = "LATE", "Nộp trễ"
    UNDER_REVIEW = "UNDER_REVIEW", "Đang chấm"
    REVIEWED = "REVIEWED", "Đã chấm"
    CANCELLED = "CANCELLED", "Đã hủy"


class Submission(models.Model):
    """Bảng 13. SUBMISSION – mỗi lần nộp là một bản ghi; chỉ một bản is_final."""

    SubmissionStatus = SubmissionStatus
    PENDING_REVIEW_STATUSES = (SubmissionStatus.SUBMITTED, SubmissionStatus.LATE, SubmissionStatus.UNDER_REVIEW)

    submission_id = models.BigAutoField(primary_key=True)
    recipient = models.ForeignKey(AssignmentRecipient, on_delete=models.PROTECT, db_column="recipient_id",
                                  related_name="submissions", verbose_name="Lượt nhận bài")
    file_url = models.URLField("Link tệp bài nộp", max_length=1000, null=True, blank=True)
    submission_content = models.TextField("Nội dung bổ sung", null=True, blank=True)
    submitted_at = models.DateTimeField("Thời điểm nộp", default=timezone.now)
    submission_status = models.CharField("Trạng thái bài nộp", max_length=20,
                                         choices=SubmissionStatus.choices, default=SubmissionStatus.SUBMITTED)
    is_final = models.BooleanField("Là lần nộp cuối", default=True)
    feedback_note = models.TextField("Ghi chú nội bộ", null=True, blank=True)
    created_at = models.DateTimeField("Ngày tạo", default=timezone.now)

    class Meta:
        db_table = "submission"
        verbose_name = "Bài nộp"
        verbose_name_plural = "Bài nộp"
        ordering = ["-submitted_at"]
        constraints = [
            choices_check("submission_status", SubmissionStatus.choices, "submission"),
            # file_url hoặc submission_content phải có dữ liệu
            models.CheckConstraint(
                condition=(models.Q(file_url__isnull=False) & ~models.Q(file_url=""))
                | (models.Q(submission_content__isnull=False) & ~models.Q(submission_content="")),
                name="ck_submission_has_content",
            ),
            # DB-12: tối đa một Submission is_final cho mỗi Recipient
            models.UniqueConstraint(fields=["recipient"], condition=models.Q(is_final=True),
                                    name="uq_submission_one_final_per_recipient"),
        ]

    def __str__(self):
        return f"Bài nộp #{self.submission_id} – {self.recipient}"

    @property
    def attempt_number(self):
        """Thứ tự lần nộp – suy ra bằng cách đếm (ERD không lưu cột attempt_number)."""
        return self.recipient.submissions.filter(submitted_at__lte=self.submitted_at,
                                                 submission_id__lte=self.submission_id).count()

    @property
    def student(self):
        return self.recipient.enrollment.student

    @property
    def timing_label(self):
        due = self.recipient.assignment.due_at
        if not due:
            return "Không hạn"
        return "Trễ hạn" if self.submitted_at > due else "Đúng hạn"
