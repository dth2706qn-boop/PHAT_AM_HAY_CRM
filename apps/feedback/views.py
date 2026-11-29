"""D5 – Hàng chờ chấm bài, soạn/duyệt Feedback (DFD 3.3, 3.4)."""
from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q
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
    allowed_roles = (RoleCode.ADMIN, RoleCode.TEACHER, RoleCode.TA)
    page_title = "Chấm bài & nhận xét"
    page_eyebrow = "Học tập"
    page_description = "Bài nộp lần cuối đang chờ chấm của các lớp được phân công."
    detail_url_name = "feedback:submission_review"
    detail_label = "Chấm bài"
    columns = [("Mã", "submission_id"), ("Học viên", "recipient.enrollment.student.full_name"), ("Bài tập", "recipient.assignment.title"),
               ("Lớp", "recipient.assignment.class_obj.class_name"), ("Hạn nộp", "recipient.assignment.due_at"),
               ("Nộp lúc", "submitted_at"), ("Đúng hạn", "timing_label"), ("Trạng thái", "get_submission_status_display")]
    filters = [("submission_status", "Trạng thái", [c for c in SubmissionStatus.choices if c[0] != "CANCELLED"])]
    extra_links = [("feedback:pending_list", "Feedback chờ duyệt", ())]

    def get_queryset(self):
        qs = Submission.objects.filter(is_final=True).select_related(
            "recipient__assignment__class_obj", "recipient__enrollment__student")
        qs = qs.filter(_staff_class_filter(self.request.user, "recipient__assignment__class_obj")).distinct()
        if not self.request.GET.get("submission_status"):
            qs = qs.filter(submission_status__in=Submission.PENDING_REVIEW_STATUSES)
        q = (self.request.GET.get("q") or "").strip()
        if q:
            qs = qs.filter(Q(recipient__enrollment__student__full_name__icontains=q) | Q(recipient__assignment__title__icontains=q))
        return self.apply_filters(qs)


class PendingFeedbackView(SkeletonListView):
    allowed_roles = (RoleCode.ADMIN, RoleCode.TEACHER, RoleCode.TA)
    page_title = "Nhận xét chờ duyệt / bản nháp"
    page_eyebrow = "Học tập"
    page_description = "Trợ giảng soạn nháp và gửi duyệt; Giáo viên phụ trách duyệt trước khi học viên nhìn thấy."
    default_sort = "feedback_id"
    detail_url_name = "feedback:feedback_detail"
    columns = [("Mã", "feedback_id"), ("Học viên", "enrollment.student.full_name"), ("Loại", "get_feedback_type_display"),
               ("Người soạn", "created_by.staff_name"), ("Trạng thái", "get_feedback_status_display"), ("Tạo lúc", "created_at")]
    filters = [("feedback_status", "Trạng thái", FeedbackStatus.choices)]

    def get_queryset(self):
        qs = Feedback.objects.select_related("enrollment__student", "created_by")
        qs = qs.filter(_staff_class_filter(self.request.user, "enrollment__class_obj")).distinct()
        if not self.request.GET.get("feedback_status"):
            qs = qs.exclude(feedback_status=FeedbackStatus.APPROVED)
        return self.apply_filters(qs)


class FeedbackForm(BootstrapForm):
    score = forms.DecimalField(label="Điểm (thang 10)", required=False, min_value=0, max_value=10, decimal_places=1,
                               widget=forms.NumberInput(attrs={"step": "0.5", "min": 0, "max": 10}))
    content = forms.CharField(label="Nhận xét của giáo viên", widget=forms.Textarea(attrs={"rows": 5}))
    learning_progress = forms.CharField(label="Nhận xét tiến độ học tập (không bắt buộc)", required=False,
                                        widget=forms.Textarea(attrs={"rows": 2}))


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
    fb_form = FeedbackForm(request.POST if "save_feedback" in request.POST else None, prefix="fb")
    err_form = ErrorForm(request.POST if "add_error" in request.POST else None, prefix="er")
    if request.method == "POST":
        try:
            if "save_feedback" in request.POST and fb_form.is_valid():
                action = request.POST["save_feedback"]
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
    form = FeedbackForm(request.POST or None)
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
    form = FeedbackForm(request.POST if "update" in request.POST else None,
                        initial={"content": fb.content, "learning_progress": fb.learning_progress, "score": fb.score})
    if request.method == "POST":
        if "update" in request.POST and form.is_valid():
            try:
                services.update_feedback(feedback=fb, performed_by=request.user, **form.cleaned_data)
                messages.success(request, "Đã cập nhật bản nháp.")
                return redirect("feedback:feedback_detail", pk=pk)
            except (ValidationError, PermissionDenied) as exc:
                apply_errors(form, exc)
        else:
            if "submit_review" in request.POST:
                run_action(request, services.submit_for_review, "Đã gửi duyệt.", feedback=fb, performed_by=request.user)
            elif "approve" in request.POST:
                run_action(request, services.approve_feedback, "Đã duyệt – học viên có thể xem.", feedback=fb, performed_by=request.user)
            elif "reject" in request.POST:
                run_action(request, services.reject_feedback, "Đã từ chối duyệt.", feedback=fb, performed_by=request.user)
            return redirect("feedback:feedback_detail", pk=pk)
    return render(request, "feedback/feedback_detail.html", {"fb": fb, "form": form, "is_teacher": is_teacher,
                  "editable": fb.feedback_status in ("DRAFT", "REJECTED")})
