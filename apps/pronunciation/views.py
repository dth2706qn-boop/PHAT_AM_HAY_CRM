"""D6 – Danh mục lỗi phát âm (Quản lý) và hồ sơ phát âm học viên (Giáo viên)."""
from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from apps.core.crud import BootstrapForm, ModelFormView, apply_errors, run_action
from apps.core.rbac import RoleCode, get_staff, has_role, role_required
from apps.core.services import staff_teaches_student
from apps.core.views import SkeletonListView
from apps.students.models import Student

from . import services
from .models import ErrorCategory, ErrorStatus, PronunciationError, StudentPronunciationError


class CatalogListView(SkeletonListView):
    allowed_roles = (RoleCode.ADMIN, RoleCode.TEACHER)
    page_title = "Danh mục lỗi phát âm chuẩn hóa"
    page_description = "Do Quản lý thiết lập; Giáo viên dùng để ghi nhận lỗi đã xác nhận. Không xóa – chuyển Ngừng sử dụng."
    page_eyebrow = "Đào tạo"
    extra_links = [("pronunciation:catalog_import", "Nhập Excel", (RoleCode.ADMIN,)),
                   ("pronunciation:catalog_template", "Tải mẫu Excel", (RoleCode.ADMIN,))]
    create_url_name = "pronunciation:catalog_create"
    create_allowed_roles = (RoleCode.ADMIN,)
    detail_url_name = "pronunciation:catalog_edit"
    detail_label = "Cập nhật"
    columns = [("Mã lỗi", "error_code"), ("Tên lỗi", "error_name"), ("Nhóm", "get_error_category_display"),
               ("Ví dụ", "example"), ("Hướng dẫn sửa", "suggested_correction"), ("Trạng thái", "get_error_status_display")]
    filters = [("error_category", "Nhóm", ErrorCategory.choices), ("error_status", "Trạng thái", ErrorStatus.choices)]

    def get_queryset(self):
        qs = PronunciationError.objects.all()
        q = (self.request.GET.get("q") or "").strip()
        if q:
            qs = qs.filter(Q(error_code__icontains=q) | Q(error_name__icontains=q))
        return self.apply_filters(qs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        if not has_role(self.request.user, RoleCode.ADMIN):
            ctx["detail_url_name"] = None
        return ctx


class CatalogFormView(ModelFormView):
    model = PronunciationError
    fields = ("error_code", "error_name", "error_category", "description", "example", "suggested_correction", "error_status")
    allowed_roles = (RoleCode.ADMIN,)
    title = "Lỗi phát âm chuẩn hóa"
    success_url_name = "pronunciation:catalog"

    def save_object(self, obj, form):
        return services.save_catalog_error(error=obj, performed_by=self.request.user)


class AddErrorForm(BootstrapForm):
    pronunciation_error = forms.ModelChoiceField(label="Lỗi trong danh mục", queryset=PronunciationError.objects.filter(error_status="ACTIVE"))
    note = forms.CharField(label="Ghi chú / minh chứng", required=False)


class SummaryForm(BootstrapForm):
    summary = forms.CharField(label="Nhận xét tổng quan hồ sơ phát âm", widget=forms.Textarea(attrs={"rows": 4}))


@login_required
@role_required(RoleCode.ADMIN, RoleCode.TEACHER)
def student_profile(request, student_id):
    student = get_object_or_404(Student, pk=student_id)
    staff = get_staff(request.user)
    can_edit = has_role(request.user, RoleCode.TEACHER) and staff_teaches_student(staff, student, "TEACHER")
    if not has_role(request.user, RoleCode.ADMIN) and not can_edit:
        raise PermissionDenied("Giáo viên phải được phân công vào lớp của học viên.")
    profile = getattr(student, "pronunciation_profile", None)
    add_form = AddErrorForm(request.POST if "add_error" in request.POST else None, prefix="ae")
    summary_form = SummaryForm(request.POST if "confirm_summary" in request.POST else None, prefix="sm",
                               initial={"summary": profile.summary if profile else ""})
    if request.method == "POST" and can_edit:
        try:
            if "add_error" in request.POST and add_form.is_valid():
                services.record_student_error(student=student, performed_by=request.user, **add_form.cleaned_data)
                messages.success(request, "Đã ghi nhận lỗi.")
                return redirect("pronunciation:student_profile", student_id=student.pk)
            if "confirm_summary" in request.POST and summary_form.is_valid():
                services.confirm_profile(student=student, summary=summary_form.cleaned_data["summary"], performed_by=request.user)
                messages.success(request, "Đã xác nhận nhận xét tổng quan.")
                return redirect("pronunciation:student_profile", student_id=student.pk)
        except (ValidationError, PermissionDenied) as exc:
            apply_errors(add_form if "add_error" in request.POST else summary_form, exc)
        if "change_status" in request.POST:
            err = get_object_or_404(StudentPronunciationError, pk=request.POST.get("error_id"), pronunciation_profile__student=student)
            run_action(request, services.change_error_status, "Đã cập nhật trạng thái cải thiện.", student_error=err,
                       new_status=request.POST.get("new_status"), note=(request.POST.get("note") or "").strip() or None,
                       performed_by=request.user)
            return redirect("pronunciation:student_profile", student_id=student.pk)
    errors = profile.errors.select_related("pronunciation_error", "identified_by", "source_submission__recipient__assignment") \
        .prefetch_related("history__updated_by", "history__evidence_submission__recipient__assignment") if profile else []
    return render(request, "pronunciation/student_profile.html", {"student": student, "profile": profile, "errors": errors,
                  "add_form": add_form, "summary_form": summary_form, "can_edit": can_edit})
