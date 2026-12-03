"""Thành phần form/view dùng chung. Mọi thao tác ghi đi qua service để áp dụng business rule."""
from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.forms import modelform_factory
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views import View

from .rbac import has_role


def style_form(form):
    for field in form.fields.values():
        w = field.widget
        if isinstance(w, forms.CheckboxInput):
            css = "form-check-input"
        elif isinstance(w, (forms.Select, forms.SelectMultiple)):
            css = "form-select"
        else:
            css = "form-control"
        w.attrs["class"] = (w.attrs.get("class", "") + " " + css).strip()
        if isinstance(w, forms.DateTimeInput):
            w.input_type = "datetime-local"
            w.format = "%Y-%m-%dT%H:%M"
        elif isinstance(w, forms.DateInput):
            w.input_type = "date"
            w.format = "%Y-%m-%d"
        elif isinstance(w, forms.TimeInput):
            w.input_type = "time"
            w.format = "%H:%M"
        if isinstance(w, forms.Textarea):
            w.attrs.setdefault("rows", 3)
    return form


class BootstrapForm(forms.Form):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        style_form(self)


class BootstrapModelForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        style_form(self)


def apply_errors(form, exc):
    """Đưa lỗi nghiệp vụ (ValidationError/PermissionDenied) vào form để hiển thị."""
    if isinstance(exc, ValidationError) and hasattr(exc, "error_dict"):
        for field, errs in exc.message_dict.items():
            form.add_error(field if field in form.fields else None, errs)
    else:
        form.add_error(None, exc.messages if isinstance(exc, ValidationError) else str(exc))


def run_action(request, func, success_message, **kwargs):
    """Chạy một service từ nút thao tác; trả về kết quả hoặc None khi lỗi (kèm thông báo)."""
    try:
        result = func(**kwargs)
    except ValidationError as exc:
        messages.error(request, " ".join(exc.messages))
        return None
    except PermissionDenied as exc:
        messages.error(request, str(exc) or "Bạn không có quyền thực hiện thao tác này.")
        return None
    if success_message:
        messages.success(request, success_message)
    return result if result is not None else True


class ModelFormView(View):
    """Tạo/sửa một bản ghi. Lớp con override `save_object` để gọi service tương ứng."""

    model = None
    fields = "__all__"
    allowed_roles = ()
    title = "Cập nhật dữ liệu"
    subtitle = ""
    success_url_name = None
    template_name = "core/model_form.html"
    form_class = None

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            from django.contrib.auth.views import redirect_to_login
            return redirect_to_login(request.get_full_path())
        if self.allowed_roles and not has_role(request.user, *self.allowed_roles):
            raise PermissionDenied("Bạn không có quyền thực hiện thao tác này.")
        self.object = self.get_object()
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        return self.model.objects.all()

    def get_object(self):
        pk = self.kwargs.get("pk")
        return get_object_or_404(self.get_queryset(), pk=pk) if pk else None

    def get_form_class(self):
        return self.form_class or modelform_factory(self.model, form=BootstrapModelForm, fields=self.fields)

    def get_initial(self):
        return {}

    def build_form(self):
        form = self.get_form_class()(data=self.request.POST or None, instance=self.object, initial=self.get_initial())
        self.customize_form(form)
        return form

    def customize_form(self, form):
        pass

    def context(self, form):
        return {"form": form, "page_title": self.title, "subtitle": self.subtitle, "object": self.object,
                "back_url": self.request.GET.get("next") or self.request.META.get("HTTP_REFERER", "")}

    def get(self, request, *args, **kwargs):
        return render(request, self.template_name, self.context(self.build_form()))

    def post(self, request, *args, **kwargs):
        form = self.build_form()
        if form.is_valid():
            obj = form.save(commit=False)
            try:
                obj = self.save_object(obj, form) or obj
            except (ValidationError, PermissionDenied) as exc:
                apply_errors(form, exc)
            else:
                messages.success(request, "Đã lưu dữ liệu thành công.")
                return redirect(self.get_success_url(obj))
        return render(request, self.template_name, self.context(form))

    def save_object(self, obj, form):
        obj.full_clean()
        obj.save()
        return obj

    def get_success_url(self, obj):
        nxt = self.request.GET.get("next")
        if nxt and nxt.startswith("/"):
            return nxt
        return reverse(self.success_url_name) if self.success_url_name else self.request.path
