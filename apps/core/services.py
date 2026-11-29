"""Hàm kiểm tra quyền dùng chung cho tầng service (DB-21, DB-22, DB-27)."""
from django.core.exceptions import PermissionDenied

from .rbac import RoleCode, get_staff, has_role


def require_staff(user, *roles, message="Bạn không có quyền thực hiện thao tác này."):
    """Trả về STAFF đang hoạt động của user nếu user thuộc một trong các Group `roles`."""
    if not getattr(user, "is_authenticated", False) or not getattr(user, "is_active", False):
        raise PermissionDenied(message)
    if roles and not has_role(user, *roles):
        raise PermissionDenied(message)
    return get_staff(user, required=True)


def is_class_staff(staff, class_obj, *assignment_roles) -> bool:
    """Nhân sự có phân công ACTIVE trong lớp (CLASS_STAFF) – DB-22."""
    if staff is None or class_obj is None:
        return False
    qs = class_obj.staff_assignments.filter(staff=staff, assignment_status="ACTIVE")
    if assignment_roles:
        qs = qs.filter(assignment_role__in=assignment_roles)
    return qs.exists()


def staff_teaches_student(staff, student, *assignment_roles) -> bool:
    """Nhân sự được phân công vào một lớp mà học viên có Enrollment (đang học/chờ/đã học)."""
    if staff is None:
        return False
    qs = student.enrollments.filter(
        class_obj__staff_assignments__staff=staff,
        class_obj__staff_assignments__assignment_status="ACTIVE",
    ).exclude(enrollment_status="CANCELLED")
    if assignment_roles:
        qs = qs.filter(class_obj__staff_assignments__assignment_role__in=assignment_roles)
    return qs.exists()


def is_manager(user) -> bool:
    return has_role(user, RoleCode.ADMIN)
