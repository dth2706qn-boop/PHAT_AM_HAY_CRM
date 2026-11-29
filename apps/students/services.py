"""Tầng nghiệp vụ D2 – hồ sơ học viên (tạo trực tiếp hoặc qua chuyển đổi Lead tại crm.services)."""
from django.db import transaction

from apps.core.rbac import RoleCode
from apps.core.services import require_staff


@transaction.atomic
def save_student(*, student, performed_by):
    """Tạo/cập nhật hồ sơ. converted_from_lead chỉ đặt khi chuyển đổi từ Lead (crm.services.convert_lead)."""
    require_staff(performed_by, RoleCode.ADMIN, RoleCode.CSKH, message="Chỉ CSKH/Quản lý cập nhật hồ sơ học viên.")
    student.full_clean()
    student.save()
    return student
