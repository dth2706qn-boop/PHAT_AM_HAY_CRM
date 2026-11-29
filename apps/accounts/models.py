"""
Bảng 24. STAFF – Hồ sơ nhân sự (nhóm bảng dùng chung, ERD mục VIII).

Tài khoản đăng nhập dùng django.contrib.auth.User (AUTH_USER_MODEL mặc định),
vai trò dùng Django Group. STAFF chỉ là hồ sơ nhân sự phục vụ phân công và
ghi nhận người thực hiện nghiệp vụ (DB-27, DB-28, DB-30).
"""
from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.core.constraints import choices_check


class StaffType(models.TextChoices):
    MANAGER = "MANAGER", "Quản lý"
    CSKH = "CSKH", "Tư vấn / CSKH"
    TEACHER = "TEACHER", "Giáo viên"
    TEACHING_ASSISTANT = "TEACHING_ASSISTANT", "Trợ giảng"


class StaffStatus(models.TextChoices):
    ACTIVE = "ACTIVE", "Đang làm việc"
    INACTIVE = "INACTIVE", "Ngừng hoạt động"


class Staff(models.Model):
    StaffType = StaffType
    StaffStatus = StaffStatus

    staff_id = models.BigAutoField(primary_key=True)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, db_column="user_id",
        related_name="staff_profile", verbose_name="Tài khoản đăng nhập",
    )
    staff_code = models.CharField("Mã nhân viên", max_length=30, unique=True)
    staff_name = models.CharField("Họ và tên nhân sự", max_length=150)
    staff_type = models.CharField("Loại nhân sự", max_length=30, choices=StaffType.choices)
    department = models.CharField("Bộ phận", max_length=100, null=True, blank=True)
    hire_date = models.DateField("Ngày bắt đầu làm việc", null=True, blank=True)
    staff_status = models.CharField("Trạng thái nhân sự", max_length=20,
                                    choices=StaffStatus.choices, default=StaffStatus.ACTIVE)
    created_at = models.DateTimeField("Ngày tạo hồ sơ", default=timezone.now)
    updated_at = models.DateTimeField("Ngày cập nhật", auto_now=True)

    class Meta:
        db_table = "staff"
        verbose_name = "Nhân sự"
        verbose_name_plural = "Nhân sự"
        ordering = ["staff_name"]
        constraints = [
            choices_check("staff_type", StaffType.choices, "staff"),
            choices_check("staff_status", StaffStatus.choices, "staff"),
        ]

    def __str__(self):
        return f"{self.staff_name} ({self.staff_code})"

    @property
    def is_active_staff(self):
        return self.staff_status == StaffStatus.ACTIVE
