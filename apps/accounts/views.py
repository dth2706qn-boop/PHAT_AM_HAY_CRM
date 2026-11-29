"""Quản lý nhân sự & tài khoản (chỉ Quản lý) – STAFF + auth.User + Group."""
from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from apps.core.crud import BootstrapForm, apply_errors
from apps.core.rbac import RoleCode, role_required
from apps.core.views import SkeletonListView

from .models import Staff, StaffStatus, StaffType
from .services import create_staff_account, set_staff_status


class StaffListView(SkeletonListView):
    allowed_roles = (RoleCode.ADMIN,)
    page_title = "Nhân sự & tài khoản"
    page_description = "Hồ sơ nhân sự, tài khoản đăng nhập và vai trò làm việc trong hệ thống."
    page_eyebrow = "Quản trị"
    default_sort = "staff_id"

    create_url_name = "accounts:staff_create"
    detail_url_name = "accounts:staff_detail"
    columns = [("Mã NV", "staff_code"), ("Họ tên", "staff_name"), ("Loại nhân sự", "get_staff_type_display"),
               ("Bộ phận", "department"), ("Tài khoản", "user.username"), ("Trạng thái", "get_staff_status_display")]
    filters = [("staff_type", "Loại", StaffType.choices), ("staff_status", "Trạng thái", StaffStatus.choices)]

    def get_queryset(self):
        qs = Staff.objects.select_related("user")
        q = (self.request.GET.get("q") or "").strip()
        if q:
            qs = qs.filter(Q(staff_name__icontains=q) | Q(staff_code__icontains=q) | Q(user__username__icontains=q))
        return self.apply_filters(qs)


class StaffCreateForm(BootstrapForm):
    staff_code = forms.CharField(label="Mã nhân viên", max_length=30)
    staff_name = forms.CharField(label="Họ và tên", max_length=150)
    staff_type = forms.ChoiceField(label="Loại nhân sự", choices=StaffType.choices)
    groups = forms.MultipleChoiceField(label="Vai trò tài khoản (Group)", required=False,
                                       choices=[c for c in RoleCode.CHOICES if c[0] != RoleCode.STUDENT],
                                       widget=forms.SelectMultiple(attrs={"size": 4}),
                                       help_text="Để trống = theo loại nhân sự.")
    department = forms.CharField(label="Bộ phận", max_length=100, required=False)
    hire_date = forms.DateField(label="Ngày bắt đầu làm việc", required=False, widget=forms.DateInput)
    username = forms.CharField(label="Tên đăng nhập", max_length=150)
    email = forms.EmailField(label="Email", required=False)
    password = forms.CharField(label="Mật khẩu ban đầu", widget=forms.PasswordInput)


@login_required
@role_required(RoleCode.ADMIN)
def staff_create(request):
    form = StaffCreateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            staff = create_staff_account(performed_by=request.user, username=d["username"], password=d["password"],
                                         staff_code=d["staff_code"], staff_name=d["staff_name"],
                                         staff_type=d["staff_type"], groups=d["groups"] or None, email=d["email"],
                                         department=d["department"] or None, hire_date=d["hire_date"])
        except (ValidationError, PermissionDenied) as exc:
            apply_errors(form, exc)
        else:
            messages.success(request, f"Đã tạo nhân sự {staff}.")
            return redirect("accounts:staff_detail", pk=staff.pk)
    return render(request, "core/model_form.html", {"form": form, "page_title": "Thêm nhân sự & tài khoản",
                                                    "subtitle": "Tạo đồng thời tài khoản đăng nhập, vai trò (Group) và hồ sơ STAFF."})


class StaffEditForm(BootstrapForm):
    staff_name = forms.CharField(label="Họ và tên", max_length=150)
    department = forms.CharField(label="Bộ phận", max_length=100, required=False)
    groups = forms.MultipleChoiceField(label="Vai trò tài khoản (Group)", required=False,
                                       choices=[c for c in RoleCode.CHOICES if c[0] != RoleCode.STUDENT],
                                       widget=forms.SelectMultiple(attrs={"size": 4}))
    staff_status = forms.ChoiceField(label="Trạng thái nhân sự", choices=StaffStatus.choices)
    account_active = forms.BooleanField(label="Tài khoản được phép đăng nhập", required=False)


@login_required
@role_required(RoleCode.ADMIN)
def staff_detail(request, pk):
    staff = get_object_or_404(Staff.objects.select_related("user"), pk=pk)
    form = StaffEditForm(request.POST or None, initial={
        "staff_name": staff.staff_name, "department": staff.department, "staff_status": staff.staff_status,
        "groups": list(staff.user.groups.values_list("name", flat=True)), "account_active": staff.user.is_active})
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            staff.staff_name, staff.department = d["staff_name"], d["department"] or None
            staff.full_clean()
            staff.save()
            set_staff_status(staff=staff, status=d["staff_status"], performed_by=request.user)
            staff.user.groups.set(Group.objects.filter(name__in=d["groups"]))
            # STAFF INACTIVE bắt buộc khóa tài khoản; ACTIVE không tự mở khóa ngoài lựa chọn quản lý.
            if d["staff_status"] == StaffStatus.INACTIVE:
                staff.user.is_active = False
            elif staff.user_id != request.user.pk:
                staff.user.is_active = d["account_active"]
            staff.user.save(update_fields=["is_active"])
            for attr in ("_staff_cache", "_role_codes_cache"):
                if hasattr(staff.user, attr):
                    delattr(staff.user, attr)
        except (ValidationError, PermissionDenied) as exc:
            apply_errors(form, exc)
        else:
            messages.success(request, "Đã cập nhật nhân sự.")
            return redirect("accounts:staff_detail", pk=pk)
    return render(request, "accounts/staff_detail.html", {"staff": staff, "form": form,
                  "assignments": staff.class_assignments.select_related("class_obj")})
