"""D2 – Hồ sơ học viên và Student 360° (giao diện nhân sự)."""
from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from apps.accounts.services import provision_student_account, reset_student_password, set_student_account_active
from apps.core.crud import BootstrapForm, BootstrapModelForm, ModelFormView, apply_errors
from apps.core.rbac import RoleCode, get_staff, has_role, role_required
from apps.core.views import SkeletonListView
from apps.crm.services import find_duplicates
from apps.training.models import Course
from apps.training.services import create_enrollment

from .models import Student, StudentStatus
from .selectors import can_view_student, student_360
from .services import save_student


class StudentListView(SkeletonListView):
    # [UI-REDESIGN] Student 360 là workspace tác nghiệp CSKH/GV/TA, không phải màn hình quản lý tổng hợp.
    allowed_roles = (RoleCode.ADMIN, RoleCode.CSKH, RoleCode.TEACHER, RoleCode.TA)
    page_title = "Học viên 360°"
    page_eyebrow = "Hồ sơ học viên"
    page_description = "Tra cứu hồ sơ, lớp học, kết quả học tập và lịch sử chăm sóc của học viên."
    default_sort = "student_id"
    create_url_name = "students:student_create"
    create_allowed_roles = (RoleCode.CSKH,)
    detail_url_name = "students:student_360"
    detail_label = "Xem 360°"
    columns = [("Mã", "code"), ("Họ tên", "full_name"), ("SĐT", "phone"), ("Email", "email"),
               ("Trạng thái", "get_student_status_display"), ("Tài khoản", "user.username"), ("Ngày tạo", "created_at")]
    sortable = {"code": "student_id"}
    filters = [("student_status", "Trạng thái", StudentStatus.choices)]
    search_placeholder = "Tìm theo mã HV, họ tên, số điện thoại, email..."

    def get_queryset(self):
        user = self.request.user
        qs = Student.objects.select_related("user")
        if has_role(user, RoleCode.ADMIN, RoleCode.CSKH):
    # Quản lý và CSKH được tra cứu toàn bộ học viên.
            pass
        else:
            # GV và TA chỉ được tra cứu học viên thuộc lớp đang được phân công.
            staff = get_staff(user)
            qs = qs.filter(
                enrollments__class_obj__staff_assignments__staff=staff,
                enrollments__class_obj__staff_assignments__assignment_status="ACTIVE"
            ).distinct()
        q = (self.request.GET.get("q") or "").strip()
        if q:
            cond = Q(full_name__icontains=q) | Q(phone__icontains=q) | Q(email__icontains=q)
            digits = q.upper().removeprefix("HV")
            if digits.isdigit():
                cond |= Q(student_id=int(digits))
            qs = qs.filter(cond)
        return self.apply_filters(qs)


class StudentForm(BootstrapModelForm):
    class Meta:
        model = Student
        fields = ("full_name", "phone", "email", "date_of_birth", "contact_preference", "student_status")
        widgets = {"date_of_birth": forms.DateInput}


class StudentFormView(ModelFormView):
    model = Student
    form_class = StudentForm
    allowed_roles = (RoleCode.CSKH,)
    title = "Hồ sơ học viên"
    subtitle = "Tạo trực tiếp hồ sơ học viên (học viên cũ/nhập trực tiếp). Học viên từ Lead được tạo qua chức năng chuyển đổi."

    def save_object(self, obj, form):
        if not obj.pk:
            leads, students = find_duplicates(obj.phone, obj.email)
            if students:
                raise ValidationError(f"Đã có hồ sơ học viên trùng SĐT/email: {', '.join(str(s) for s in students)}. "
                                      "Mỗi học viên chỉ có một hồ sơ.")
        return save_student(student=obj, performed_by=self.request.user)

    def get_success_url(self, obj):
        from django.urls import reverse
        return reverse("students:student_360", args=[obj.pk])


class AccountForm(BootstrapForm):
    username = forms.CharField(label="Tên đăng nhập", max_length=150,
                               help_text="Gợi ý: dùng số điện thoại của học viên.")
    password = forms.CharField(label="Mật khẩu ban đầu", widget=forms.PasswordInput,
                               help_text="Tối thiểu 8 ký tự, không quá đơn giản. Gửi cho học viên qua Zalo/SMS.")


class ResetPasswordForm(BootstrapForm):
    new_password = forms.CharField(label="Mật khẩu mới", widget=forms.PasswordInput)


class EnrollForm(BootstrapForm):
    course = forms.ModelChoiceField(label="Khóa học (đăng ký mới / tái đăng ký)", queryset=Course.objects.filter(course_status="ACTIVE"))
    tuition_fee = forms.DecimalField(label="Học phí áp dụng (trống = niêm yết)", required=False, min_value=0)


@login_required
@role_required(RoleCode.ADMIN, RoleCode.CSKH, RoleCode.TEACHER, RoleCode.TA)
def student_360_view(request, pk):
    student = get_object_or_404(Student.objects.select_related("user", "converted_from_lead"), pk=pk)
    if not can_view_student(request.user, student):
        raise PermissionDenied("Bạn không phụ trách học viên này.")
    is_cskh = has_role(request.user, RoleCode.CSKH)
    account_form = AccountForm(request.POST if "provision" in request.POST else None, prefix="acc",
                               initial={"username": student.phone})
    reset_form = ResetPasswordForm(request.POST if "reset_password" in request.POST else None, prefix="rp")
    enroll_form = EnrollForm(request.POST if "enroll" in request.POST else None, prefix="en")
    if request.method == "POST" and not is_cskh:
        raise PermissionDenied(
            "Bạn chỉ có quyền xem hồ sơ học viên, không được thực hiện thao tác này."
        )
    if request.method == "POST" and is_cskh:
        try:
            if "provision" in request.POST and account_form.is_valid():
                provision_student_account(student=student, performed_by=request.user, **account_form.cleaned_data)
                messages.success(request, "Đã cấp tài khoản đăng nhập cho học viên.")
                return redirect("students:student_360", pk=pk)
            if "reset_password" in request.POST and reset_form.is_valid():
                reset_student_password(student=student, password=reset_form.cleaned_data["new_password"],
                                       performed_by=request.user)
                messages.success(request, "Đã đặt lại mật khẩu cổng học viên.")
                return redirect("students:student_360", pk=pk)
            if "toggle_account" in request.POST:
                active = request.POST.get("toggle_account") == "unlock"
                set_student_account_active(student=student, active=active, performed_by=request.user)
                messages.success(request, "Đã mở khóa tài khoản." if active else "Đã khóa tài khoản cổng học viên.")
                return redirect("students:student_360", pk=pk)
            if "enroll" in request.POST and enroll_form.is_valid():
                e = create_enrollment(student=student, performed_by=request.user, **enroll_form.cleaned_data)
                messages.success(request, f"Đã tạo đăng ký ĐK{e.pk} (chờ xác nhận thanh toán/đăng ký).")
                return redirect("training:enrollment_detail", pk=e.pk)
        except (ValidationError, PermissionDenied) as exc:
            target = (account_form if "provision" in request.POST else reset_form if "reset_password" in request.POST
                      else enroll_form)
            if "toggle_account" in request.POST:
                messages.error(request, " ".join(getattr(exc, "messages", [str(exc)])))
            else:
                apply_errors(target, exc)
    only_class_ids = None
    if not has_role(request.user, RoleCode.ADMIN, RoleCode.CSKH):
        # GV/TA: chỉ thấy dữ liệu học tập thuộc lớp mình đang được phân công.
        from apps.training.services import classes_for_user
        only_class_ids = list(classes_for_user(request.user).values_list("pk", flat=True))
    ctx = student_360(student, only_class_ids=only_class_ids)
    if has_role(request.user, RoleCode.TA):
        staff = get_staff(request.user)
        from apps.care.models import LEARNING_CATEGORIES
        ctx["conversations"] = ctx["conversations"].filter(
            tickets__ticket_category__in=LEARNING_CATEGORIES,
            tickets__assigned_to=staff,
        ).distinct()
        ctx["tickets"] = ctx["tickets"].filter(assigned_to=staff)
    can_see_private = has_role(request.user, RoleCode.CSKH, RoleCode.ADMIN)
    if not can_see_private:
        # Giáo viên/Trợ giảng không xem lịch sử tư vấn, tin nhắn Facebook và thông tin thanh toán.
        ctx["consultation_logs"] = []
        ctx["facebook_messages"] = []
    ctx.update(
        can_see_private=can_see_private,
        is_cskh=is_cskh,
        can_open_care=has_role(request.user, RoleCode.CSKH, RoleCode.TA, RoleCode.ADMIN),
        account_form=account_form,
        reset_form=reset_form,
        enroll_form=enroll_form,
    )
    return render(request, "students/student_360.html", ctx)
