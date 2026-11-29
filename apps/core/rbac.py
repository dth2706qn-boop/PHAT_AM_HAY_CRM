"""
Phân quyền theo vai trò (FR15, BRULE04, DB-21, DB-22).

Theo ERD mới (mục VIII):
- Tài khoản đăng nhập  = settings.AUTH_USER_MODEL (django.contrib.auth.User).
- Vai trò              = Django Group: ADMIN, CSKH, TEACHER, TA, STUDENT.
- Hồ sơ nhân sự        = STAFF (apps.accounts.Staff) – dùng cho mọi trường "người thực hiện".
- Hồ sơ học viên       = STUDENT.user_id (OneToOne, NULL).
Không còn bảng ROLE / USER_ROLE.
"""
from functools import wraps

from django.contrib.auth.backends import ModelBackend
from django.contrib.auth.mixins import AccessMixin
from django.core.exceptions import PermissionDenied


class RoleCode:
    ADMIN = "ADMIN"      # Quản lý trung tâm
    CSKH = "CSKH"        # Tư vấn / Chăm sóc khách hàng
    TEACHER = "TEACHER"  # Giáo viên
    TA = "TA"            # Trợ giảng
    STUDENT = "STUDENT"  # Học viên

    CHOICES = [
        (ADMIN, "Quản lý trung tâm"),
        (CSKH, "Tư vấn / Chăm sóc khách hàng"),
        (TEACHER, "Giáo viên"),
        (TA, "Trợ giảng"),
        (STUDENT, "Học viên"),
    ]
    STAFF = (ADMIN, CSKH, TEACHER, TA)
    LABELS = dict(CHOICES)


def get_role_codes(user) -> set:
    """Tập Group của user (cache trên đối tượng user trong một request)."""
    if not getattr(user, "is_authenticated", False) or not getattr(user, "is_active", False):
        return set()
    cached = getattr(user, "_role_codes_cache", None)
    if cached is None:
        cached = set(user.groups.values_list("name", flat=True)) & set(RoleCode.LABELS)
        if user.is_superuser:
            cached.add(RoleCode.ADMIN)
        # Nếu tài khoản có bất kỳ Group nhân sự nào thì bắt buộc phải có STAFF ACTIVE.
        # Không giữ lại cả Group học viên trên cùng tài khoản nhân sự đã ngừng hoạt động.
        user._role_codes_cache = cached
    if cached & set(RoleCode.STAFF):
        from apps.accounts.models import Staff
        if not Staff.objects.filter(user=user, staff_status="ACTIVE").exists():
            cached = set()
            user._role_codes_cache = cached
    return cached


def has_role(user, *role_codes) -> bool:
    """Kiểm tra Group; quyền nhân sự chỉ hợp lệ khi cả User và STAFF còn ACTIVE."""
    requested = set(role_codes)
    roles = get_role_codes(user)
    if not (roles & requested):
        return False
    if requested & set(RoleCode.STAFF) and roles & set(RoleCode.STAFF):
        staff = get_staff(user)
        if staff is None:
            return False
    return True


def is_student_user(user) -> bool:
    """Tài khoản thuần học viên (không kiêm vai trò nhân sự)."""
    roles = get_role_codes(user)
    return RoleCode.STUDENT in roles and not (roles & set(RoleCode.STAFF))


def get_staff(user, *, required=False):
    """Trả STAFF ACTIVE; luôn đọc trạng thái mới nhất để tránh cache quyền đã bị thu hồi."""
    from apps.accounts.models import Staff

    staff = None
    if getattr(user, "is_authenticated", False) and getattr(user, "is_active", False):
        staff = Staff.objects.filter(user=user, staff_status="ACTIVE").first()
    if required and staff is None:
        raise PermissionDenied("Tài khoản không có STAFF đang hoạt động hoặc đã bị khóa.")
    return staff


def get_student(user):
    """Hồ sơ STUDENT gắn với tài khoản (STUDENT.user_id)."""
    if not getattr(user, "is_authenticated", False):
        return None
    cached = getattr(user, "_student_cache", "unset")
    if cached == "unset":
        from apps.students.models import Student

        cached = Student.objects.filter(user=user).first()
        user._student_cache = cached
    return cached


def role_required(*role_codes):
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                from django.contrib.auth.views import redirect_to_login

                return redirect_to_login(request.get_full_path())
            if not has_role(request.user, *role_codes):
                raise PermissionDenied("Bạn không có quyền thực hiện thao tác này.")
            if set(role_codes) & set(RoleCode.STAFF):
                get_staff(request.user, required=True)
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator


class RoleRequiredMixin(AccessMixin):
    allowed_roles: tuple = ()

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if self.allowed_roles and not has_role(request.user, *self.allowed_roles):
            raise PermissionDenied("Bạn không có quyền truy cập chức năng này.")
        if set(self.allowed_roles) & set(RoleCode.STAFF):
            get_staff(request.user, required=True)
        return super().dispatch(request, *args, **kwargs)


class StaffStatusBackend(ModelBackend):
    """Áp dụng trạng thái STAFF khi xác thực, kể cả đăng nhập Admin và session cũ."""

    def user_can_authenticate(self, user):
        if not super().user_can_authenticate(user):
            return False
        from apps.accounts.models import Staff

        has_staff_group = user.groups.filter(name__in=RoleCode.STAFF).exists() or user.is_superuser
        has_staff_profile = Staff.objects.filter(user=user).exists()
        if has_staff_group or has_staff_profile:
            return Staff.objects.filter(user=user, staff_status="ACTIVE").exists()
        return True
