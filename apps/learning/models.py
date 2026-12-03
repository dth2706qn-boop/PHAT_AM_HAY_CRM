"""
D4 – Bài tập và Bài nộp (ERD Bảng 11–13). Tiến trình DFD 3.1, 3.2.
Tệp âm thanh/video lưu ở Google Drive/Cloud; hệ thống chỉ lưu đường dẫn.
"""
from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone

from apps.core.constraints import choices_check


class AssignmentStatus(models.TextChoices):
    DRAFT = "DRAFT", "Nháp"
    PUBLISHED = "PUBLISHED", "Đã giao"
    CLOSED = "CLOSED", "Đã đóng"
    CANCELLED = "CANCELLED", "Đã hủy"


class AssignmentType(models.TextChoices):
    PRACTICE = "PRACTICE", "Bài tập luyện tập"
    MIDTERM = "MIDTERM", "Kiểm tra phát âm giữa khóa"
    FINAL = "FINAL", "Kiểm tra phát âm cuối khóa"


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
    assignment_type = models.CharField("Loại bài tập", max_length=20, choices=AssignmentType.choices, default=AssignmentType.PRACTICE)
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
    # Quy định hiện hành: học viên được nộp lại không giới hạn số lần (mỗi lần là một lượt nộp riêng).
    # Hai cột được giữ để bảo toàn dữ liệu lịch sử; không còn dùng để chặn nộp bài.
    allow_resubmission = models.BooleanField("Cho phép nộp lại", default=True)
    max_attempts = models.PositiveIntegerField("Số lần nộp tối đa (không còn áp dụng)", null=True, blank=True)
    created_at = models.DateTimeField("Ngày tạo", default=timezone.now)
    updated_at = models.DateTimeField("Ngày cập nhật", auto_now=True)

    class Meta:
        db_table = "assignment"
        verbose_name = "Bài tập"
        verbose_name_plural = "Bài tập"
        ordering = ["-assigned_at"]
        constraints = [
            choices_check("assignment_type", AssignmentType.choices, "assignment"),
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
        if not self.lesson_id and not self.is_pronunciation_test:
            errors["lesson"] = "Bắt buộc chọn bài học cụ thể cho bài tập."
        elif self.lesson_id and self.class_obj_id and self.lesson.course_id != self.class_obj.course_id:
            errors["lesson"] = "Bài tập chỉ được gắn với bài học thuộc khóa học của lớp."
        if self.session_id and self.class_obj_id and self.session.class_obj_id != self.class_obj_id:
            errors["session"] = "Buổi học phải thuộc đúng lớp được giao bài."
        if errors:
            raise ValidationError(errors)

    @property
    def is_pronunciation_test(self):
        return self.assignment_type in (AssignmentType.MIDTERM, AssignmentType.FINAL)

    def effective_max_attempts(self):
        """None = không giới hạn – học viên được nộp lại bài nhiều lần."""
        return None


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
    # SUBMITTED / LATE / UNDER_REVIEW đều là "Chưa chấm"; chỉ REVIEWED là "Đã chấm".
    SUBMITTED = "SUBMITTED", "Chưa chấm"
    LATE = "LATE", "Chưa chấm (nộp trễ)"
    UNDER_REVIEW = "UNDER_REVIEW", "Chưa chấm (có nhận xét nháp)"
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

    @property
    def is_graded(self):
        return self.submission_status == SubmissionStatus.REVIEWED

    @property
    def grading_label(self):
        return "Đã chấm" if self.is_graded else "Chưa chấm"


class NotificationType(models.TextChoices):
    # Giáo viên / Trợ giảng
    NEW_SUBMISSION = "NEW_SUBMISSION", "Bài nộp mới"
    RESUBMISSION = "RESUBMISSION", "Học viên nộp lại bài"
    # Học viên
    NEW_ASSIGNMENT = "NEW_ASSIGNMENT", "Bài tập mới"
    SUBMISSION_GRADED = "SUBMISSION_GRADED", "Bài nộp đã được chấm"
    STAFF_REPLY = "STAFF_REPLY", "Trung tâm trả lời tin nhắn"
    # CSKH (và Trợ giảng được giao Ticket học tập)
    NEW_MESSAGE = "NEW_MESSAGE", "Tin nhắn mới từ học viên"
    FACEBOOK_MESSAGE = "FACEBOOK_MESSAGE", "Tin nhắn Facebook mới"


SUBMISSION_NOTIFICATION_TYPES = (NotificationType.NEW_SUBMISSION, NotificationType.RESUBMISSION)


class Notification(models.Model):
    """Thông báo chung trong hệ thống (chuông thông báo) cho nhân sự và học viên.

    - GV/TA: học viên nộp / nộp lại bài.  - Học viên: bài tập mới, bài đã chấm, trung tâm trả lời tin nhắn.
    - CSKH: tin nhắn mới từ học viên (hội thoại nội bộ) và tin nhắn Facebook mới.
    read_at là trạng thái Chưa xem/Đã xem – độc lập với trạng thái nghiệp vụ (ví dụ Chưa chấm/Đã chấm).
    """

    NotificationType = NotificationType

    notification_id = models.BigAutoField(primary_key=True)
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, db_column="recipient_user_id",
                                  related_name="notifications", verbose_name="Người nhận")
    notification_type = models.CharField("Loại thông báo", max_length=30, choices=NotificationType.choices)
    submission = models.ForeignKey(Submission, on_delete=models.CASCADE, db_column="submission_id", null=True, blank=True,
                                   related_name="notifications", verbose_name="Lượt nộp bài")
    title = models.CharField("Tiêu đề", max_length=255)
    message = models.TextField("Nội dung")
    target_url = models.CharField("Đường dẫn mở khi nhấn", max_length=500, blank=True, default="")
    # Gom nhiều tin nhắn của cùng một hội thoại vào một thông báo chưa xem (ví dụ "conv:12", "fb:<psid>").
    group_key = models.CharField("Khóa gom thông báo", max_length=100, blank=True, default="")
    created_at = models.DateTimeField("Thời điểm tạo", default=timezone.now)
    read_at = models.DateTimeField("Thời điểm xem", null=True, blank=True)

    class Meta:
        db_table = "notification"
        verbose_name = "Thông báo"
        verbose_name_plural = "Thông báo"
        ordering = ["-created_at", "-notification_id"]
        indexes = [models.Index(fields=["recipient", "read_at"], name="ix_notification_recipient_read")]
        constraints = [
            choices_check("notification_type", NotificationType.choices, "notification"),
            models.UniqueConstraint(fields=["recipient", "submission", "notification_type"],
                                    condition=models.Q(submission__isnull=False),
                                    name="uq_notification_recipient_submission_type"),
        ]

    def __str__(self):
        return self.title

    @property
    def is_read(self):
        return self.read_at is not None

    @property
    def read_label(self):
        return "Đã xem" if self.is_read else "Chưa xem"

    def target(self):
        """Trang được mở khi nhấn vào thông báo."""
        if self.target_url:
            return self.target_url
        if self.submission_id:
            return reverse("feedback:submission_review", args=[self.submission_id])
        return "/"

    def get_absolute_url(self):
        return reverse("learning:notification_open", args=[self.pk])
