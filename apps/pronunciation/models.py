"""
D6 – Hồ sơ và theo dõi phát âm (ERD Bảng 15–18).
Mỗi lỗi của học viên là một bản ghi riêng; mỗi lần đổi trạng thái tạo một PRONUNCIATION_HISTORY.
"""
from django.db import models
from django.utils import timezone

from apps.core.constraints import choices_check


class ErrorStatus(models.TextChoices):
    ACTIVE = "ACTIVE", "Đang sử dụng"
    INACTIVE = "INACTIVE", "Ngừng sử dụng"


class ErrorCategory(models.TextChoices):
    """Nhóm lỗi (ERD: nguyên âm, phụ âm, trọng âm, ngữ điệu)."""

    VOWEL = "VOWEL", "Nguyên âm"
    CONSONANT = "CONSONANT", "Phụ âm"
    FINAL_SOUND = "FINAL_SOUND", "Âm cuối"
    STRESS = "STRESS", "Trọng âm"
    INTONATION = "INTONATION", "Ngữ điệu"
    CONNECTED_SPEECH = "CONNECTED_SPEECH", "Nối âm / đọc lướt"
    OTHER = "OTHER", "Khác"


class PronunciationError(models.Model):
    """Bảng 15. PRONUNCIATION_ERROR – danh mục lỗi chuẩn hóa."""

    ErrorStatus = ErrorStatus
    ErrorCategory = ErrorCategory

    pronunciation_error_id = models.BigAutoField(primary_key=True)
    error_code = models.CharField("Mã lỗi", max_length=30, unique=True)
    error_category = models.CharField("Nhóm lỗi", max_length=50, choices=ErrorCategory.choices, null=True, blank=True)
    error_name = models.CharField("Tên lỗi", max_length=200)
    description = models.TextField("Mô tả", null=True, blank=True)
    example = models.TextField("Ví dụ minh họa", null=True, blank=True)
    suggested_correction = models.TextField("Hướng dẫn sửa lỗi", null=True, blank=True)
    error_status = models.CharField("Trạng thái sử dụng", max_length=20,
                                    choices=ErrorStatus.choices, default=ErrorStatus.ACTIVE)
    created_by = models.ForeignKey("accounts.Staff", on_delete=models.PROTECT, db_column="created_by",
                                   related_name="created_pronunciation_errors", verbose_name="Người tạo")
    created_at = models.DateTimeField("Ngày tạo", default=timezone.now)
    updated_at = models.DateTimeField("Ngày cập nhật", auto_now=True)

    class Meta:
        db_table = "pronunciation_error"
        verbose_name = "Danh mục lỗi phát âm"
        verbose_name_plural = "Danh mục lỗi phát âm"
        ordering = ["error_code"]
        constraints = [
            choices_check("error_status", ErrorStatus.choices, "pronunciation_error"),
            models.CheckConstraint(
                condition=models.Q(error_category__isnull=True)
                | models.Q(error_category__in=[c for c, _ in ErrorCategory.choices]),
                name="ck_pronunciation_error_category_valid",
            ),
        ]

    def __str__(self):
        return f"{self.error_code} – {self.error_name}"

    def save(self, *args, **kwargs):
        if self.error_code:
            self.error_code = self.error_code.strip().upper()
        super().save(*args, **kwargs)


class StudentPronunciationProfile(models.Model):
    """Bảng 16. STUDENT_PRONUNCIATION_PROFILE – một hồ sơ / học viên."""

    pronunciation_profile_id = models.BigAutoField(primary_key=True)
    student = models.OneToOneField("students.Student", on_delete=models.PROTECT, db_column="student_id",
                                   related_name="pronunciation_profile", verbose_name="Học viên")
    summary = models.TextField("Nhận xét tổng quan", null=True, blank=True)
    confirmed_by = models.ForeignKey("accounts.Staff", on_delete=models.PROTECT, null=True, blank=True,
                                     db_column="confirmed_by", related_name="confirmed_pronunciation_profiles",
                                     verbose_name="Giáo viên xác nhận")
    confirmed_at = models.DateTimeField("Thời điểm xác nhận", null=True, blank=True)
    last_reviewed_at = models.DateTimeField("Đánh giá gần nhất", null=True, blank=True)
    created_at = models.DateTimeField("Ngày tạo", default=timezone.now)
    updated_at = models.DateTimeField("Ngày cập nhật", auto_now=True)

    class Meta:
        db_table = "student_pronunciation_profile"
        verbose_name = "Hồ sơ phát âm học viên"
        verbose_name_plural = "Hồ sơ phát âm học viên"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(confirmed_by__isnull=True, confirmed_at__isnull=True)
                | models.Q(confirmed_by__isnull=False, confirmed_at__isnull=False),
                name="ck_pron_profile_confirmation_consistent",
            ),
        ]

    def __str__(self):
        return f"Hồ sơ phát âm – {self.student.full_name}"


class ImprovementStatus(models.TextChoices):
    NEW = "NEW", "Mới ghi nhận"
    IMPROVING = "IMPROVING", "Đang cải thiện"
    IMPROVED = "IMPROVED", "Đã cải thiện"


ALLOWED_TRANSITIONS = {
    ImprovementStatus.NEW: {ImprovementStatus.IMPROVING},
    ImprovementStatus.IMPROVING: {ImprovementStatus.IMPROVED},
    ImprovementStatus.IMPROVED: set(),
}


class StudentPronunciationError(models.Model):
    """Bảng 17. STUDENT_PRONUNCIATION_ERROR – một lỗi cụ thể của một học viên."""

    ImprovementStatus = ImprovementStatus
    ALLOWED_TRANSITIONS = ALLOWED_TRANSITIONS

    student_pronunciation_error_id = models.BigAutoField(primary_key=True)
    pronunciation_profile = models.ForeignKey(StudentPronunciationProfile, on_delete=models.PROTECT,
                                              db_column="pronunciation_profile_id", related_name="errors",
                                              verbose_name="Hồ sơ phát âm")
    pronunciation_error = models.ForeignKey(PronunciationError, on_delete=models.PROTECT,
                                            db_column="pronunciation_error_id", related_name="student_errors",
                                            verbose_name="Lỗi trong danh mục")
    current_status = models.CharField("Trạng thái cải thiện", max_length=20,
                                      choices=ImprovementStatus.choices, default=ImprovementStatus.NEW)
    note = models.TextField("Ghi chú", null=True, blank=True)
    source_submission = models.ForeignKey("learning.Submission", on_delete=models.PROTECT, null=True, blank=True,
                                          db_column="source_submission_id", related_name="pronunciation_errors",
                                          verbose_name="Bài nộp làm căn cứ")
    identified_by = models.ForeignKey("accounts.Staff", on_delete=models.PROTECT, db_column="identified_by",
                                      related_name="identified_pronunciation_errors", verbose_name="Giáo viên ghi nhận")
    identified_at = models.DateTimeField("Thời điểm ghi nhận", default=timezone.now)
    last_reviewed_at = models.DateTimeField("Đánh giá gần nhất", null=True, blank=True)
    created_at = models.DateTimeField("Ngày tạo", default=timezone.now)
    updated_at = models.DateTimeField("Ngày cập nhật", auto_now=True)

    class Meta:
        db_table = "student_pronunciation_error"
        verbose_name = "Lỗi phát âm của học viên"
        verbose_name_plural = "Lỗi phát âm của học viên"
        ordering = ["-identified_at"]
        constraints = [
            choices_check("current_status", ImprovementStatus.choices, "student_pronunciation_error"),
            # Ràng buộc 8: Conditional Unique – một bản ghi đang theo dõi / loại lỗi
            models.UniqueConstraint(fields=["pronunciation_profile", "pronunciation_error"],
                                    condition=~models.Q(current_status="IMPROVED"),
                                    name="uq_student_pron_error_one_open"),
        ]

    def __str__(self):
        return f"{self.pronunciation_profile.student.full_name} – {self.pronunciation_error.error_code}"


class PronunciationHistory(models.Model):
    """Bảng 18. PRONUNCIATION_HISTORY – chỉ thêm, không sửa/xóa."""

    pronunciation_history_id = models.BigAutoField(primary_key=True)
    student_pronunciation_error = models.ForeignKey(StudentPronunciationError, on_delete=models.PROTECT,
                                                    db_column="student_pronunciation_error_id",
                                                    related_name="history", verbose_name="Lỗi của học viên")
    old_status = models.CharField("Trạng thái trước", max_length=20, choices=ImprovementStatus.choices,
                                  null=True, blank=True)
    new_status = models.CharField("Trạng thái sau", max_length=20, choices=ImprovementStatus.choices)
    note = models.TextField("Ghi chú", null=True, blank=True)
    # Bài nộp làm căn cứ cho lần đổi trạng thái (VD: lần nộp lại cho thấy đã sửa được lỗi).
    evidence_submission = models.ForeignKey("learning.Submission", on_delete=models.PROTECT, null=True, blank=True,
                                            db_column="evidence_submission_id", related_name="pronunciation_history",
                                            verbose_name="Bài nộp làm căn cứ")
    updated_by = models.ForeignKey("accounts.Staff", on_delete=models.PROTECT, db_column="updated_by",
                                   related_name="pronunciation_history_entries", verbose_name="Người cập nhật")
    updated_at = models.DateTimeField("Thời điểm cập nhật", default=timezone.now)

    class Meta:
        db_table = "pronunciation_history"
        verbose_name = "Lịch sử lỗi phát âm"
        verbose_name_plural = "Lịch sử lỗi phát âm"
        ordering = ["updated_at", "pronunciation_history_id"]
        constraints = [
            choices_check("new_status", ImprovementStatus.choices, "pronunciation_history"),
            models.CheckConstraint(
                condition=models.Q(old_status__isnull=True, new_status="NEW")
                | models.Q(old_status="NEW", new_status="IMPROVING")
                | models.Q(old_status="IMPROVING", new_status="IMPROVED"),
                name="ck_pron_history_valid_transition",
            ),
        ]

    def __str__(self):
        return f"{self.student_pronunciation_error_id}: {self.old_status or '∅'} → {self.new_status}"
