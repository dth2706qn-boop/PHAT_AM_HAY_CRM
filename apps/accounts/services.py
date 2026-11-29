"""Tạo tài khoản nhân sự / học viên: auth.User + Group + hồ sơ STAFF hoặc STUDENT.user."""
from django.contrib.auth.models import Group, User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction

from apps.core.rbac import RoleCode
from apps.core.services import require_staff

from .models import Staff, StaffStatus, StaffType

# Loại nhân sự → Group vai trò mặc định (staff_type không thay thế Group – ERD STAFF ràng buộc 4)
STAFF_TYPE_DEFAULT_GROUP = {
    StaffType.MANAGER: RoleCode.ADMIN,
    StaffType.CSKH: RoleCode.CSKH,
    StaffType.TEACHER: RoleCode.TEACHER,
    StaffType.TEACHING_ASSISTANT: RoleCode.TA,
}


def _check_username(username):
    if not username:
        raise ValidationError({"username": "Tên đăng nhập là bắt buộc."})
    if User.objects.filter(username__iexact=username).exists():
        raise ValidationError({"username": "Tên đăng nhập đã tồn tại."})


@transaction.atomic
def create_staff_account(*, performed_by, username, password, staff_code, staff_name, staff_type,
                         groups=None, email="", department=None, hire_date=None):
    """Quản lý tạo tài khoản + hồ sơ STAFF (DB-28: một tài khoản ↔ tối đa một STAFF)."""
    require_staff(performed_by, RoleCode.ADMIN, message="Chỉ Quản lý được tạo hồ sơ nhân sự.")
    _check_username(username)
    validate_password(password)
    user = User.objects.create_user(username=username, password=password, email=email or "")
    names = groups or [STAFF_TYPE_DEFAULT_GROUP[staff_type]]
    user.groups.set(Group.objects.filter(name__in=names))
    staff = Staff(user=user, staff_code=staff_code.strip().upper(), staff_name=staff_name,
                  staff_type=staff_type, department=department, hire_date=hire_date)
    staff.full_clean()
    staff.save()
    return staff


@transaction.atomic
def set_staff_status(*, staff, status, performed_by, deactivate_account=None):
    """INACTIVE luôn khóa User trong cùng transaction; không xóa dữ liệu lịch sử."""
    require_staff(performed_by, RoleCode.ADMIN,
                  message="Chỉ Quản lý đang hoạt động được cập nhật trạng thái nhân sự.")
    staff.staff_status = status
    staff.full_clean()
    staff.save(update_fields=["staff_status", "updated_at"])
    if status == StaffStatus.INACTIVE:
        staff.user.is_active = False
        staff.user.save(update_fields=["is_active"])
    # Khi ACTIVE trở lại, không tự mở khóa User: Quản lý phải chủ động bật tài khoản.
    for attr in ("_staff_cache", "_role_codes_cache"):
        if hasattr(staff.user, attr):
            delattr(staff.user, attr)
    return staff


@transaction.atomic
def provision_student_account(*, student, username, password, performed_by, email=""):
    """Cấp tài khoản đăng nhập cho học viên (STUDENT.user_id, DB-29)."""
    # [UI-REDESIGN] CSKH cấp tài khoản khi hoàn tất tiếp nhận học viên.
    require_staff(performed_by, RoleCode.CSKH,
                  message="Chỉ CSKH đang hoạt động được cấp tài khoản học viên.")
    if student.user_id:
        raise ValidationError("Học viên đã có tài khoản đăng nhập.")
    _check_username(username)
    validate_password(password)
    user = User.objects.create_user(username=username, password=password,
                                    email=email or student.email or "", first_name=student.full_name[:150])
    user.groups.add(Group.objects.get(name=RoleCode.STUDENT))
    student.user = user
    student.save(update_fields=["user", "updated_at"])
    return user


@transaction.atomic
def reset_student_password(*, student, password, performed_by):
    """CSKH đặt lại mật khẩu cổng học viên (khi học viên quên mật khẩu)."""
    require_staff(performed_by, RoleCode.CSKH, message="Chỉ CSKH đang hoạt động được đặt lại mật khẩu học viên.")
    if not student.user_id:
        raise ValidationError("Học viên chưa có tài khoản đăng nhập.")
    validate_password(password, user=student.user)
    student.user.set_password(password)
    student.user.save(update_fields=["password"])
    return student.user


@transaction.atomic
def set_student_account_active(*, student, active, performed_by):
    """CSKH khóa/mở khóa tài khoản cổng học viên (không xóa dữ liệu học tập)."""
    require_staff(performed_by, RoleCode.CSKH, message="Chỉ CSKH đang hoạt động được khóa/mở tài khoản học viên.")
    if not student.user_id:
        raise ValidationError("Học viên chưa có tài khoản đăng nhập.")
    student.user.is_active = bool(active)
    student.user.save(update_fields=["is_active"])
    return student.user
