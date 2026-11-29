"""D4 – Bài tập & bài nộp (giao diện nhân sự). Học viên nộp bài tại Cổng học viên (apps.portal)."""
from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from apps.core.crud import BootstrapModelForm, ModelFormView, run_action
from apps.core.rbac import RoleCode, get_staff, has_role, role_required
from apps.core.services import is_class_staff
from apps.core.views import SkeletonListView
from apps.training.models import Class, Lesson

from . import services
from .models import Assignment, AssignmentStatus


class AssignmentListView(SkeletonListView):
    allowed_roles = (RoleCode.ADMIN, RoleCode.TEACHER, RoleCode.TA)
    page_title = "Bài tập & bài nộp"
    page_eyebrow = "Học tập"
    page_description = "Giáo viên giao bài theo buổi học; Trợ giảng theo dõi tình trạng nộp bài của lớp phụ trách."
    create_url_name = "learning:assignment_create"
    create_allowed_roles = (RoleCode.TEACHER,)
    detail_url_name = "learning:assignment_detail"
    columns = [("Mã", "assignment_id"), ("Bài tập", "title"), ("Lớp", "class_obj.class_name"), ("Buổi", "session.session_number"),
               ("Bài học", "lesson.title"), ("Giao lúc", "assigned_at"), ("Hạn nộp", "due_at"),
               ("Đã nộp", "progress_label"), ("Trạng thái", "get_assignment_status_display")]
    filters = [("assignment_status", "Trạng thái", AssignmentStatus.choices)]

    def get_queryset(self):
        qs = services.assignments_for_staff(self.request.user).select_related("lesson", "session").annotate(
            n_rec=Count("recipients", filter=Q(recipients__recipient_status="ASSIGNED"), distinct=True),
            n_sub=Count("recipients", filter=Q(recipients__submissions__is_final=True), distinct=True))
        q = (self.request.GET.get("q") or "").strip()
        if q:
            qs = qs.filter(Q(title__icontains=q) | Q(class_obj__class_name__icontains=q))
        return self.apply_filters(qs).order_by("-assigned_at", "-pk")


Assignment.progress_label = property(lambda self: f"{getattr(self, 'n_sub', 0)}/{getattr(self, 'n_rec', 0)}")


class AssignmentForm(BootstrapModelForm):
    class Meta:
        model = Assignment
        fields = ("class_obj", "session", "lesson", "title", "description", "instructions", "expected_output",
                  "grading_criteria", "attachment_url", "due_at", "allow_resubmission", "max_attempts")
        widgets = {"due_at": forms.DateTimeInput,
                   "description": forms.Textarea(attrs={"rows": 2}),
                   "instructions": forms.Textarea(attrs={"rows": 5}),
                   "expected_output": forms.Textarea(attrs={"rows": 2}),
                   "grading_criteria": forms.Textarea(attrs={"rows": 3})}
        help_texts = {
            "lesson": "Gắn bài tập với bài học cụ thể trong chương trình của khóa học.",
            "description": "Tóm tắt ngắn học viên cần thực hiện.",
            "instructions": "Nêu từng bước, yêu cầu kỹ thuật hoặc nội dung cần lưu ý.",
            "expected_output": "Nêu rõ học viên phải nộp gì: file ghi âm, video, đoạn văn hoặc đường dẫn.",
            "grading_criteria": "Nêu tiêu chí giáo viên dùng để nhận xét/chấm bài.",
            "attachment_url": "Đường dẫn tài liệu mẫu hoặc tài liệu hướng dẫn; không tải file trực tiếp lên CRM.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["session"].required = False
        self.fields["lesson"].required = True
        self.fields["lesson"].queryset = Lesson.objects.none()
        self.fields["lesson"].label_from_instance = lambda lesson: (
            f"{lesson.course.course_name} – Bài {lesson.lesson_number}: {lesson.title}"
        )

    def clean(self):
        cleaned = super().clean()
        class_obj, lesson = cleaned.get("class_obj"), cleaned.get("lesson")
        if not lesson and not self.errors.get("lesson"):
            self.add_error("lesson", "Vui lòng chọn bài học cụ thể mà bài tập này thuộc về.")
        elif class_obj and lesson.course_id != class_obj.course_id:
            self.add_error("lesson", "Bài học phải thuộc khóa học của lớp được chọn.")
        session = cleaned.get("session")
        if session and class_obj and session.class_obj_id != class_obj.pk:
            self.add_error("session", "Buổi học phải thuộc đúng lớp được chọn.")
        return cleaned


class AssignmentFormView(ModelFormView):
    model = Assignment
    form_class = AssignmentForm
    allowed_roles = (RoleCode.TEACHER,)
    title = "Bài tập"
    subtitle = "Lưu ở trạng thái Nháp; bấm 'Giao bài' trong trang chi tiết để giao cho học viên đang theo học."

    template_name = "learning/assignment_form.html"

    def get_object(self):
        obj = super().get_object()
        if obj is not None and not is_class_staff(get_staff(self.request.user), obj.class_obj, "TEACHER"):
            raise PermissionDenied("Bạn không được phân công giảng dạy lớp của bài tập này.")
        return obj

    def customize_form(self, form):
        staff = get_staff(self.request.user)
        teacher_classes = Class.objects.filter(
            staff_assignments__staff=staff, staff_assignments__assignment_role="TEACHER",
            staff_assignments__assignment_status="ACTIVE").exclude(class_status__in=["COMPLETED", "CANCELLED"]).distinct()
        form.fields["class_obj"].queryset = teacher_classes
        lesson_filter = Q(course_id__in=teacher_classes.values("course_id"), lesson_status="ACTIVE")
        if self.object and self.object.lesson_id:
            lesson_filter |= Q(pk=self.object.lesson_id, course_id__in=teacher_classes.values("course_id"))
        selected_class_id = (self.request.POST.get("class_obj") or
                             (self.object.class_obj_id if self.object else ""))
        selected_class = teacher_classes.filter(pk=selected_class_id).first() if selected_class_id else None
        if selected_class:
            lesson_filter = Q(course=selected_class.course, lesson_status="ACTIVE")
            if self.object and self.object.lesson_id:
                lesson_filter |= Q(pk=self.object.lesson_id, course=selected_class.course)
        form.fields["lesson"].queryset = Lesson.objects.filter(lesson_filter).select_related("course").order_by("course__course_name", "lesson_number")
        from apps.training.models import Session
        form.fields["session"].queryset = Session.objects.filter(class_obj__in=teacher_classes).exclude(
            session_status="CANCELLED").select_related("lesson").order_by("class_obj_id", "session_number")

    def get_initial(self):
        if self.object:
            return {}
        initial = {}
        if self.request.GET.get("class", "").isdigit():
            initial["class_obj"] = int(self.request.GET["class"])
        if self.request.GET.get("session", "").isdigit():
            from apps.training.models import Session
            se = Session.objects.filter(pk=self.request.GET["session"]).first()
            if se:
                initial.update(session=se.pk, class_obj=se.class_obj_id)
                if se.lesson_id:
                    initial["lesson"] = se.lesson_id
        return initial

    def save_object(self, obj, form):
        return services.save_assignment(assignment=obj, performed_by=self.request.user)

    def context(self, form):
        ctx = super().context(form)
        ctx["lesson_options"] = form.fields["lesson"].queryset.select_related("course")
        ctx["session_options"] = form.fields["session"].queryset
        return ctx

    def get_success_url(self, obj):
        return reverse("learning:assignment_detail", args=[obj.pk])


@login_required
@role_required(RoleCode.ADMIN, RoleCode.TEACHER, RoleCode.TA)
def assignment_detail(request, pk):
    a = get_object_or_404(Assignment.objects.select_related("class_obj", "created_by", "lesson", "lesson__course", "session"), pk=pk)
    staff = get_staff(request.user)
    if not has_role(request.user, RoleCode.ADMIN) and not is_class_staff(staff, a.class_obj):
        raise PermissionDenied("Bạn không được phân công vào lớp này.")
    is_teacher = is_class_staff(staff, a.class_obj, "TEACHER")
    if request.method == "POST" and is_teacher:
        if "publish" in request.POST:
            run_action(request, services.publish_assignment, "Đã giao bài cho học viên đang theo học.", assignment=a, performed_by=request.user)
        elif "sync" in request.POST:
            run_action(request, services.sync_recipients, "Đã bổ sung người nhận.", assignment=a, performed_by=request.user)
        elif "link_lesson" in request.POST:
            lesson = get_object_or_404(Lesson, pk=request.POST.get("lesson_id"),
                                       course_id=a.class_obj.course_id, lesson_status="ACTIVE")
            run_action(request, services.attach_lesson_to_legacy_assignment,
                       "Đã gắn bài tập với bài học cụ thể.", assignment=a, lesson=lesson,
                       performed_by=request.user)
            a.refresh_from_db()
        elif request.POST.get("set_status"):
            run_action(request, services.set_assignment_status, "Đã cập nhật trạng thái bài tập.", assignment=a,
                       new_status=request.POST["set_status"], performed_by=request.user)
        return redirect("learning:assignment_detail", pk=pk)
    recipients = a.recipients.select_related("enrollment__student").prefetch_related("submissions")
    rows = []
    for r in recipients:
        subs = sorted(r.submissions.all(), key=lambda s: s.submitted_at)
        final = next((s for s in subs if s.is_final), None)
        rows.append({"r": r, "count": len(subs), "final": final})
    assigned_rows = [row for row in rows if row["r"].recipient_status == "ASSIGNED"]
    submitted_count = sum(1 for row in assigned_rows if row["final"] is not None)
    pending_count = len(assigned_rows) - submitted_count
    return render(request, "learning/assignment_detail.html", {
        "a": a, "rows": rows, "is_teacher": is_teacher,
        "submitted_count": submitted_count, "pending_count": pending_count,
        "available_lessons": Lesson.objects.filter(course_id=a.class_obj.course_id, lesson_status="ACTIVE").order_by("lesson_number"),
    })
