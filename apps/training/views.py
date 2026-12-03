"""D3 – Khóa học, lớp học, đăng ký & danh sách chờ, phân công, buổi học, điểm danh."""
from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from apps.accounts.models import Staff
from apps.core.crud import BootstrapForm, BootstrapModelForm, ModelFormView, apply_errors, run_action
from apps.core.rbac import RoleCode, get_staff, has_role, role_required
from apps.core.services import is_class_staff
from apps.core.views import SkeletonListView

from . import services
from .models import (WEEKDAY_CHOICES, AssignmentRole, Attendance, AttendanceStatus, Class, ClassStatus, Course,
                     CourseCategory, CourseStatus, Enrollment, EnrollmentStatus, PaymentStatus, Session, Lesson, LessonStatus)

from django.views.generic import DetailView
from apps.core.rbac import RoleRequiredMixin
# ---------------------------------------------------------------------------
# Khóa học
# ---------------------------------------------------------------------------

class CourseListView(SkeletonListView):
    # Quản lý, CSKH, Giáo viên và Trợ giảng được xem danh mục khóa học.
    allowed_roles = (
        RoleCode.ADMIN,
        RoleCode.CSKH,
        RoleCode.TEACHER,
        RoleCode.TA,
    )

    page_title = "Danh mục khóa học"
    page_eyebrow = "Đào tạo"
    page_description = "Lộ trình khóa học của Phát Âm Hay: mô tả, đối tượng, trình độ, thời lượng và học phí."
    template_name = "training/course_list.html"
    paginate_by = 12
    default_sort = "course_id"

    # Chỉ Quản lý được thêm khóa học.
    create_url_name = "training:course_create"
    create_allowed_roles = (RoleCode.ADMIN,)

    # Tất cả vai trò được phép truy cập đều có liên kết xem chi tiết.
    detail_url_name = "training:course_detail"
    detail_label = "Xem chi tiết"

    columns = [
        ("Mã", "course_id"),
        ("Tên khóa học", "course_name"),
        ("Nhóm", "get_category_display"),
        ("Trình độ", "level"),
        ("Số buổi", "duration"),
        ("Học phí", "tuition_fee"),
        ("Trạng thái", "get_course_status_display"),
    ]
    sortable = {"course_name": "course_name"}

    filters = [
        ("course_status", "Trạng thái", CourseStatus.choices),
        ("category", "Nhóm khóa học", CourseCategory.choices),
    ]

    def get_queryset(self):
        qs = Course.objects.all()
        q = (self.request.GET.get("q") or "").strip()

        return self.apply_filters(
            qs.filter(
                Q(course_name__icontains=q) |
                Q(level__icontains=q)
            ) if q else qs
        )


class CourseDetailView(RoleRequiredMixin, DetailView):
    model = Course
    template_name = "training/course_detail.html"
    context_object_name = "course"
    allowed_roles = (
        RoleCode.ADMIN,
        RoleCode.CSKH,
        RoleCode.TEACHER,
        RoleCode.TA,
    )

    def get_queryset(self):
        return Course.objects.prefetch_related("classes", "lessons")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # GV/TA chỉ thấy lớp mình được phân công (ACTIVE); Quản lý/CSKH thấy tất cả.
        visible = services.classes_for_user(self.request.user).filter(course=self.object)
        context["classes"] = Class.objects.filter(pk__in=visible.values("pk")).annotate(
            enrollment_count=Count("enrollments", filter=Q(
                enrollments__enrollment_status__in=["WAITLISTED", "ACTIVE"]
            ), distinct=True)
        ).order_by("-start_date", "class_name")
        context["own_classes_only"] = not has_role(self.request.user, RoleCode.ADMIN, RoleCode.CSKH)
        if context["own_classes_only"]:
            context["enrollment_count"] = self.object.enrollments.filter(class_obj__in=visible.values("pk")).count()
        else:
            context["enrollment_count"] = self.object.enrollments.count()
        context["lessons"] = self.object.lessons.all()
        context["lesson_count"] = self.object.lessons.count()
        context["program_issue"] = any(lesson is None or not (lesson.content or "").strip()
                                       for lesson in services.course_program(self.object))
        return context


class LessonForm(BootstrapModelForm):
    class Meta:
        model = Lesson
        fields = ("lesson_number", "title", "objectives", "content", "preparation",
                  "material_url", "estimated_minutes", "lesson_status")
        widgets = {"objectives": forms.Textarea(attrs={"rows": 2}),
                   "content": forms.Textarea(attrs={"rows": 5}),
                   "preparation": forms.Textarea(attrs={"rows": 2})}


class LessonFormView(ModelFormView):
    model = Lesson
    template_name = "training/lesson_form.html"
    form_class = LessonForm
    allowed_roles = (RoleCode.ADMIN,)
    title = "Thông tin bài học trong chương trình khóa học"
    subtitle = "Bài học thuộc chương trình chuẩn của khóa học; buổi học thực tế sẽ chọn bài học tương ứng."

    def dispatch(self, request, *args, **kwargs):
        self.course_obj = get_object_or_404(Course, pk=kwargs["course_id"]) if "course_id" in kwargs else None
        return super().dispatch(request, *args, **kwargs)

    def get_object(self):
        obj = super().get_object()
        if obj is not None:
            self.course_obj = obj.course
        return obj

    def get_initial(self):
        if self.object:
            return {}
        last_number = self.course_obj.lessons.order_by("-lesson_number").values_list("lesson_number", flat=True).first() or 0
        return {"lesson_number": last_number + 1}

    def save_object(self, obj, form):
        obj.course = self.course_obj
        obj.full_clean()
        obj.save()
        linked = services.link_lesson_to_sessions(obj)
        if linked:
            messages.info(self.request, f"Đã gắn bài học vào {linked} buổi {obj.lesson_number} chưa diễn ra của các lớp thuộc khóa.")
        return obj

    def context(self, form):
        ctx = super().context(form)
        ctx["course_obj"] = self.course_obj
        ctx["is_edit"] = bool(self.object)
        return ctx

    def get_success_url(self, obj):
        return reverse("training:lesson_detail", args=[obj.pk])


@login_required
@role_required(RoleCode.ADMIN, RoleCode.CSKH, RoleCode.TEACHER, RoleCode.TA)
def lesson_detail(request, pk):
    lesson = get_object_or_404(Lesson.objects.select_related("course"), pk=pk)
    sessions = lesson.sessions.select_related("class_obj").order_by("session_date", "start_time")
    assignments = lesson.assignments.select_related("class_obj").order_by("-created_at")
    return render(request, "training/lesson_detail.html", {
        "lesson": lesson, "sessions": sessions, "assignments": assignments,
        "is_admin_role": has_role(request.user, RoleCode.ADMIN),
    })


MAX_PROGRAM_SESSIONS = 300


class CourseForm(BootstrapModelForm):
    class Meta:
        model = Course
        fields = ("course_name", "category", "level", "duration", "tuition_fee", "description", "course_status")
        widgets = {"duration": forms.NumberInput(attrs={"min": 1, "max": MAX_PROGRAM_SESSIONS})}

    def clean_duration(self):
        n = self.cleaned_data["duration"]
        if not 1 <= n <= MAX_PROGRAM_SESSIONS:
            raise forms.ValidationError(f"Nhập số buổi từ 1 đến {MAX_PROGRAM_SESSIONS}.")
        if self.instance.pk and n < self.instance.duration:
            if self.instance.classes.exists() or self.instance.lessons.filter(lesson_number__gt=n).exists():
                raise forms.ValidationError("Không thể giảm số buổi khi đã có lớp hoặc bài học nằm ngoài thời lượng mới.")
        return n

    def program_rows(self):
        old = {x.lesson_number: x for x in self.instance.lessons.all()} if self.instance.pk else {}
        try:
            n = int(self.data.get("duration", 0)) if self.is_bound else (self.instance.duration or 0)
        except (ValueError, TypeError):
            n = 0
        rows = []
        for i in range(1, min(max(n, 0), MAX_PROGRAM_SESSIONS) + 1):
            lesson = old.get(i)
            rows.append({"number": i,
                         "title": self.data.get(f"lesson_title_{i}", lesson.title if lesson else "") if self.is_bound else (lesson.title if lesson else ""),
                         "content": self.data.get(f"lesson_content_{i}", (lesson.content or "") if lesson else "") if self.is_bound else ((lesson.content or "") if lesson else "")})
        return rows

    def clean(self):
        data = super().clean()
        if "duration" not in data:
            return data
        rows = self.program_rows()
        too_long = [str(r["number"]) for r in rows if len(r["title"].strip()) > 200]
        if too_long:
            self.add_error(None, "Tên bài học tối đa 200 ký tự tại buổi: " + ", ".join(too_long) + ".")
        return data


class CourseFormView(ModelFormView):
    model = Course
    form_class = CourseForm
    template_name = "training/course_form.html"
    allowed_roles = (RoleCode.ADMIN,)
    title = "Thông tin khóa học"
    subtitle = "Thiết lập thông tin khóa học; chương trình từng buổi có thể bổ sung dần."

    def context(self, form):
        ctx = super().context(form)
        ctx.update(program_rows=form.program_rows(), max_program_sessions=MAX_PROGRAM_SESSIONS)
        return ctx

    @transaction.atomic
    def save_object(self, obj, form):
        obj.full_clean()
        obj.save()
        existing = {lesson.lesson_number: lesson for lesson in obj.lessons.all()}
        for row in form.program_rows():
            number = row["number"]
            title, content = row["title"].strip(), row["content"].strip()
            lesson = existing.get(number)
            if lesson is None and not (title or content):
                continue  # Buổi chưa thiết lập: không tạo bài học rỗng.
            if lesson is None:
                lesson = Lesson(course=obj, lesson_number=number)
            lesson.title = title or lesson.title or f"Buổi {number}"
            lesson.content = content
            lesson.save()
            services.link_lesson_to_sessions(lesson)
        return obj

    def get_success_url(self, obj):
        return reverse("training:course_detail", args=[obj.pk])


# ---------------------------------------------------------------------------
# Lớp học
# ---------------------------------------------------------------------------
class ClassListView(SkeletonListView):
    allowed_roles = RoleCode.STAFF
    page_title = "Đào tạo – Lớp học & lịch học"
    page_eyebrow = "Đào tạo"
    page_description = "Tổng quan khóa học, lớp, buổi học và đăng ký; danh sách lớp theo phạm vi phụ trách."
    template_name = "training/class_list.html"
    default_sort = "class_id"
    create_url_name = "training:class_create"
    create_allowed_roles = (RoleCode.ADMIN,)
    detail_url_name = "training:class_detail"
    detail_label = "Chi tiết lớp"
    columns = [("Mã", "class_id"), ("Lớp", "class_name"), ("Khóa học", "course.course_name"), ("Bắt đầu", "start_date"),
               ("Kết thúc", "end_date"), ("Sĩ số", "headcount_label"), ("Trạng thái", "get_class_status_display")]
    sortable = {"headcount_label": "n"}
    filters = [("class_status", "Trạng thái", ClassStatus.choices)]

    def get_queryset(self):
        qs = services.classes_for_user(self.request.user).annotate(
            n=Count("enrollments", filter=Q(enrollments__enrollment_status__in=["WAITLISTED", "ACTIVE"])))
        q = (self.request.GET.get("q") or "").strip()
        if q:
            qs = qs.filter(Q(class_name__icontains=q) | Q(course__course_name__icontains=q))
        return self.apply_filters(qs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["overview"] = services.training_overview(self.request.user)
        return ctx


Class.headcount_label = property(lambda self: f"{getattr(self, 'n', self.headcount)}/{self.max_capacity} (tối thiểu {self.min_capacity})")


class ClassForm(BootstrapModelForm):
    """Tạo lớp: chọn khóa học + ngày bắt đầu + thứ học + giờ học → hệ thống tự sinh toàn bộ buổi học."""

    schedule_days = forms.MultipleChoiceField(
        label="Thứ học cố định trong tuần", choices=WEEKDAY_CHOICES, widget=forms.CheckboxSelectMultiple,
        help_text="Chọn bất kỳ tổ hợp thứ nào, ví dụ Thứ 2-4-6 hoặc Thứ 3-5-7.")

    teacher = forms.ModelChoiceField(label="Giáo viên phụ trách", queryset=Staff.objects.none(), required=False)
    assistant = forms.ModelChoiceField(label="Trợ giảng phụ trách", queryset=Staff.objects.none(), required=False)

    class Meta:
        model = Class
        fields = ("course", "class_name", "start_date", "schedule_days", "class_start_time", "class_end_time",
                  "meeting_link", "min_capacity", "max_capacity")
        labels = {"start_date": "Ngày bắt đầu"}
        widgets = {
            "start_date": forms.DateInput,
            "class_start_time": forms.TimeInput,
            "class_end_time": forms.TimeInput,
            "min_capacity": forms.NumberInput(attrs={"min": 5, "max": 10, "step": 1}),
            "max_capacity": forms.NumberInput(attrs={"min": 5, "max": 10, "step": 1}),
        }
        help_texts = {
            "start_date": "Nếu ngày này không trùng thứ học, buổi 1 rơi vào ngày học phù hợp kế tiếp.",
            "min_capacity": "Tối thiểu 5 học viên/lớp.",
            "max_capacity": "Tối đa 10 học viên/lớp.",
            "meeting_link": "Không bắt buộc. Áp dụng cho mọi buổi chưa có link riêng; có thể bổ sung sau khi tạo lớp.",
        }

    def clean_min_capacity(self):
        value = self.cleaned_data["min_capacity"]
        if value < 5:
            raise forms.ValidationError("Sĩ số tối thiểu của lớp không được thấp hơn 5 học viên.")
        return value

    def clean_max_capacity(self):
        value = self.cleaned_data["max_capacity"]
        if value > 10:
            raise forms.ValidationError("Sĩ số tối đa của lớp không được vượt quá 10 học viên.")
        if value < 5:
            raise forms.ValidationError("Sĩ số tối đa phải ít nhất là 5 học viên.")
        return value

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["schedule_days"].widget.attrs["class"] = "form-check-input"
        for name in ("class_start_time", "class_end_time"):
            self.fields[name].required = True
        self.fields["start_date"].required = True
        instance = self.instance
        if instance.pk:
            self.fields.pop("teacher", None)
            self.fields.pop("assistant", None)
        else:
            staff = Staff.objects.filter(staff_status="ACTIVE", user__is_active=True)
            self.fields["teacher"].queryset = staff.filter(staff_type="TEACHER", user__groups__name=RoleCode.TEACHER).distinct()
            self.fields["assistant"].queryset = staff.filter(staff_type="TEACHING_ASSISTANT", user__groups__name=RoleCode.TA).distinct()
        if instance.pk:
            self.initial["schedule_days"] = instance.schedule_day_codes
        self.has_sessions = bool(instance.pk and instance.sessions.exists())
        if self.has_sessions:
            # Lịch đã sinh: không đổi khóa học/lịch tại đây (điều chỉnh từng buổi trong chi tiết lớp).
            for name in ("course", "start_date", "schedule_days", "class_start_time", "class_end_time"):
                field = self.fields[name]
                if name in ("schedule_days", "class_start_time", "class_end_time") and not getattr(instance, name):
                    field.required = False
                    field.help_text = "Bổ sung lịch cố định cho lớp cũ; không đổi các buổi đã xếp lịch."
                else:
                    field.disabled = True
                    field.required = False
                    field.help_text = "Lớp đã có lịch buổi học – không đổi được ở đây."
            self.fields["course"].queryset = Course.objects.all()
        else:
            self.fields["course"].queryset = Course.objects.filter(course_status="ACTIVE")
        self.fields["course"].label_from_instance = lambda c: f"{c.course_name} ({c.duration} buổi)"

    def clean_schedule_days(self):
        return ",".join(sorted(set(self.cleaned_data.get("schedule_days") or []), key=int))


class ClassFormView(ModelFormView):
    model = Class
    form_class = ClassForm
    template_name = "training/class_form.html"
    allowed_roles = (RoleCode.ADMIN,)
    title = "Thông tin lớp học"
    subtitle = ("Chọn khóa học, ngày bắt đầu, thứ học và giờ học – hệ thống tự tạo toàn bộ buổi học theo đúng "
                "thứ tự chương trình khóa học. Mỗi lớp có tối thiểu 5 và tối đa 10 học viên.")

    def context(self, form):
        ctx = super().context(form)
        ctx["programs"] = {str(c.pk): {"name": c.course_name, "duration": c.duration,
            "edit_url": reverse("training:course_edit", args=[c.pk]),
            "lessons": [{"number": l.lesson_number, "title": l.title, "content": l.content or ""}
                        for l in c.lessons.all() if l.lesson_status == LessonStatus.ACTIVE and l.lesson_number <= c.duration]}
            for c in form.fields["course"].queryset.prefetch_related("lessons")}
        return ctx

    @transaction.atomic
    def save_object(self, obj, form):
        is_new = not obj.pk
        created = services.save_class(class_obj=obj, performed_by=self.request.user)
        if is_new:
            for field, role in (("teacher", AssignmentRole.TEACHER), ("assistant", AssignmentRole.TEACHING_ASSISTANT)):
                staff = form.cleaned_data.get(field)
                if staff:
                    services.assign_staff(class_obj=obj, staff=staff, assignment_role=role, performed_by=self.request.user)
        if created:
            messages.info(self.request, f"Đã tự động tạo {created} buổi học (Buổi 1 → Buổi {created}) theo lịch "
                                        f"{obj.schedule_label}, kết thúc dự kiến {obj.end_date:%d/%m/%Y}.")
            notice = services.program_notice(obj.course)
            if notice:
                messages.warning(self.request, notice)
        return obj

    def get_success_url(self, obj):
        return reverse("training:class_detail", args=[obj.pk])


class StaffAssignForm(BootstrapForm):
    staff = forms.ModelChoiceField(label="Nhân sự", queryset=Staff.objects.filter(
        staff_status="ACTIVE", user__is_active=True, staff_type__in=["TEACHER", "TEACHING_ASSISTANT"]))
    assignment_role = forms.ChoiceField(label="Vai trò trong lớp", choices=AssignmentRole.choices)


@login_required
@role_required(*RoleCode.STAFF)
def class_detail(request, pk):
    cls = get_object_or_404(Class.objects.select_related("course"), pk=pk)
    user = request.user
    staff = get_staff(user)
    # [UI-REDESIGN] Tách rõ quyền Quản lý (điều hành lớp) và CSKH (xếp lớp).
    is_mgr = has_role(user, RoleCode.ADMIN)
    is_cskh = has_role(user, RoleCode.CSKH)
    is_ta = has_role(user, RoleCode.TA)
    is_teacher = (
        has_role(user, RoleCode.TEACHER)
        and is_class_staff(staff, cls, "TEACHER")
    )

    is_assistant = (
        has_role(user, RoleCode.TA)
        and is_class_staff(staff, cls, "TEACHING_ASSISTANT")
    )

    if not (is_mgr or is_cskh or is_teacher or is_assistant):
        raise PermissionDenied("Bạn không được phân công vào lớp này.")
    can_edit_links = is_mgr or is_cskh or is_teacher or is_assistant
    staff_form = StaffAssignForm(request.POST if "assign_staff" in request.POST else None, prefix="st")
    waitlist = Enrollment.objects.filter(course=cls.course, enrollment_status=EnrollmentStatus.WAITLISTED,
                                         class_obj__isnull=True).select_related("student")
    if request.method == "POST":
        ok = None
        if "assign_staff" in request.POST and is_mgr and staff_form.is_valid():
            ok = run_action(request, services.assign_staff, "Đã phân công nhân sự.", class_obj=cls,
                            performed_by=user, **staff_form.cleaned_data)
        elif "end_staff" in request.POST and is_mgr:
            cs = get_object_or_404(cls.staff_assignments, pk=request.POST.get("class_staff_id"))
            ok = run_action(request, services.end_staff_assignment, "Đã kết thúc phân công.", class_staff=cs, performed_by=user)
        elif "place" in request.POST and is_cskh:
            e = get_object_or_404(waitlist, pk=request.POST.get("enrollment_id"))
            ok = run_action(request, services.place_in_class, "Đã xếp học viên vào lớp.", enrollment=e, class_obj=cls, performed_by=user)
        elif "unplace" in request.POST and is_cskh:
            e = get_object_or_404(cls.enrollments, pk=request.POST.get("enrollment_id"))
            ok = run_action(request, services.remove_from_class, "Đã đưa học viên về danh sách chờ.", enrollment=e, performed_by=user)
        elif "open_class" in request.POST and is_mgr:
            skipped = run_action(request, services.open_class, "Đã mở lớp; các đăng ký giữ chỗ chuyển sang Đang theo học.",
                                 class_obj=cls, performed_by=user)
            if isinstance(skipped, list) and skipped:
                messages.warning(request, "Giữ ở danh sách chờ (đang có đăng ký ACTIVE khác): " + ", ".join(e.student.full_name for e in skipped))
            ok = skipped
        elif "set_status" in request.POST and is_mgr:
            ok = run_action(request, services.change_class_status, "Đã cập nhật trạng thái lớp.", class_obj=cls,
                            new_status=request.POST.get("new_status"), performed_by=user)
        elif "fill_sessions" in request.POST and is_mgr:
            n = run_action(request, services.fill_missing_sessions, None, class_obj=cls, performed_by=user)
            if isinstance(n, int):
                messages.success(request, f"Đã bổ sung {n} buổi học; lớp có đủ {cls.course.duration} buổi theo khóa học."
                                 if n else "Lớp đã có đủ số buổi theo khóa học.")
            ok = n
        elif "set_default_link" in request.POST and can_edit_links:
            ok = run_action(request, services.set_class_meeting_link,
                            "Đã cập nhật link học chung – áp dụng cho các buổi chưa có link riêng.",
                            class_obj=cls, url=request.POST.get("meeting_link"), performed_by=user)
        elif "set_session_link" in request.POST and can_edit_links:
            se = get_object_or_404(cls.sessions, pk=request.POST.get("session_id"))
            ok = run_action(request, services.set_session_meeting_link,
                            f"Đã cập nhật link học của buổi {se.session_number}.",
                            session=se, url=request.POST.get("meeting_link"), performed_by=user)
        url = reverse("training:class_detail", args=[pk])
        return redirect(url + "#lich-hoc" if any(k in request.POST for k in ("set_session_link", "set_default_link", "fill_sessions")) else url)
    from apps.learning.models import AssignmentType, AssignmentStatus
    completed_sessions = cls.sessions.filter(session_status="COMPLETED").count()
    final_exam = cls.assignments.filter(assignment_type=AssignmentType.FINAL).exclude(assignment_status=AssignmentStatus.CANCELLED).order_by("-pk").first()
    return render(request, "training/class_detail.html", {
        "completed_sessions": completed_sessions,
        "final_exam": final_exam,
        "can_create_final_exam": is_teacher and completed_sessions >= cls.course.duration and cls.class_status in ("OPEN", "IN_PROGRESS"),
        "c": cls, "staff_rows": cls.staff_assignments.select_related("staff", "assigned_by"),
        "sessions": cls.sessions.select_related("lesson", "class_obj").annotate(n_assign=Count("assignments")).order_by("session_date", "start_time", "session_number"),
        "enrollments": cls.enrollments.exclude(enrollment_status="CANCELLED").select_related("student"),
        "waitlist": waitlist, "staff_form": staff_form, "is_mgr": is_mgr, "is_cskh": is_cskh,
        "can_schedule": (is_mgr or is_teacher) and cls.class_status not in ("COMPLETED", "CANCELLED"),
        "can_edit_links": can_edit_links,
        "missing_sessions": services.missing_session_count(cls),
        "is_class_teacher": is_teacher, "can_attend": is_assistant,
        "can_view_student": is_cskh or is_class_staff(staff, cls),
        "open_blockers": services.class_open_blockers(cls) if cls.class_status in Class.PRE_OPEN_STATUSES else [],
        "headcount": cls.headcount,
    })


# ---------------------------------------------------------------------------
# Buổi học & điểm danh
# ---------------------------------------------------------------------------
class SessionForm(BootstrapModelForm):
    class Meta:
        model = Session
        # Số buổi được hệ thống tự đánh theo ngày học (buổi hủy không tính) – xem services.renumber_sessions.
        fields = ("session_status", "session_date", "lesson", "start_time", "end_time",
                  "meeting_link", "lesson_content", "notes")
        labels = {"lesson_content": "Nội dung bài học của buổi", "lesson": "Bài học thuộc chương trình khóa học",
                  "meeting_link": "Link riêng của buổi này"}
        widgets = {"session_date": forms.DateInput, "start_time": forms.TimeInput, "end_time": forms.TimeInput,
                   "lesson_content": forms.Textarea(attrs={"rows": 4}), "notes": forms.Textarea(attrs={"rows": 2})}
        help_texts = {"meeting_link": "Để trống để dùng link học chung của lớp; nếu nhập, link riêng được ưu tiên."}


class SessionFormView(ModelFormView):
    model = Session
    form_class = SessionForm
    allowed_roles = (RoleCode.ADMIN, RoleCode.TEACHER)
    title = "Buổi học"

    def dispatch(self, request, *args, **kwargs):
        if "class_id" in kwargs:
            self.class_obj = get_object_or_404(Class, pk=kwargs["class_id"])
        return super().dispatch(request, *args, **kwargs)

    def get_object(self):
        obj = super().get_object()
        if obj is not None:
            self.class_obj = obj.class_obj
        user = self.request.user
        if not has_role(user, RoleCode.ADMIN) and not is_class_staff(get_staff(user), self.class_obj, "TEACHER"):
            raise PermissionDenied("Giáo viên chỉ quản lý buổi học của lớp được phân công.")
        return obj

    def context(self, form):
        ctx = super().context(form)
        ctx["page_title"] = f"{'Cập nhật' if self.object else 'Thêm'} buổi học – {self.class_obj.class_name}"
        ctx["subtitle"] = f"{self.class_obj.course.course_name} · {self.class_obj.start_date or '?'} → {self.class_obj.end_date or '?'}"
        ctx["back_url"] = reverse("training:class_detail", args=[self.class_obj.pk])
        return ctx

    def customize_form(self, form):
        lesson_filter = Q(course=self.class_obj.course, lesson_status=LessonStatus.ACTIVE)
        if self.object and self.object.lesson_id:
            # Giữ lựa chọn cũ nếu Lesson đã ngừng sử dụng; không cho chọn Lesson inactive mới.
            lesson_filter |= Q(pk=self.object.lesson_id, course=self.class_obj.course)
        form.fields["lesson"].queryset = Lesson.objects.filter(lesson_filter).order_by("lesson_number")
        form.fields["lesson"].required = False
        form.fields["lesson"].help_text = "Chọn bài học trong chương trình khóa; có thể để trống nếu buổi này chưa gắn bài cụ thể."
        form.fields["session_status"].help_text = ("Số buổi tự đánh theo ngày học. Buổi chuyển sang “Đã hủy” không được tính: "
                                                   "buổi học kế tiếp sẽ nhận số của buổi bị hủy.")

    def save_object(self, obj, form):
        obj.class_obj = self.class_obj
        return services.save_session(session=obj, performed_by=self.request.user)

    def get_success_url(self, obj):
        return reverse("training:class_detail", args=[obj.class_obj_id])


@login_required
@role_required(RoleCode.TA)  # [UI-REDESIGN] DFD giao Trợ giảng phụ trách điểm danh.
def attendance_view(request, session_id):
    session = get_object_or_404(Session.objects.select_related("class_obj"), pk=session_id)
    staff = get_staff(request.user)
    if not is_class_staff(staff, session.class_obj, "TEACHING_ASSISTANT"):
        raise PermissionDenied("Bạn không được phân công Trợ giảng vào lớp này.")
    enrollments = session.class_obj.enrollments.filter(enrollment_status__in=["ACTIVE", "COMPLETED"]).select_related("student")
    if request.method == "POST":
        errors = 0
        for e in enrollments:
            status = request.POST.get(f"status_{e.pk}")
            if status in AttendanceStatus.values:
                try:
                    services.record_attendance(session=session, enrollment=e, status=status, performed_by=request.user,
                                               notes=(request.POST.get(f"note_{e.pk}") or "").strip() or None)
                except (ValidationError, PermissionDenied) as exc:
                    errors += 1
                    messages.error(request, f"{e.student.full_name}: {' '.join(getattr(exc, 'messages', [str(exc)]))}")
        if request.POST.get("mark_completed") and session.session_status == "SCHEDULED":
            session.session_status = "COMPLETED"
            session.save(update_fields=["session_status"])
        if not errors:
            messages.success(request, "Đã lưu điểm danh.")
        return redirect("training:attendance", session_id=session.pk)
    existing = {a.enrollment_id: a for a in session.attendances.select_related("recorded_by")}
    rows = [(e, existing.get(e.pk)) for e in enrollments]
    return render(request, "training/attendance.html", {"session": session, "rows": rows, "statuses": AttendanceStatus.choices})


# ---------------------------------------------------------------------------
# Đăng ký & danh sách chờ
# ---------------------------------------------------------------------------
class EnrollmentListView(SkeletonListView):
    # [ENROLLMENT-ACCESS-RESTORE] Quản lý được xem danh sách; thao tác ghi vẫn do service giới hạn.
    allowed_roles = (RoleCode.ADMIN, RoleCode.CSKH)
    page_title = "Đăng ký khóa học & danh sách chờ"
    page_eyebrow = "Tuyển sinh"
    page_description = "Theo dõi đăng ký, thanh toán và xếp lớp. Trạng thái đăng ký và thanh toán được quản lý độc lập."
    default_sort = "enrollment_id"
    table_class = "training-enrollment-list"
    detail_url_name = "training:enrollment_detail"
    columns = [("Mã ĐK", "enrollment_id"), ("Học viên", "student.full_name"), ("Khóa học", "course.course_name"),
               ("Lớp", "class_obj.class_name"), ("Trạng thái đăng ký", "get_enrollment_status_display"),
               ("Thanh toán", "get_payment_status_display"), ("Ngày đăng ký", "registration_date")]
    filters = [("enrollment_status", "Đăng ký", EnrollmentStatus.choices), ("payment_status", "Thanh toán", PaymentStatus.choices),
               ("course", "Khóa học", [])]

    def get_queryset(self):
        self.filters = self.filters[:2] + [("course", "Khóa học", [(str(c.pk), c.course_name) for c in Course.objects.all()])]
        qs = Enrollment.objects.select_related("student", "course", "class_obj")
        q = (self.request.GET.get("q") or "").strip()
        if q:
            qs = qs.filter(Q(student__full_name__icontains=q) | Q(student__phone__icontains=q))
        return self.apply_filters(qs)


class PlaceForm(BootstrapForm):
    class_obj = forms.ModelChoiceField(label="Lớp (cùng khóa học, chưa kết thúc)", queryset=Class.objects.none())

    def __init__(self, *args, enrollment=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["class_obj"].queryset = Class.objects.filter(course=enrollment.course).exclude(
            class_status__in=["COMPLETED", "CANCELLED"])


@login_required
@role_required(RoleCode.ADMIN, RoleCode.CSKH)  # [ENROLLMENT-ACCESS-RESTORE] Quản lý được tra cứu chi tiết.
def enrollment_detail(request, pk):
    e = get_object_or_404(Enrollment.objects.select_related("student", "course", "class_obj", "confirmed_by"), pk=pk)
    is_cskh = has_role(request.user, RoleCode.CSKH)
    place_form = PlaceForm(request.POST if "place" in request.POST else None, enrollment=e, prefix="pl")
    if request.method == "POST" and not is_cskh:
        messages.error(request, "Quản lý có quyền tra cứu đăng ký; thao tác xác nhận và xếp lớp do CSKH thực hiện.")
        return redirect("training:enrollment_detail", pk=pk)
    if request.method == "POST":
        user = request.user
        if "confirm_payment" in request.POST:
            run_action(request, services.confirm_payment, "Đã xác nhận thanh toán.", enrollment=e, performed_by=user)
        elif "confirm_enrollment" in request.POST:
            run_action(request, services.confirm_enrollment, "Đã xác nhận đăng ký – chuyển vào danh sách chờ xếp lớp.", enrollment=e, performed_by=user)
        elif "place" in request.POST and place_form.is_valid():
            run_action(request, services.place_in_class, "Đã xếp lớp.", enrollment=e, class_obj=place_form.cleaned_data["class_obj"], performed_by=user)
        elif "unplace" in request.POST and is_cskh:
            run_action(request, services.remove_from_class, "Đã đưa về danh sách chờ.", enrollment=e, performed_by=user)
        elif "cancel" in request.POST:
            run_action(request, services.cancel_enrollment, "Đã hủy đăng ký.", enrollment=e, performed_by=user)
        return redirect("training:enrollment_detail", pk=pk)
    return render(request, "training/enrollment_detail.html", {"e": e, "place_form": place_form,
                  "attendances": e.attendances.select_related("session").order_by("session__session_date")})
