"""CRM – Lead, nhật ký tư vấn, đánh giá đầu vào, chuyển đổi và hội thoại Facebook Messenger."""
import mimetypes
import os

from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Count, Max, OuterRef, Q, Subquery
from django.http import FileResponse, Http404, HttpResponse, HttpResponseBadRequest, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from apps.accounts.models import Staff
from apps.core.crud import BootstrapForm, BootstrapModelForm, ModelFormView, apply_errors, run_action
from apps.core.rbac import RoleCode, get_staff, has_role, role_required
from apps.core.views import SkeletonListView
from apps.students.models import Student
from apps.training.models import Course

from . import facebook_api, services
from .models import (AssessmentStatus, Channel, ConsultationLog, FacebookInboundMessage, InquiryType,
                     InteractionType, Lead, LeadSource, LeadStatus, PlacementAssessment, VerificationStatus)


# ---------------------------------------------------------------------------
# Lead
# ---------------------------------------------------------------------------
class LeadListView(SkeletonListView):
    allowed_roles = (RoleCode.CSKH, RoleCode.TEACHER)
    page_title = "Khách hàng tiềm năng (Lead)"
    page_eyebrow = "Tư vấn tuyển sinh"
    page_description = "Tiếp nhận, tư vấn, gửi đánh giá đầu vào và chuyển Lead thành học viên."
    create_url_name = "crm:lead_create"
    create_allowed_roles = (RoleCode.CSKH,)
    detail_url_name = "crm:lead_detail"
    columns = [("Mã", "lead_id"), ("Họ tên", "full_name"), ("SĐT", "phone"), ("Email", "email"),
               ("Nguồn", "get_lead_source_display"), ("Trạng thái tư vấn", "get_lead_status_display"),
               ("Phụ trách", "assigned_to.staff_name"), ("Ngày tạo", "created_at")]
    filters = [("lead_status", "Trạng thái", LeadStatus.choices), ("lead_source", "Nguồn", LeadSource.choices)]
    search_placeholder = "Tìm theo họ tên, số điện thoại, email..."
    default_sort = "lead_id"
    table_class = "table-leads"

    def dispatch(self, request, *args, **kwargs):
        # Giáo viên không tác nghiệp Lead: chuyển sang danh sách yêu cầu đánh giá được phân công.
        if request.user.is_authenticated and has_role(request.user, RoleCode.TEACHER) \
                and not has_role(request.user, RoleCode.CSKH):
            return redirect("crm:assessment_list")
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        qs = Lead.objects.select_related("assigned_to")
        q = (self.request.GET.get("q") or "").strip()
        if q:
            qs = qs.filter(Q(full_name__icontains=q) | Q(phone__icontains=q) | Q(email__icontains=q))
        return self.apply_filters(qs)


class LeadForm(BootstrapModelForm):
    class Meta:
        model = Lead
        fields = ("full_name", "phone", "email", "lead_source", "lead_status", "assigned_to", "learning_need")
        widgets = {"learning_need": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        current = self.instance.lead_status if self.instance.pk else None
        allowed = [c for c in LeadStatus.choices if c[0] in services.LEAD_EDITABLE_STATUSES or c[0] == current]
        self.fields["lead_status"].choices = allowed
        eligible = Staff.objects.filter(staff_status="ACTIVE", user__is_active=True, user__groups__name="CSKH")
        if self.instance.pk and self.instance.assigned_to_id:
            eligible = Staff.objects.filter(Q(pk=self.instance.assigned_to_id) | Q(pk__in=eligible.values("pk")))
        self.fields["assigned_to"].queryset = eligible.distinct()
        if current in (LeadStatus.REGISTERED, LeadStatus.CONVERTED):
            self.fields["lead_status"].disabled = True


class LeadFormView(ModelFormView):
    model = Lead
    form_class = LeadForm
    allowed_roles = (RoleCode.CSKH,)
    title = "Thông tin khách hàng tiềm năng"

    def get_initial(self):
        return {} if self.object else {"assigned_to": get_staff(self.request.user)}

    def save_object(self, obj, form):
        leads, students = services.find_duplicates(obj.phone, obj.email, exclude_lead=obj if obj.pk else None)
        services.save_lead(lead=obj, performed_by=self.request.user)
        if leads or students:
            names = ", ".join([str(x) for x in leads + students][:5])
            messages.warning(self.request, f"Cảnh báo trùng SĐT/email: {names}. Vui lòng kiểm tra trước khi tiếp tục.")
        return obj

    def get_success_url(self, obj):
        return reverse("crm:lead_detail", args=[obj.pk])


class ConsultationForm(BootstrapModelForm):
    class Meta:
        model = ConsultationLog
        fields = ("interaction_type", "channel", "next_follow_up_at", "content", "result")
        widgets = {"next_follow_up_at": forms.DateTimeInput, "content": forms.Textarea(attrs={"rows": 3}),
                   "result": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["interaction_type"].choices = [c for c in InteractionType.choices
                                                   if c[0] not in ("REGISTRATION_CONFIRMED", "PLACEMENT_TEST")]


class ConsultationEditForm(BootstrapForm):
    content = forms.CharField(label="Nội dung trao đổi", widget=forms.Textarea(attrs={"rows": 4}))
    result = forms.CharField(label="Kết quả tư vấn", required=False, widget=forms.Textarea(attrs={"rows": 3}))
    next_follow_up_at = forms.DateTimeField(label="Dự kiến liên hệ tiếp", required=False, widget=forms.DateTimeInput)
    edit_reason = forms.CharField(label="Lý do chỉnh sửa", required=False, max_length=255)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from apps.core.crud import style_form
        style_form(self)


class ConfirmRegistrationForm(BootstrapForm):
    channel = forms.ChoiceField(label="Kênh xác nhận", choices=Channel.choices)
    note = forms.CharField(label="Nội dung xác nhận (khóa học, hình thức/chứng từ thanh toán)", widget=forms.Textarea(attrs={"rows": 3}))
    payment_confirmed = forms.BooleanField(label="Tôi xác nhận khách hàng đã đăng ký và hoàn tất thanh toán")


class ConvertForm(BootstrapForm):
    course = forms.ModelChoiceField(label="Khóa học đăng ký", queryset=Course.objects.filter(course_status="ACTIVE"))
    tuition_fee = forms.DecimalField(label="Học phí áp dụng (để trống = học phí niêm yết)", required=False, min_value=0)
    existing_student = forms.ModelChoiceField(label="Liên kết hồ sơ học viên sẵn có (nếu trùng)", required=False,
                                              queryset=Student.objects.none())

    def __init__(self, *args, candidates=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["existing_student"].queryset = Student.objects.filter(pk__in=[s.pk for s in candidates or []])


def _suggested_courses(lead, assessments):
    """Khóa học đang mở bán; đánh dấu khóa được Giáo viên đề xuất hoặc trùng trình độ đề xuất."""
    latest = next((a for a in assessments if a.assessment_status == AssessmentStatus.COMPLETED), None)
    rows = []
    for course in Course.objects.filter(course_status="ACTIVE").order_by("course_id"):
        recommended = False
        if latest:
            if latest.recommended_course_id == course.pk:
                recommended = True
            elif latest.recommended_level and course.level and \
                    latest.recommended_level.replace(" ", "").lower() in course.level.replace(" ", "").lower():
                recommended = True
        rows.append({"course": course, "recommended": recommended})
    rows.sort(key=lambda r: (not r["recommended"], r["course"].course_id))
    return rows, latest


@login_required
@role_required(RoleCode.CSKH, RoleCode.TEACHER)
def lead_detail(request, pk):
    lead = get_object_or_404(Lead.objects.select_related("assigned_to"), pk=pk)
    user = request.user
    is_cskh = has_role(user, RoleCode.CSKH)
    if not is_cskh:
        # Giáo viên chỉ xem Lead có yêu cầu đánh giá được phân công cho mình.
        if not services.assessments_for_user(user).filter(lead=lead).exists():
            raise PermissionDenied("Giáo viên chỉ xem Lead có yêu cầu đánh giá đầu vào được phân công.")
    dup_leads, dup_students = services.find_duplicates(lead.phone, lead.email, exclude_lead=lead) if is_cskh else ([], [])
    log_form = ConsultationForm(request.POST if "add_log" in request.POST else None, prefix="log")
    confirm_form = ConfirmRegistrationForm(request.POST if "confirm_registration" in request.POST else None, prefix="cf")
    convert_form = ConvertForm(request.POST if "convert" in request.POST else None, prefix="cv", candidates=dup_students)

    if request.method == "POST":
        if not is_cskh:
            raise PermissionDenied("Chỉ CSKH được cập nhật Lead.")
        try:
            if "add_log" in request.POST and log_form.is_valid():
                services.log_consultation(lead=lead, performed_by=user, **log_form.cleaned_data)
                messages.success(request, "Đã ghi nhật ký tư vấn.")
                return redirect("crm:lead_detail", pk=pk)
            if "confirm_registration" in request.POST and confirm_form.is_valid():
                services.confirm_registration(lead=lead, performed_by=user, **confirm_form.cleaned_data)
                messages.success(request, "Đã xác nhận đăng ký & thanh toán.")
                return redirect("crm:lead_detail", pk=pk)
            if "convert" in request.POST and convert_form.is_valid():
                d = convert_form.cleaned_data
                student, enrollment = services.convert_lead(lead=lead, course=d["course"], performed_by=user,
                                                            tuition_fee=d["tuition_fee"], existing_student=d["existing_student"])
                messages.success(request, f"Đã chuyển đổi: {student.code}, đăng ký ĐK{enrollment.pk} vào danh sách chờ xếp lớp.")
                return redirect("students:student_360", pk=student.pk)
        except (ValidationError, PermissionDenied) as exc:
            target = (log_form if "add_log" in request.POST else confirm_form if "confirm_registration" in request.POST
                      else convert_form)
            apply_errors(target, exc)

    assessments = list(services.assessments_for_user(user).filter(lead=lead).order_by("-assessment_id"))
    course_rows, latest_assessment = _suggested_courses(lead, assessments)
    fb_psids = list(FacebookInboundMessage.objects.filter(linked_lead=lead).values("sender_id", "sender_name")
                    .annotate(last=Max("received_at"), total=Count("pk")).order_by("-last"))
    for row in fb_psids:
        row["first_pk"] = FacebookInboundMessage.objects.filter(sender_id=row["sender_id"]).order_by("pk").values_list("pk", flat=True).first()
    return render(request, "crm/lead_detail.html", {
        "lead": lead, "logs": lead.consultation_logs.select_related("performed_by", "updated_by").prefetch_related("revisions__edited_by"),
        "is_cskh": is_cskh, "log_form": log_form, "confirm_form": confirm_form, "convert_form": convert_form,
        "dup_leads": dup_leads, "dup_students": dup_students, "fb_threads": fb_psids,
        "converted_student": getattr(lead, "converted_student", None),
        "proof": services.registration_confirmation(lead), "assessments": assessments,
        "latest_assessment": latest_assessment, "course_rows": course_rows,
        "editable_log_types": services.EDITABLE_LOG_TYPES,
    })


@login_required
@role_required(RoleCode.CSKH)
def consultation_edit(request, pk):
    log = get_object_or_404(ConsultationLog.objects.select_related("lead", "performed_by"), pk=pk)
    initial = {"content": log.content, "result": log.result, "next_follow_up_at": log.next_follow_up_at}
    form = ConsultationEditForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        try:
            services.edit_consultation_log(log=log, performed_by=request.user, **form.cleaned_data)
        except (ValidationError, PermissionDenied) as exc:
            apply_errors(form, exc)
        else:
            messages.success(request, "Đã cập nhật nhật ký tư vấn. Nội dung trước khi sửa được lưu trong lịch sử.")
            return redirect("crm:lead_detail", pk=log.lead_id)
    return render(request, "core/model_form.html", {
        "form": form, "page_title": f"Sửa nhật ký tư vấn – {log.lead.full_name}",
        "subtitle": f"{log.get_interaction_type_display()} · {log.get_channel_display()} · ghi bởi {log.performed_by.staff_name} lúc {log.interaction_at:%d/%m/%Y %H:%M}",
        "back_url": reverse("crm:lead_detail", args=[log.lead_id]),
        "revisions": log.revisions.select_related("edited_by"),
    })


# ---------------------------------------------------------------------------
# Đánh giá đầu vào
# ---------------------------------------------------------------------------
class AssessmentListView(SkeletonListView):
    allowed_roles = (RoleCode.CSKH, RoleCode.TEACHER, RoleCode.ADMIN)
    page_title = "Đánh giá đầu vào"
    page_eyebrow = "Tư vấn tuyển sinh"
    page_description = "Yêu cầu đánh giá năng lực của khách hàng tiềm năng giữa CSKH và Giáo viên."
    detail_url_name = "crm:assessment_detail"
    detail_label = "Mở"
    columns = [("Mã", "assessment_id"), ("Lead", "lead.full_name"), ("SĐT", "lead.phone"),
               ("Giáo viên", "assigned_teacher.staff_name"), ("CSKH gửi", "requested_by.staff_name"),
               ("Trạng thái", "get_assessment_status_display"), ("Gửi lúc", "requested_at"), ("Trả kết quả", "result_sent_at")]
    filters = [("assessment_status", "Trạng thái", AssessmentStatus.choices)]
    search_placeholder = "Tìm theo tên hoặc SĐT của Lead..."
    default_sort = "assessment_id"

    def get_context_data(self, **kwargs):
        from apps.core.templatetags.pah_tags import status_badge
        ctx = super().get_context_data(**kwargs)
        for row in ctx["rows"]:
            a = row["obj"]
            if a.is_open and not a.has_audio and a.assessment_status != AssessmentStatus.WAITING_WORK:
                row["cells"][5] = (status_badge("PENDING", "Thiếu bài ghi âm"), "col-status")
        return ctx

    def get_queryset(self):
        qs = services.assessments_for_user(self.request.user)
        if self.request.GET.get("mine") and has_role(self.request.user, RoleCode.CSKH):
            qs = qs.filter(requested_by=get_staff(self.request.user))
        q = (self.request.GET.get("q") or "").strip()
        if q:
            qs = qs.filter(Q(lead__full_name__icontains=q) | Q(lead__phone__icontains=q))
        if has_role(self.request.user, RoleCode.TEACHER) and not has_role(self.request.user, RoleCode.CSKH, RoleCode.ADMIN):
            self.page_description = "Các yêu cầu đánh giá đầu vào được CSKH phân công cho bạn."
        return self.apply_filters(qs)


class AssessmentRequestForm(BootstrapForm):
    assigned_teacher = forms.ModelChoiceField(label="Giáo viên phụ trách (chọn khi gửi)", queryset=Staff.objects.none(), required=False)
    audio_file = forms.FileField(label="File ghi âm của ứng viên", required=False,
                                 widget=forms.ClearableFileInput(attrs={"accept": "audio/*"}))
    audio_url = forms.URLField(label="Hoặc link ghi âm (Google Drive/Cloud)", required=False)
    attachment_file = forms.FileField(label="Tài liệu/bài làm đính kèm", required=False)
    attachment_url = forms.URLField(label="Hoặc link tài liệu", required=False)
    request_note = forms.CharField(label="Nội dung cần đánh giá", widget=forms.Textarea(attrs={"rows": 3}))
    candidate_work = forms.CharField(label="Bài làm dạng văn bản (nếu có)", required=False,
                                     widget=forms.Textarea(attrs={"rows": 3}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["assigned_teacher"].queryset = services.teacher_candidates()
        self.fields["audio_file"].help_text = (f"Định dạng {', '.join(services.AUDIO_EXTENSIONS)}; tối đa "
                                               f"{settings.ASSESSMENT_MAX_AUDIO_MB} MB.")
        self.fields["attachment_file"].help_text = f"PDF, Word, ảnh, văn bản; tối đa {settings.ASSESSMENT_MAX_ATTACHMENT_MB} MB."


class AssessmentAudioForm(BootstrapForm):
    audio_file = forms.FileField(label="File ghi âm khách hàng", required=False,
                                 widget=forms.ClearableFileInput(attrs={"accept": "audio/*"}))
    audio_url = forms.URLField(label="Hoặc link bài ghi âm/video", required=False, max_length=1000)


class AssessmentResultForm(forms.ModelForm):
    class Meta:
        model = PlacementAssessment
        fields = ("pronunciation_score", "english_score", "recommended_level", "recommended_course",
                  "pronunciation_result", "english_result", "teacher_comment")
        widgets = {"pronunciation_result": forms.Textarea(attrs={"rows": 3}),
                   "english_result": forms.Textarea(attrs={"rows": 3}),
                   "teacher_comment": forms.Textarea(attrs={"rows": 3}),
                   "pronunciation_score": forms.NumberInput(attrs={"step": "0.5", "min": 0, "max": 10}),
                   "english_score": forms.NumberInput(attrs={"step": "0.5", "min": 0, "max": 10})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from apps.core.crud import style_form
        self.fields["recommended_course"].queryset = Course.objects.filter(course_status="ACTIVE").order_by("course_id")
        self.fields["recommended_level"].widget.attrs["list"] = "level-options"
        self.fields["recommended_level"].help_text = "Ví dụ: A1–A2, A2–B1, B1–B2, B2–C1, Starters/Movers/Flyers."
        style_form(self)


@login_required
@role_required(RoleCode.CSKH)
def assessment_create(request, lead_id):
    lead = get_object_or_404(Lead, pk=lead_id)
    form = AssessmentRequestForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        try:
            a = services.create_assessment(lead=lead, performed_by=request.user,
                                           wait_for_work=request.POST.get("action") == "wait", **form.cleaned_data)
        except (ValidationError, PermissionDenied) as exc:
            apply_errors(form, exc)
        else:
            messages.success(request, "Đã lưu yêu cầu chờ bài test." if a.assessment_status == AssessmentStatus.WAITING_WORK
                             else f"Đã gửi yêu cầu {a.code} cho Giáo viên {a.assigned_teacher.staff_name}.")
            return redirect("crm:assessment_detail", pk=a.pk)
    return render(request, "crm/assessment_create.html", {
        "form": form, "page_title": f"Yêu cầu đánh giá đầu vào – {lead.full_name}",
        "subtitle": "CSKH tiếp nhận bài test khách hàng gửi qua kênh tư vấn. Cần có file ghi âm hoặc link ghi âm/video trước khi gửi Giáo viên.",
        "back_url": reverse("crm:lead_detail", args=[lead.pk]), "multipart": True, "submit_label": "Gửi yêu cầu đánh giá",
    })


@login_required
@role_required(RoleCode.CSKH, RoleCode.TEACHER, RoleCode.ADMIN)
def assessment_detail(request, pk):
    a = get_object_or_404(services.assessments_for_user(request.user), pk=pk)
    user = request.user
    staff = get_staff(user)
    is_cskh = has_role(user, RoleCode.CSKH)
    is_admin = has_role(user, RoleCode.ADMIN)
    is_assigned_teacher = has_role(user, RoleCode.TEACHER) and staff and a.assigned_teacher_id == staff.pk
    result_form = AssessmentResultForm(request.POST if "save_result" in request.POST else None, instance=a, prefix="rs")
    if request.method == "POST":
        action = next((k for k in ("accept", "start", "save_result", "cancel", "reopen", "reassign", "update_audio", "send_waiting") if k in request.POST), None)
        if action == "send_waiting":
            teacher_id = request.POST.get("teacher_id", "")
            teacher = services.teacher_candidates().filter(pk=teacher_id).first() if teacher_id.isdigit() else None
            run_action(request, services.send_waiting_assessment, "Đã gửi bài test cho Giáo viên.",
                       assessment=a, performed_by=user, teacher=teacher)
        elif action == "update_audio":
            form = AssessmentAudioForm(request.POST, request.FILES)
            if form.is_valid():
                run_action(request, services.update_assessment_audio, "Đã cập nhật bài ghi âm.",
                           assessment=a, performed_by=user, **form.cleaned_data)
            else:
                for errs in form.errors.values():
                    messages.error(request, " ".join(errs))
        elif action == "accept":
            run_action(request, services.accept_assessment, "Đã tiếp nhận yêu cầu.", assessment=a, performed_by=user)
        elif action == "start":
            run_action(request, services.start_assessment, "Đã chuyển sang Đang đánh giá.", assessment=a, performed_by=user)
        elif action == "save_result":
            if result_form.is_valid():
                send = request.POST.get("save_result") == "send"
                data = {f: result_form.cleaned_data.get(f) for f in services.RESULT_FIELDS}
                try:
                    services.save_assessment_result(assessment=a, performed_by=user, send=send, **data)
                except (ValidationError, PermissionDenied) as exc:
                    apply_errors(result_form, exc)
                    return _render_assessment(request, a, result_form, is_cskh, is_admin, is_assigned_teacher)
                messages.success(request, "Đã gửi kết quả cho CSKH." if send else "Đã lưu nháp kết quả đánh giá.")
            else:
                return _render_assessment(request, a, result_form, is_cskh, is_admin, is_assigned_teacher)
        elif action == "cancel":
            run_action(request, services.cancel_assessment, "Đã hủy yêu cầu.", assessment=a, performed_by=user,
                       reason=request.POST.get("reason", ""))
        elif action == "reopen":
            run_action(request, services.reopen_assessment, "Đã mở lại để Giáo viên chỉnh sửa.", assessment=a,
                       performed_by=user, reason=request.POST.get("reason", ""))
        elif action == "reassign":
            teacher = services.teacher_candidates().filter(pk=request.POST.get("teacher_id")).first()
            if teacher is None:
                messages.error(request, "Vui lòng chọn Giáo viên hợp lệ.")
            else:
                run_action(request, services.reassign_assessment, "Đã đổi Giáo viên phụ trách.", assessment=a,
                           performed_by=user, teacher=teacher)
        return redirect("crm:assessment_detail", pk=pk)
    return _render_assessment(request, a, result_form, is_cskh, is_admin, is_assigned_teacher)


def _render_assessment(request, a, result_form, is_cskh, is_admin, is_assigned_teacher):
    return render(request, "crm/assessment_detail.html", {
        "a": a, "result_form": result_form, "is_cskh": is_cskh, "is_admin": is_admin,
        "is_assigned_teacher": is_assigned_teacher,
        "audio_form": AssessmentAudioForm(),
        "can_update_audio": is_cskh and a.is_open and (not a.has_audio or (a.assessment_status != "IN_PROGRESS" and not a.evaluated_at)),
        "can_edit_result": is_assigned_teacher and a.has_audio and a.assessment_status in ("PENDING", "ACCEPTED", "IN_PROGRESS"),
        "history": a.history.select_related("performed_by"),
        "teachers": services.teacher_candidates().exclude(pk=a.assigned_teacher_id),
        "waiting_teachers": services.teacher_candidates(),
        "level_options": ["A1", "A1–A2", "A2–B1", "B1–B2", "B2–C1", "Starters", "Movers", "Flyers"],
        "audio_mime": mimetypes.guess_type(a.audio_file.name)[0] if a.audio_file else None,
    })


@login_required
@role_required(RoleCode.CSKH, RoleCode.TEACHER, RoleCode.ADMIN)
def assessment_file(request, pk, kind):
    """Tải/nghe tệp đính kèm qua kiểm tra quyền – không có đường dẫn /media/ công khai."""
    a = get_object_or_404(services.assessments_for_user(request.user), pk=pk)
    field = {"audio": a.audio_file, "attachment": a.attachment_file}.get(kind)
    if not field:
        raise Http404("Không có tệp.")
    try:
        handle = field.open("rb")
    except (FileNotFoundError, OSError):
        raise Http404("Tệp không còn trên máy chủ.")
    filename = f"{a.code}-{kind}{os.path.splitext(field.name)[1]}"
    response = FileResponse(handle, as_attachment=(kind != "audio" and request.GET.get("inline") != "1"),
                            filename=filename, content_type=mimetypes.guess_type(field.name)[0] or "application/octet-stream")
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    return response


# ---------------------------------------------------------------------------
# Facebook Page Messenger
# ---------------------------------------------------------------------------
class FacebookInboxView(SkeletonListView):
    allowed_roles = (RoleCode.CSKH,)
    page_title = "Tin nhắn Facebook Page"
    page_eyebrow = "Facebook Messenger"
    page_description = "Nhận tin nhắn khách hàng gửi đến Fanpage và trả lời trực tiếp từ CRM."
    module_code = "FACEBOOK"
    template_name = "crm/facebook_inbox.html"
    detail_url_name = "crm:facebook_detail"
    detail_label = "Mở hội thoại"
    columns = [("Tin mới nhất", "received_at"), ("Khách hàng", "display_sender"), ("Nội dung mới nhất", "content"),
               ("Nhóm nội dung", "get_inquiry_type_display"), ("Số tin", "sender_message_count"),
               ("Chưa tiếp nhận", "pending_count"), ("Xác minh", "get_verification_status_display"),
               ("Hồ sơ liên kết", "linked_profile")]
    sortable = {"sender_message_count": "sender_message_count", "pending_count": "pending_count",
                "display_sender": "sender_name"}
    filters = [("verification_status", "Xác minh", VerificationStatus.choices),
               ("inquiry_type", "Nhóm nội dung", InquiryType.choices)]
    search_placeholder = "Tìm theo nội dung, tên hoặc PSID người gửi..."
    table_class = "facebook-inbox-list"

    def get_queryset(self):
        latest_for_sender = FacebookInboundMessage.objects.filter(sender_id=OuterRef("sender_id")) \
            .order_by("-received_at", "-pk").values("pk")[:1]
        sender_total = FacebookInboundMessage.objects.filter(sender_id=OuterRef("sender_id")) \
            .values("sender_id").annotate(total=Count("pk")).values("total")[:1]
        pending = FacebookInboundMessage.objects.filter(sender_id=OuterRef("sender_id"), acknowledged_at__isnull=True) \
            .values("sender_id").annotate(total=Count("pk")).values("total")[:1]
        qs = FacebookInboundMessage.objects.filter(pk=Subquery(latest_for_sender)).annotate(
            sender_message_count=Subquery(sender_total), pending_count=Subquery(pending),
        ).select_related("linked_lead", "linked_student")
        if self.request.GET.get("pending"):
            qs = qs.filter(pending_count__gt=0)
        q = (self.request.GET.get("q") or "").strip()
        if q:
            matching_senders = FacebookInboundMessage.objects.filter(
                Q(content__icontains=q) | Q(sender_name__icontains=q) | Q(sender_id__icontains=q)
            ).values("sender_id").distinct()
            qs = qs.filter(sender_id__in=Subquery(matching_senders))
        return self.apply_filters(qs).order_by("-received_at", "-pk")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["fb_status"] = facebook_api.config_status()
        return ctx


FacebookInboundMessage.display_sender = property(
    lambda self: (self.sender_name or f"PSID …{self.sender_id[-6:]}") + (" [DEMO]" if self.is_demo else ""))
FacebookInboundMessage.linked_profile = property(
    lambda self: self.linked_lead or self.linked_student or "Chưa liên kết")


class NewLeadFromMessageForm(BootstrapForm):
    full_name = forms.CharField(label="Họ và tên", max_length=150)
    phone = forms.CharField(label="Số điện thoại (bắt buộc để xác minh)", max_length=20)
    email = forms.EmailField(label="Email", required=False)


class ReplyForm(forms.Form):
    text = forms.CharField(label="Nội dung trả lời", max_length=facebook_api.MESSAGE_MAX_LENGTH,
                           widget=forms.Textarea(attrs={"rows": 2, "class": "form-control",
                                                        "placeholder": "Nhập nội dung trả lời khách hàng..."}))


@login_required
@role_required(RoleCode.CSKH)
def facebook_detail(request, pk):
    msg = get_object_or_404(FacebookInboundMessage, pk=pk)
    psid = msg.sender_id
    latest = FacebookInboundMessage.objects.filter(sender_id=psid).order_by("-received_at", "-pk").first()
    new_lead_form = NewLeadFromMessageForm(request.POST if "new_lead" in request.POST else None, prefix="nl",
                                           initial={"full_name": latest.sender_name})
    reply_form = ReplyForm(request.POST if "send_reply" in request.POST else None)
    q = (request.GET.get("q") or "").strip()
    lead_results = Lead.objects.filter(Q(full_name__icontains=q) | Q(phone__icontains=q))[:10] if q else []
    student_results = Student.objects.filter(Q(full_name__icontains=q) | Q(phone__icontains=q))[:10] if q else []
    if request.method == "POST":
        if "send_reply" in request.POST:
            if reply_form.is_valid():
                try:
                    out = services.send_facebook_reply(psid=psid, text=reply_form.cleaned_data["text"],
                                                       performed_by=request.user)
                except (ValidationError, PermissionDenied) as exc:
                    messages.error(request, " ".join(getattr(exc, "messages", [str(exc)])))
                else:
                    if out.send_status == "SENT":
                        messages.success(request, "Đã gửi tin nhắn qua Facebook Messenger.")
                    else:
                        messages.error(request, f"{out.get_send_status_display()}: {out.error_message}")
                return redirect("crm:facebook_detail", pk=pk)
        elif "acknowledge" in request.POST:
            n = services.acknowledge_sender(psid=psid, performed_by=request.user)
            messages.success(request, f"Đã tiếp nhận {n} tin nhắn." if n else "Không còn tin chưa tiếp nhận.")
            return redirect("crm:facebook_detail", pk=pk)
        elif "set_inquiry" in request.POST:
            target = get_object_or_404(FacebookInboundMessage, pk=request.POST.get("message_id"), sender_id=psid)
            run_action(request, services.set_inquiry_type, "Đã cập nhật nhóm nội dung.", message=target,
                       inquiry_type=request.POST.get("inquiry_type"), performed_by=request.user)
            return redirect("crm:facebook_detail", pk=pk)
        elif "new_lead" in request.POST and new_lead_form.is_valid():
            d = new_lead_form.cleaned_data
            try:
                services.link_message_to_lead(message=latest, performed_by=request.user,
                                              new_lead_data={"full_name": d["full_name"], "phone": d["phone"], "email": d["email"] or None})
                latest.refresh_from_db()
                messages.success(request, "Đã tạo Lead từ tin nhắn.")
                return redirect("crm:lead_detail", pk=latest.linked_lead_id)
            except (ValidationError, PermissionDenied) as exc:
                apply_errors(new_lead_form, exc)
        elif "link_lead" in request.POST:
            lead = get_object_or_404(Lead, pk=request.POST.get("lead_id"))
            if run_action(request, services.link_message_to_lead, "Đã liên kết hội thoại với Lead.", message=latest,
                          performed_by=request.user, lead=lead):
                return redirect("crm:facebook_detail", pk=pk)
        elif "link_student" in request.POST:
            student = get_object_or_404(Student, pk=request.POST.get("student_id"))
            conv = None
            if request.POST.get("conversation_id"):
                conv = student.conversations.filter(pk=request.POST["conversation_id"]).first()
            if run_action(request, services.link_message_to_student, "Đã xác minh người gửi là học viên.", message=latest,
                          student=student, performed_by=request.user, conversation=conv):
                return redirect("crm:facebook_detail", pk=pk)
        elif "lead_status" in request.POST and latest.linked_lead_id:
            lead = latest.linked_lead
            new_status = request.POST.get("lead_status")
            if new_status in services.LEAD_EDITABLE_STATUSES:
                lead.lead_status = new_status
                if run_action(request, services.save_lead, "Đã cập nhật trạng thái tư vấn.", lead=lead,
                              performed_by=request.user):
                    return redirect("crm:facebook_detail", pk=pk)
        elif "ignore" in request.POST:
            if run_action(request, services.ignore_message, "Đã đánh dấu không xử lý.", message=latest, performed_by=request.user):
                return redirect("crm:facebook_inbox")
    allowed, tag, deadline, _last_in = services.reply_window(psid)
    return render(request, "crm/facebook_detail.html", {
        "msg": latest, "thread": services.facebook_thread(psid), "new_lead_form": new_lead_form, "q": q,
        "reply_form": reply_form, "lead_results": lead_results, "student_results": student_results,
        "fb_status": facebook_api.config_status(), "window_open": allowed, "window_tag": tag,
        "window_deadline": deadline, "inquiry_choices": InquiryType.choices,
        "pending_count": FacebookInboundMessage.objects.filter(sender_id=psid, acknowledged_at__isnull=True).count(),
        "is_demo_thread": not FacebookInboundMessage.objects.filter(sender_id=psid, is_demo=False).exists(),
        "lead_status_choices": [c for c in LeadStatus.choices if c[0] in services.LEAD_EDITABLE_STATUSES],
    })


@login_required
@role_required(RoleCode.CSKH)
@require_POST
def facebook_check_connection(request):
    if not facebook_api.can_send():
        messages.error(request, "Chưa cấu hình: thiếu " + ", ".join(facebook_api.missing_settings(facebook_api.REQUIRED_SEND)) + ".")
    else:
        try:
            page = facebook_api.check_connection()
        except facebook_api.GraphAPIError as exc:
            messages.error(request, "Kết nối thất bại. " + exc.user_message)
        except facebook_api.ConnectionMismatch as exc:
            messages.error(request, "Kết nối chưa đúng cấu hình. " + str(exc))
        else:
            messages.success(request, f"Kết nối Graph API thành công: Trang “{page.get('name', '?')}” (ID {page.get('id', '?')}).")
    return redirect("crm:facebook_inbox")


@csrf_exempt
def facebook_webhook(request):
    """Webhook Meta: GET xác minh (hub.challenge), POST nhận sự kiện (kiểm tra chữ ký X-Hub-Signature-256)."""
    if request.method == "GET":
        token = settings.FACEBOOK_VERIFY_TOKEN
        if token and request.GET.get("hub.mode") == "subscribe" and request.GET.get("hub.verify_token") == token:
            return HttpResponse(request.GET.get("hub.challenge", ""), content_type="text/plain")
        return HttpResponseForbidden("Verify token không hợp lệ.")
    if request.method != "POST":
        return HttpResponseBadRequest()
    if not services.verify_signature(request.body, request.headers.get("X-Hub-Signature-256", "")):
        return HttpResponseForbidden("Chữ ký không hợp lệ.")
    payload = services.parse_json(request.body)
    if payload is None:
        return HttpResponseBadRequest("JSON không hợp lệ.")
    services.ingest_webhook_payload(payload)
    return HttpResponse("EVENT_RECEIVED")
