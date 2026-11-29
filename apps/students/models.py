"""
D2 – Hồ sơ học viên (ERD Bảng 4). Student 360° là góc nhìn tổng hợp, không phải bảng.
"""
from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.core.constraints import choices_check


class StudentStatus(models.TextChoices):
    ACTIVE = "ACTIVE", "Đang hoạt động"
    INACTIVE = "INACTIVE", "Ngừng hoạt động"


class ContactPreference(models.TextChoices):
    PHONE = "PHONE", "Điện thoại"
    ZALO = "ZALO", "Zalo"
    FACEBOOK = "FACEBOOK", "Facebook Messenger"
    EMAIL = "EMAIL", "Email"
    CRM_CHAT = "CRM_CHAT", "Tin nhắn trên CRM"


class Student(models.Model):
    """Bảng 4. STUDENT – một hồ sơ duy nhất / học viên."""

    StudentStatus = StudentStatus
    ContactPreference = ContactPreference

    student_id = models.BigAutoField(primary_key=True)
    converted_from_lead = models.OneToOneField(
        "crm.Lead", on_delete=models.PROTECT, null=True, blank=True,
        db_column="converted_from_lead_id", related_name="converted_student",
        verbose_name="Lead tạo ra hồ sơ",
    )
    full_name = models.CharField("Họ và tên", max_length=150)
    phone = models.CharField("Số điện thoại", max_length=20, db_index=True)
    email = models.EmailField("Email", null=True, blank=True)
    date_of_birth = models.DateField("Ngày sinh", null=True, blank=True)
    contact_preference = models.CharField("Kênh liên hệ ưu tiên", max_length=30,
                                          choices=ContactPreference.choices, null=True, blank=True)
    student_status = models.CharField("Trạng thái học viên", max_length=20,
                                      choices=StudentStatus.choices, default=StudentStatus.ACTIVE)
    created_at = models.DateTimeField("Ngày tạo hồ sơ", default=timezone.now)
    updated_at = models.DateTimeField("Ngày cập nhật", auto_now=True)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True,
        db_column="user_id", related_name="student_profile", verbose_name="Tài khoản đăng nhập",
    )

    class Meta:
        db_table = "student"
        verbose_name = "Học viên"
        verbose_name_plural = "Học viên"
        ordering = ["-created_at"]
        constraints = [
            choices_check("student_status", StudentStatus.choices, "student"),
            models.CheckConstraint(
                condition=models.Q(contact_preference__isnull=True)
                | models.Q(contact_preference__in=[c for c, _ in ContactPreference.choices]),
                name="ck_student_contact_preference_valid",
            ),
        ]

    def __str__(self):
        return f"HV{self.student_id:05d} – {self.full_name}" if self.student_id else self.full_name

    @property
    def code(self):
        return f"HV{self.student_id:05d}"
