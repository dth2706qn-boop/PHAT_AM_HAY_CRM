"""D5 – Hàng chờ chấm bài, soạn/duyệt Feedback (DFD 3.3, 3.4)."""
from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Case, IntegerField, OuterRef, Q, Subquery, Value, When
from django.urls import reverse
from apps.core.templatetags.pah_tags import status_badge
from django.shortcuts import get_object_or_404, redirect, render

from apps.core.crud import BootstrapForm, apply_errors, run_action
from apps.core.rbac import RoleCode, get_staff, has_role, role_required
from apps.core.services import is_class_staff
from apps.core.views import SkeletonListView
from apps.learning.models import Submission, SubmissionStatus
from apps.pronunciation.models import PronunciationError
from apps.pronunciation.models import ImprovementStatus, StudentPronunciationError
from apps.pronunciation.services import change_error_status, record_student_error
from apps.training.models import Enrollment

from . import services
from .models import Feedback, FeedbackStatus


def _staff_class_filter(user, prefix):
    if has_role(user, RoleCode.ADMIN):
        return Q()
    staff = get_staff(user)
    return Q(**{f"{prefix}__staff_assignments__staff": staff, f"{prefix}__staff_assignments__assignment_status": "ACTIVE"})


class ReviewQueueView(SkeletonListView):
    priority_sort = ("queue_priority",)
    allowed_roles = (RoleCode.ADMIN, RoleCode.TEACHER, RoleCode.TA)
    page_title = "Chấm bài & nhận xét"
    page_eyebrow = "Học tập"
    page_description = ("Hiển thị lượt nộp mới nhất của mỗi học viên theo từng bài tập. "
                        "Ưu tiên bài chưa chấm và chờ duyệt lên đầu; bài đã chấm hiển thị bên dưới.")
    detail_url_name = "feedback:submission_review"
    detail_label = "Chấm bài"
    columns = [("Mã", "submission_id"), ("Học viên", "recipient.enrollment.student.full_name"), ("Bài tập", "recipient.assignment.title"),
               ("Lớp", "recipient.assignment.class_obj.class_name"), ("Nộp lúc", "submitted_at"), ("Lần nộp", "attempt_number"),
               ("Đúng hạn", "timing_label"), ("Trạng thái chấm", "get_submission_status_display")]
    filters = [("submission_status", "Trạng thái", [
        ("PENDING", "Chưa chấm"),
        (SubmissionStatus.REVIEWED, "Đã chấm"),
        ("PENDING_FEEDBACK", "Chờ duyệt Feedback"),
    ])]
    extra_links = []

    def apply_filters(self, qs):
        if self.request.GET.get("submission_status") == "PENDING":
            return qs.filter(submission_status__in=Submission.PENDING_REVIEW_STATUSES,
                             pending_feedback_id__isnull=True)
        if self.request.GET.get("submission_status") == "PENDING_FEEDBACK":
            return qs.filter(pending_feedback_id__isnull=False, submission_status__in=Submission.PENDING_REVIEW_STATUSES)
        if self.request.GET.get("submission_status") == SubmissionStatus.UNDER_REVIEW:
            return qs.filter(submission_status=SubmissionStatus.UNDER_REVIEW, pending_feedback_id__isnull=True)
        return super().apply_filters(qs)

    def get_queryset(self):
        qs = Submission.objects.filter(is_final=True).select_related(
            "recipient__assignment__class_obj", "recipient__enrollment__student")
        qs = qs.filter(_staff_class_filter(self.request.user, "recipient__assignment__class_obj")).distinct()
        qs = qs.exclude(submission_status=SubmissionStatus.CANCELLED)
        q = (self.request.GET.get("q") or "").strip()
        if q:
            qs = qs.filter(Q(recipient__enrollment__student__full_name__icontains=q) | Q(recipient__assignment__title__icontains=q))
        pending = Feedback.objects.filter(submission_id=OuterRef("pk"), feedback_status=FeedbackStatus.PENDING_REVIEW).order_by("-created_at", "-pk")
        qs = qs.annotate(pending_feedback_id=Subquery(pending.values("pk")[:1]))
        # Chưa chấm trước, mới nhất trước trong mỗi nhóm.
        return self.apply_filters(qs).annotate(queue_priority=Case(
            When(submission_status__in=Submission.PENDING_REVIEW_STATUSES, then=Value(0)),
            default=Value(1), output_field=IntegerField(),
        )).order_by("queue_priority", "-submitted_at", "-submission_id")

    def get_context_data(self, **kwargs):
        from apps.learning.services import pending_review_count

        ctx = super().get_context_data(**kwargs)
        ctx["page_description"] = f"{self.page_description} Hiện có {pending_review_count(self.request.user)} bài cần xử lý (chưa chấm hoặc chờ duyệt)."
        is_ta = has_role(self.request.user, RoleCode.TA) and not has_role(self.request.user, RoleCode.TEACHER)
        if is_ta:
            ctx["extra_links"] = [("feedback:pending_list", "Feedback của tôi")]
        for row in ctx["rows"]:
            sub = row["obj"]
            if sub.recipient.assignment.assignment_type == "FINAL":
                value, css = row["cells"][2]
                row["cells"][2] = (f"{value} · Cuối khóa", css)
            if sub.is_graded:
                row["detail_label"] = "Xem kết quả"
            elif sub.pending_feedback_id:
                row["cells"][-1] = (status_badge("PENDING_REVIEW", "Chờ duyệt Feedback"), "col-status")
                can_review = has_role(self.request.user, RoleCode.TEACHER) and is_class_staff(
                    get_staff(self.request.user), sub.recipient.assignment.class_obj, "TEACHER")
                row["detail_label"] = "Duyệt Feedback" if can_review else "Xem Feedback"
                row["detail_href"] = reverse("feedback:feedback_detail", args=[sub.pending_feedback_id])
            else:
                row["detail_label"] = "Chấm nháp" if is_ta else "Chấm bài"
        return ctx


class PendingFeedbackView(SkeletonListView):
    priority_sort = ("queue_priority",)
    allowed_roles = (RoleCode.ADMIN, RoleCode.TEACHER, RoleCode.TA)
    page_title = "Feedback chờ duyệt"
    page_eyebrow = "Học tập"
    page_description = "Nhận xét đã gửi duyệt; chỉ Giáo viên phụ trách được duyệt và công bố cho học viên."
    detail_url_name = "feedback:feedback_detail"
    columns = [("Mã", "feedback_id"), ("Học viên", "enrollment.student.full_name"), ("Loại", "get_feedback_type_display"),
               ("Người soạn", "created_by.staff_name"), ("Trạng thái", "get_feedback_status_display"), ("Tạo lúc", "created_at")]
    extra_links = [("feedback:review_queue", "Chấm bài & nhận xét", ())]

    def is_ta(self):
        return has_role(self.request.user, RoleCode.TA) and not has_role(self.request.user, RoleCode.TEACHER)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        if self.is_ta():
            ctx["page_title"] = "Feedback của tôi"
            ctx["page_description"] = "Theo dõi bản nháp, nhận xét chờ duyệt và kết quả duyệt của bạn."
            ctx["filter_controls"] = [("feedback_status", "Trạng thái", FeedbackStatus.choices,
                                       self.request.GET.get("feedback_status", ""))]
        for row in ctx["rows"]:
            fb = row["obj"]
            if (fb.feedback_status == FeedbackStatus.PENDING_REVIEW
                    and has_role(self.request.user, RoleCode.TEACHER)
                    and is_class_staff(get_staff(self.request.user), fb.enrollment.class_obj, "TEACHER")):
                row["detail_label"] = "Duyệt Feedback"
        return ctx

    def get_queryset(self):
        qs = Feedback.objects.select_related("enrollment__student", "enrollment__class_obj", "created_by")
        qs = qs.filter(_staff_class_filter(self.request.user, "enrollment__class_obj")).distinct()
        if self.is_ta():
            qs = qs.filter(created_by=get_staff(self.request.user))
            status = self.request.GET.get("feedback_status")
            if status:
                qs = qs.filter(feedback_status=status)
        else:
            qs = qs.filter(feedback_status=FeedbackStatus.PENDING_REVIEW)
        q = (self.request.GET.get("q") or "").strip()
        if q:
            qs = qs.filter(Q(enrollment__student__full_name__icontains=q) | Q(content__icontains=q) | Q(created_by__staff_name__icontains=q))
        return self.apply_filters(qs).annotate(queue_priority=Case(
            When(feedback_status=FeedbackStatus.PENDING_REVIEW, then=Value(0)),
            When(feedback_status=FeedbackStatus.DRAFT, then=Value(1)),
            When(feedback_status=FeedbackStatus.REJECTED, then=Value(2)),
            default=Value(3), output_field=IntegerField(),
        )).order_by("queue_priority", "-created_at", "-feedback_id")


class FeedbackForm(BootstrapForm):
    score = forms.DecimalField(label="Điểm (thang 10)", required=False, min_value=0, max_value=10, decimal_places=1,
                               widget=forms.NumberInput(attrs={"step": "0.5", "min": 0, "max": 10}))
    content = forms.CharField(label="Nhận xét của giáo viên", widget=forms.Textarea(attrs={"rows": 5}))
    learning_progress = forms.CharField(label="Nhận xét tiến độ học tập (không bắt buộc)", required=False,
                                        widget=forms.Textarea(attrs={"rows": 2}))


class ProgressFeedbackForm(FeedbackForm):
    pronunciation_score = forms.DecimalField(label="Điểm phát âm sau học (0–10)", required=False,
        min_value=0, max_value=10, max_digits=4, decimal_places=1,
        help_text="Chỉ nhập khi đã đánh giá phát âm theo tiêu chí tương đương bài đầu vào. Không dùng điểm bài tập thay thế.",
        widget=forms.NumberInput(attrs={"step": "0.1", "min": 0, "max": 10}))


class SubmissionFeedbackForm(FeedbackForm):
    proposed_error_ids = forms.ModelMultipleChoiceField(
        label="Lỗi phát âm từ danh mục",
        queryset=PronunciationError.objects.filter(error_status="ACTIVE"),
        required=False, widget=forms.CheckboxSelectMultiple,
        help_text="Chọn các lỗi nghe được trong bài. Chỉ Giáo viên mới xác nhận vào hồ sơ phát âm.",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["proposed_error_ids"].widget.attrs.pop("class", None)

    def clean_proposed_error_ids(self):
        return list(self.cleaned_data["proposed_error_ids"].values_list("pk", flat=True))


class ErrorForm(BootstrapForm):
    pronunciation_error = forms.ModelChoiceField(label="Lỗi trong danh mục (đang sử dụng)",
                                                 queryset=PronunciationError.objects.filter(error_status="ACTIVE"))
    note = forms.CharField(label="Ghi chú / từ phát âm sai", required=False)


@login_required
@role_required(RoleCode.ADMIN, RoleCode.TEACHER, RoleCode.TA)
def submission_review(request, pk):
    sub = get_object_or_404(Submission.objects.select_related("recipient__assignment__class_obj",
                                                              "recipient__assignment__session",
                                                              "recipient__assignment__lesson",
                                                              "recipient__enrollment__student"), pk=pk)
    cls = sub.recipient.assignment.class_obj
    staff = get_staff(request.user)
    if not has_role(request.user, RoleCode.ADMIN) and not is_class_staff(staff, cls):
        raise PermissionDenied("Bạn không được phân công vào lớp này.")
    is_teacher = is_class_staff(staff, cls, "TEACHER")
    fb_form = SubmissionFeedbackForm(request.POST if "save_feedback" in request.POST else None, prefix="fb")
    if not is_teacher:
        fb_form.fields["content"].label = "Nhận xét của Trợ giảng"
        fb_form.fields["score"].label = "Điểm đề xuất (thang 10)"
    if sub.recipient.assignment.assignment_type == "FINAL":
        fb_form.fields["score"].required = True
    err_form = ErrorForm(request.POST if "add_error" in request.POST else None, prefix="er")
    if request.method == "POST":
        try:
            if "save_feedback" in request.POST and fb_form.is_valid():
                action = request.POST["save_feedback"]
                if action not in ("draft", "review", "approve"):
                    raise ValidationError("Thao tác không hợp lệ.")
                if action == "approve" and not is_teacher:
                    raise PermissionDenied("Chỉ Giáo viên phụ trách được duyệt.")
                if sub.feedbacks.filter(feedback_status=FeedbackStatus.PENDING_REVIEW).exists():
                    raise ValidationError("Bài nộp đang có Feedback chờ duyệt. Mở Feedback đó để xử lý.")
                fb = sub.feedbacks.filter(created_by=staff, feedback_status__in=(FeedbackStatus.DRAFT, FeedbackStatus.REJECTED)).order_by("-pk").first()
                if fb:
                    fb = services.update_feedback(feedback=fb, performed_by=request.user, **fb_form.cleaned_data)
                    if action == "review":
                        services.submit_for_review(feedback=fb, performed_by=request.user)
                else:
                    fb = services.create_feedback(enrollment=sub.recipient.enrollment, submission=sub, performed_by=request.user,
                                                  submit_for_review=(action == "review"), **fb_form.cleaned_data)
                if action == "approve":
                    services.approve_feedback(feedback=fb, performed_by=request.user)
                    messages.success(request, "Đã duyệt và công bố feedback cho học viên.")
                else:
                    messages.success(request, "Đã lưu feedback." if action == "draft" else "Đã gửi feedback chờ giáo viên duyệt.")
                return redirect("feedback:submission_review", pk=pk)
            if "add_error" in request.POST and err_form.is_valid():
                record_student_error(student=sub.student, source_submission=sub, performed_by=request.user, **err_form.cleaned_data)
                messages.success(request, "Đã ghi nhận lỗi phát âm vào hồ sơ phát âm của học viên.")
                return redirect("feedback:submission_review", pk=pk)
            if "progress_error" in request.POST:
                # GV nghe bài nộp này và kết luận học viên đã tiến bộ ở một lỗi đang theo dõi.
                err = get_object_or_404(StudentPronunciationError, pk=request.POST.get("error_id"),
                                        pronunciation_profile__student=sub.student)
                new_status = request.POST.get("new_status")
                change_error_status(student_error=err, new_status=new_status, performed_by=request.user,
                                    note=(request.POST.get("note") or "").strip() or None, evidence_submission=sub)
                messages.success(request, f"Đã chuyển lỗi {err.pronunciation_error.error_code} sang "
                                          f"“{ImprovementStatus(new_status).label}”, căn cứ bài nộp này.")
                return redirect("feedback:submission_review", pk=pk)
        except (ValidationError, PermissionDenied) as exc:
            if "progress_error" in request.POST:
                messages.error(request, " ".join(getattr(exc, "messages", [str(exc)])))
                return redirect("feedback:submission_review", pk=pk)
            apply_errors(fb_form if "save_feedback" in request.POST else err_form, exc)
    if not fb_form.is_bound:
        draft = sub.feedbacks.filter(created_by=staff, feedback_status__in=(FeedbackStatus.DRAFT, FeedbackStatus.REJECTED)).order_by("-pk").first()
        if draft:
            fb_form.initial.update(content=draft.content, score=draft.score, learning_progress=draft.learning_progress,
                                   proposed_error_ids=draft.proposed_error_ids)
    from apps.learning.services import submission_state
    approved = sub.feedbacks.filter(feedback_status=FeedbackStatus.APPROVED).order_by("-reviewed_at").first()
    return render(request, "feedback/submission_review.html", {
        "sub": sub, "a": sub.recipient.assignment,
        "state": submission_state(sub.recipient.assignment, sub, approved), "history": sub.recipient.submissions.order_by("submitted_at"),
        "feedbacks": sub.feedbacks.select_related("created_by", "reviewed_by"),
        "fb_form": fb_form, "err_form": err_form, "is_teacher": is_teacher,
        "student_errors": getattr(sub.student, "pronunciation_profile", None) and sub.student.pronunciation_profile.errors
            .select_related("pronunciation_error").order_by("current_status", "-identified_at"),
    })


@login_required
@role_required(RoleCode.TEACHER, RoleCode.TA)
def progress_feedback_create(request, enrollment_id):
    """Feedback tổng quan quá trình học (submission_id = NULL)."""
    e = get_object_or_404(Enrollment.objects.select_related("student", "class_obj"), pk=enrollment_id)
    if not e.class_obj_id or not is_class_staff(get_staff(request.user), e.class_obj):
        raise PermissionDenied("Bạn không được phân công vào lớp của học viên này.")
    form = ProgressFeedbackForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            fb = services.create_feedback(enrollment=e, performed_by=request.user,
                                          submit_for_review=request.POST.get("action") == "review", **form.cleaned_data)
        except (ValidationError, PermissionDenied) as exc:
            apply_errors(form, exc)
        else:
            messages.success(request, "Đã lưu nhận xét tổng quan.")
            return redirect("feedback:feedback_detail", pk=fb.pk)
    return render(request, "core/model_form.html", {"form": form, "page_title": f"Nhận xét tổng quan – {e.student.full_name}",
                                                    "subtitle": f"{e.course} · {e.class_obj or 'chưa xếp lớp'}"})


@login_required
@role_required(RoleCode.ADMIN, RoleCode.TEACHER, RoleCode.TA)
def feedback_detail(request, pk):
    fb = get_object_or_404(Feedback.objects.select_related("enrollment__student", "enrollment__class_obj",
                                                           "created_by", "reviewed_by", "submission"), pk=pk)
    staff = get_staff(request.user)
    if not has_role(request.user, RoleCode.ADMIN) and not is_class_staff(staff, fb.enrollment.class_obj):
        raise PermissionDenied("Bạn không được phân công vào lớp này.")
    is_teacher = is_class_staff(staff, fb.enrollment.class_obj, "TEACHER")
    form_class = SubmissionFeedbackForm if fb.submission_id else ProgressFeedbackForm
    form = form_class(request.POST if "update" in request.POST or "approve_review" in request.POST else None,
                      initial={"content": fb.content, "learning_progress": fb.learning_progress, "score": fb.score,
                               "pronunciation_score": fb.pronunciation_score, "proposed_error_ids": fb.proposed_error_ids})
    if fb.submission_id and fb.submission.recipient.assignment.assignment_type == "FINAL":
        form.fields["score"].required = True
    can_edit = (fb.feedback_status in (FeedbackStatus.DRAFT, FeedbackStatus.REJECTED)
                and (is_teacher or (staff is not None and fb.created_by_id == staff.pk)))
    can_approve_submission = bool(fb.submission_id and is_teacher and fb.feedback_status in
                                  (FeedbackStatus.DRAFT, FeedbackStatus.PENDING_REVIEW))
    if not is_teacher:
        form.fields["content"].label = "Nhận xét của Trợ giảng"
        form.fields["score"].label = "Điểm đề xuất (thang 10)"
    if request.method == "POST":
        if "approve_review" in request.POST:
            if not can_approve_submission:
                raise PermissionDenied("Bạn không được duyệt phản hồi này.")
            if form.is_valid():
                try:
                    services.approve_feedback(feedback=fb, performed_by=request.user, **form.cleaned_data)
                    messages.success(request, "Đã duyệt Feedback và cập nhật lỗi phát âm được xác nhận.")
                    return redirect("feedback:feedback_detail", pk=pk)
                except (ValidationError, PermissionDenied) as exc:
                    apply_errors(form, exc)
        elif "update" in request.POST and form.is_valid():
            try:
                services.update_feedback(feedback=fb, performed_by=request.user, **form.cleaned_data)
                messages.success(request, "Đã cập nhật bản nháp.")
                return redirect("feedback:feedback_detail", pk=pk)
            except (ValidationError, PermissionDenied) as exc:
                apply_errors(form, exc)
        elif "update" not in request.POST:
            if "submit_review" in request.POST:
                run_action(request, services.submit_for_review, "Đã gửi duyệt.", feedback=fb, performed_by=request.user)
            elif "approve" in request.POST:
                run_action(request, services.approve_feedback, "Đã duyệt – học viên có thể xem.", feedback=fb, performed_by=request.user)
            elif "reject" in request.POST:
                run_action(request, services.reject_feedback, "Đã từ chối duyệt.", feedback=fb, performed_by=request.user)
            return redirect("feedback:feedback_detail", pk=pk)
    return render(request, "feedback/feedback_detail.html", {"fb": fb, "form": form, "is_teacher": is_teacher,
                  "editable": can_edit, "can_approve_submission": can_approve_submission,
                  "proposed_errors": PronunciationError.objects.filter(pk__in=fb.proposed_error_ids),
                  "confirmed_errors": PronunciationError.objects.filter(pk__in=fb.confirmed_error_ids)})
