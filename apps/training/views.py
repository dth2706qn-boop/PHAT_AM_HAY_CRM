"""D3 – Khóa học, lớp học, đăng ký & danh sách chờ, phân công, buổi học, điểm danh."""
from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from apps.accounts.models import Staff
from apps.core.crud import BootstrapForm, BootstrapModelForm, ModelFormView, apply_errors, run_action
from apps.core.rbac import RoleCode, get_staff, has_role, role_required
from apps.core.services import is_class_staff
from apps.core.views import SkeletonListView

from . import services
from .models import (AssignmentRole, Attendance, AttendanceStatus, Class, ClassStatus, Course,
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


class CourseFormView(ModelFormView):
    model = Course
    fields = ("course_name", "category", "level", "duration", "tuition_fee", "description", "course_status")
    allowed_roles = (RoleCode.ADMIN,)
    title = "Thông tin khóa học"
    success_url_name = "training:course_list"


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
    class Meta:
        model = Class
        fields = ("course", "class_name", "start_date", "end_date", "min_capacity", "max_capacity")
        widgets = {
            "start_date": forms.DateInput,
            "end_date": forms.DateInput,
            "min_capacity": forms.NumberInput(attrs={"min": 5, "max": 10, "step": 1}),
            "max_capacity": forms.NumberInput(attrs={"min": 5, "max": 10, "step": 1}),
        }
        help_texts = {
            "min_capacity": "Tối thiểu 5 học viên/lớp.",
            "max_capacity": "Tối đa 10 học viên/lớp.",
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
        self.fields["course"].queryset = Course.objects.filter(course_status="ACTIVE")


class ClassFormView(ModelFormView):
    model = Class
    form_class = ClassForm
    allowed_roles = (RoleCode.ADMIN,)
    title = "Thông tin lớp học"
    subtitle = "Mỗi lớp có tối thiểu 5 và tối đa 10 học viên."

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
        return redirect("training:class_detail", pk=pk)
    return render(request, "training/class_detail.html", {
        "c": cls, "staff_rows": cls.staff_assignments.select_related("staff", "assigned_by"),
        "sessions": cls.sessions.select_related("lesson").annotate(n_assign=Count("assignments")).order_by("session_date", "start_time", "session_number"),
        "enrollments": cls.enrollments.exclude(enrollment_status="CANCELLED").select_related("student"),
        "waitlist": waitlist, "staff_form": staff_form, "is_mgr": is_mgr, "is_cskh": is_cskh,
        "can_schedule": (is_mgr or is_teacher) and cls.class_status not in ("COMPLETED", "CANCELLED"),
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
                  "meeting_link": "Link phòng học của buổi này"}
        widgets = {"session_date": forms.DateInput, "start_time": forms.TimeInput, "end_time": forms.TimeInput,
                   "lesson_content": forms.Textarea(attrs={"rows": 4}), "notes": forms.Textarea(attrs={"rows": 2})}
        help_texts = {"meeting_link": "Mỗi buổi có link riêng (Zoom/Google Meet...). Học viên thấy link tại đúng buổi học."}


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
