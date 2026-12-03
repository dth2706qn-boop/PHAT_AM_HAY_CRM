"""
D3 – Khóa học và vận hành lớp học (ERD Bảng 5–10). Tiến trình DFD 2.1–2.4.

Theo DFD mới, kho D3 chứa cả hồ sơ đăng ký (ENROLLMENT), xếp lớp, danh sách chờ,
phân công nhân sự, buổi học và điểm danh.
"""
from django.db import models
from django.utils import timezone

from apps.core.constraints import choices_check


class CourseStatus(models.TextChoices):
    ACTIVE = "ACTIVE", "Đang hoạt động"
    INACTIVE = "INACTIVE", "Ngừng hoạt động"


class CourseCategory(models.TextChoices):
    ADULT = "ADULT", "Lớp dành cho người lớn"
    CHILDREN = "CHILDREN", "Lớp dành cho thiếu nhi"


class Course(models.Model):
    """Bảng 5. COURSE."""

    CourseStatus = CourseStatus

    course_id = models.BigAutoField(primary_key=True)
    course_name = models.CharField("Tên khóa học", max_length=150)
    # Nullable để bảo toàn Course cũ trong migration; Form tạo/sửa vẫn bắt buộc chọn.
    category = models.CharField("Nhóm khóa học", max_length=12, choices=CourseCategory.choices,
                                null=True, blank=False)
    description = models.TextField("Mô tả", null=True, blank=True)
    level = models.CharField("Trình độ", max_length=50, null=True, blank=True)
    duration = models.PositiveIntegerField("Thời lượng (số buổi)")
    tuition_fee = models.DecimalField("Học phí niêm yết (VNĐ)", max_digits=12, decimal_places=2)
    course_status = models.CharField("Trạng thái khóa học", max_length=20,
                                     choices=CourseStatus.choices, default=CourseStatus.ACTIVE)
    created_at = models.DateTimeField("Ngày tạo", default=timezone.now)
    updated_at = models.DateTimeField("Ngày cập nhật", auto_now=True)

    class Meta:
        db_table = "course"
        verbose_name = "Khóa học"
        verbose_name_plural = "Khóa học"
        ordering = ["course_name"]
        constraints = [
            choices_check("course_status", CourseStatus.choices, "course"),
            models.CheckConstraint(
                condition=models.Q(category__isnull=True) | models.Q(category__in=[value for value, _ in CourseCategory.choices]),
                name="ck_course_category_valid_or_legacy_null",
            ),
            models.CheckConstraint(condition=models.Q(tuition_fee__gte=0), name="ck_course_tuition_non_negative"),
            models.CheckConstraint(condition=models.Q(duration__gte=1), name="ck_course_duration_positive"),
        ]

    def __str__(self):
        return self.course_name

    @property
    def image_url(self):
        """Hình minh họa theo tên khóa học (không phụ thuộc ID)."""
        return course_image_url(self.course_name)


# Hình minh họa chính thức trên phatamhay.com – đối chiếu theo từ khóa trong tên khóa học.
COURSE_IMAGES = (
    (("nen tang",), "https://i0.wp.com/phatamhay.com/wp-content/uploads/2026/08/Phat-Am-Nen-Tang.png?w=780&ssl=1"),
    (("trung cap",), "https://i0.wp.com/phatamhay.com/wp-content/uploads/2026/08/Phat-Am-Trung-Cap.png?w=780&ssl=1"),
    (("cao cap",), "https://i0.wp.com/phatamhay.com/wp-content/uploads/2026/08/Phat-Am-Cao-Cap.png?w=780&ssl=1"),
    (("luu loat", "fluency", "tu nhien"), "https://i0.wp.com/phatamhay.com/wp-content/uploads/2026/08/Khoa-Fluency.png?w=780&ssl=1"),
    (("cambridge",), "https://i0.wp.com/phatamhay.com/wp-content/uploads/2026/08/Gemini_Generated_Image_2m5eie2m5eie2m5e.png?w=780&ssl=1"),
)


def _ascii_lower(text):
    import unicodedata
    text = (text or "").replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn").lower()


def course_image_url(course_name):
    name = _ascii_lower(course_name)
    for keywords, url in COURSE_IMAGES:
        if any(k in name for k in keywords):
            return url
    return None


class LessonStatus(models.TextChoices):
    ACTIVE = "ACTIVE", "Đang sử dụng"
    INACTIVE = "INACTIVE", "Ngừng sử dụng"


class Lesson(models.Model):
    """Một nội dung/bài học trong chương trình chuẩn của một khóa học."""

    lesson_id = models.BigAutoField(primary_key=True)
    course = models.ForeignKey(Course, on_delete=models.PROTECT, db_column="course_id",
                               related_name="lessons", verbose_name="Khóa học")
    lesson_number = models.PositiveIntegerField("Thứ tự bài học")
    title = models.CharField("Tên bài học", max_length=200)
    objectives = models.TextField("Mục tiêu bài học", blank=True, null=True)
    content = models.TextField("Nội dung bài học", blank=True, null=True)
    preparation = models.TextField("Nội dung cần chuẩn bị", blank=True, null=True)
    material_url = models.URLField("Link tài liệu học tập", max_length=1000, blank=True, null=True)
    estimated_minutes = models.PositiveIntegerField("Thời lượng dự kiến (phút)", blank=True, null=True)
    lesson_status = models.CharField("Trạng thái bài học", max_length=12,
                                     choices=LessonStatus.choices, default=LessonStatus.ACTIVE)
    created_at = models.DateTimeField("Ngày tạo", default=timezone.now)
    updated_at = models.DateTimeField("Ngày cập nhật", auto_now=True)

    class Meta:
        db_table = "lesson"
        verbose_name = "Bài học"
        verbose_name_plural = "Chương trình bài học"
        ordering = ["lesson_number", "lesson_id"]
        constraints = [
            models.UniqueConstraint(fields=["course", "lesson_number"], name="uq_lesson_course_number"),
            models.CheckConstraint(condition=models.Q(lesson_number__gte=1), name="ck_lesson_number_positive"),
            models.CheckConstraint(condition=models.Q(estimated_minutes__isnull=True) | models.Q(estimated_minutes__gte=1),
                                    name="ck_lesson_estimated_minutes_positive"),
            choices_check("lesson_status", LessonStatus.choices, "lesson"),
        ]

    def __str__(self):
        return f"{self.course} – Bài {self.lesson_number}: {self.title}"


# Thứ học cố định trong tuần: mã lưu theo cách gọi Việt Nam ("2" = Thứ 2 … "7" = Thứ 7, "8" = Chủ nhật).
WEEKDAY_CHOICES = [("2", "Thứ 2"), ("3", "Thứ 3"), ("4", "Thứ 4"), ("5", "Thứ 5"),
                   ("6", "Thứ 6"), ("7", "Thứ 7"), ("8", "Chủ nhật")]


def weekday_code_to_python(code):
    """"2" → 0 (Monday) … "7" → 5, "8" (Chủ nhật) → 6 theo date.weekday()."""
    return int(code) - 2


class ClassStatus(models.TextChoices):
    PLANNED = "PLANNED", "Dự kiến"
    WAITING = "WAITING", "Chờ đủ điều kiện mở"
    OPEN = "OPEN", "Đã mở"
    IN_PROGRESS = "IN_PROGRESS", "Đang học"
    COMPLETED = "COMPLETED", "Đã kết thúc"
    CANCELLED = "CANCELLED", "Đã hủy"


class Class(models.Model):
    """Bảng 6. CLASS."""

    ClassStatus = ClassStatus
    RUNNING_STATUSES = (ClassStatus.OPEN, ClassStatus.IN_PROGRESS)
    PRE_OPEN_STATUSES = (ClassStatus.PLANNED, ClassStatus.WAITING)

    class_id = models.BigAutoField(primary_key=True)
    course = models.ForeignKey(Course, on_delete=models.PROTECT, db_column="course_id",
                               related_name="classes", verbose_name="Khóa học")
    class_name = models.CharField("Tên lớp", max_length=150)
    start_date = models.DateField("Ngày bắt đầu", null=True, blank=True)
    end_date = models.DateField("Ngày kết thúc dự kiến", null=True, blank=True)
    min_capacity = models.PositiveIntegerField("Sĩ số tối thiểu", default=5)
    max_capacity = models.PositiveIntegerField("Sĩ số tối đa", default=10)
    class_status = models.CharField("Trạng thái lớp", max_length=20,
                                    choices=ClassStatus.choices, default=ClassStatus.PLANNED)
    # Lịch học cố định dùng để tự sinh buổi học khi tạo lớp. Nullable để bảo toàn lớp cũ.
    schedule_days = models.CharField("Thứ học cố định", max_length=20, null=True, blank=True,
                                     help_text='Mã thứ, phân tách bằng dấu phẩy, ví dụ "2,4,6"; "8" = Chủ nhật.')
    class_start_time = models.TimeField("Giờ bắt đầu", null=True, blank=True)
    class_end_time = models.TimeField("Giờ kết thúc", null=True, blank=True)
    meeting_link = models.URLField("Link học chung (Google Meet/Zoom)", max_length=500, null=True, blank=True,
                                   help_text="Áp dụng cho mọi buổi học chưa có link riêng.")
    created_at = models.DateTimeField("Ngày tạo", default=timezone.now)
    updated_at = models.DateTimeField("Ngày cập nhật", auto_now=True)

    class Meta:
        db_table = "class"
        verbose_name = "Lớp học"
        verbose_name_plural = "Lớp học"
        ordering = ["-start_date", "class_name"]
        constraints = [
            choices_check("class_status", ClassStatus.choices, "class"),
            models.CheckConstraint(condition=models.Q(min_capacity__gte=5), name="ck_class_min_capacity_at_least_5"),
            models.CheckConstraint(condition=models.Q(max_capacity__lte=10), name="ck_class_max_capacity_at_most_10"),
            models.CheckConstraint(condition=models.Q(min_capacity__lte=models.F("max_capacity")),
                                   name="ck_class_min_le_max"),
            models.CheckConstraint(
                condition=models.Q(start_date__isnull=True) | models.Q(end_date__isnull=True)
                | models.Q(end_date__gte=models.F("start_date")),
                name="ck_class_end_after_start",
            ),
            models.CheckConstraint(
                condition=models.Q(class_start_time__isnull=True) | models.Q(class_end_time__isnull=True)
                | models.Q(class_end_time__gt=models.F("class_start_time")),
                name="ck_class_schedule_end_after_start",
            ),
        ]

    def __str__(self):
        return self.class_name

    @property
    def schedule_day_codes(self):
        return [c for c in (self.schedule_days or "").split(",") if c]

    @property
    def schedule_label(self):
        """Ví dụ: "Thứ 2, 4, 6 · 19:00–21:00"."""
        codes = self.schedule_day_codes
        if not codes:
            return ""
        weekdays = [c for c in codes if c != "8"]
        label = "Thứ " + ", ".join(weekdays) if weekdays else ""
        if "8" in codes:
            label = f"{label}, Chủ nhật" if label else "Chủ nhật"
        if self.class_start_time and self.class_end_time:
            label += f" · {self.class_start_time:%H:%M}–{self.class_end_time:%H:%M}"
        return label

    def seat_holders(self):
        """Enrollment đang giữ chỗ trong lớp (WAITLISTED có class_id hoặc ACTIVE)."""
        return self.enrollments.filter(enrollment_status__in=[EnrollmentStatus.WAITLISTED, EnrollmentStatus.ACTIVE])

    @property
    def headcount(self):
        return self.seat_holders().count()


class EnrollmentStatus(models.TextChoices):
    PENDING = "PENDING", "Chờ hoàn tất xác nhận"
    WAITLISTED = "WAITLISTED", "Danh sách chờ (chưa vào học)"
    ACTIVE = "ACTIVE", "Đang theo học"
    COMPLETED = "COMPLETED", "Đã hoàn thành"
    CANCELLED = "CANCELLED", "Đã hủy"


class PaymentStatus(models.TextChoices):
    UNPAID = "UNPAID", "Chưa xác nhận thanh toán"
    PAID = "PAID", "Đã xác nhận thanh toán"


class Enrollment(models.Model):
    """Bảng 7. ENROLLMENT – một lượt đăng ký khóa học."""

    EnrollmentStatus = EnrollmentStatus
    PaymentStatus = PaymentStatus
    EFFECTIVE_STATUSES = (EnrollmentStatus.WAITLISTED, EnrollmentStatus.ACTIVE)
    CONFIRMED_STATUSES = (EnrollmentStatus.WAITLISTED, EnrollmentStatus.ACTIVE, EnrollmentStatus.COMPLETED)

    enrollment_id = models.BigAutoField(primary_key=True)
    student = models.ForeignKey("students.Student", on_delete=models.PROTECT, db_column="student_id",
                                related_name="enrollments", verbose_name="Học viên")
    course = models.ForeignKey(Course, on_delete=models.PROTECT, db_column="course_id",
                               related_name="enrollments", verbose_name="Khóa học")
    class_obj = models.ForeignKey(Class, on_delete=models.PROTECT, null=True, blank=True, db_column="class_id",
                                  related_name="enrollments", verbose_name="Lớp được xếp")
    entry_assessment = models.ForeignKey("crm.PlacementAssessment", on_delete=models.PROTECT, null=True, blank=True,
                                         related_name="entry_enrollments", verbose_name="Kết quả đánh giá đầu vào")
    registration_date = models.DateField("Ngày đăng ký", default=timezone.localdate)
    tuition_fee = models.DecimalField("Học phí áp dụng (VNĐ)", max_digits=12, decimal_places=2)
    payment_status = models.CharField("Trạng thái thanh toán", max_length=20,
                                      choices=PaymentStatus.choices, default=PaymentStatus.UNPAID)
    enrollment_status = models.CharField("Trạng thái đăng ký", max_length=20,
                                         choices=EnrollmentStatus.choices, default=EnrollmentStatus.PENDING)
    confirmed_by = models.ForeignKey("accounts.Staff", on_delete=models.PROTECT, null=True, blank=True,
                                     db_column="confirmed_by", related_name="confirmed_enrollments",
                                     verbose_name="Nhân viên xác nhận")
    confirmed_at = models.DateTimeField("Thời điểm xác nhận", null=True, blank=True)
    created_at = models.DateTimeField("Ngày tạo", default=timezone.now)
    updated_at = models.DateTimeField("Ngày cập nhật", auto_now=True)

    class Meta:
        db_table = "enrollment"
        verbose_name = "Đăng ký khóa học"
        verbose_name_plural = "Đăng ký khóa học"
        ordering = ["-registration_date", "-enrollment_id"]
        constraints = [
            choices_check("enrollment_status", EnrollmentStatus.choices, "enrollment"),
            choices_check("payment_status", PaymentStatus.choices, "enrollment"),
            models.CheckConstraint(condition=models.Q(tuition_fee__gte=0), name="ck_enrollment_tuition_non_negative"),
            # DB-05: tối đa một Enrollment ACTIVE / học viên
            models.UniqueConstraint(fields=["student"], condition=models.Q(enrollment_status="ACTIVE"),
                                    name="uq_enrollment_one_active_per_student"),
            # ACTIVE = đã được xếp lớp và đang theo học
            models.CheckConstraint(condition=~models.Q(enrollment_status="ACTIVE", class_obj__isnull=True),
                                   name="ck_enrollment_active_requires_class"),
            # Đã xác nhận (WAITLISTED/ACTIVE/COMPLETED) phải có người và thời điểm xác nhận
            models.CheckConstraint(
                condition=~models.Q(enrollment_status__in=["WAITLISTED", "ACTIVE", "COMPLETED"])
                | models.Q(confirmed_by__isnull=False, confirmed_at__isnull=False),
                name="ck_enrollment_confirmed_has_confirmer",
            ),
            # Không xếp trùng cùng học viên vào cùng lớp (lượt chưa hủy)
            models.UniqueConstraint(
                fields=["student", "class_obj"],
                condition=models.Q(class_obj__isnull=False) & ~models.Q(enrollment_status="CANCELLED"),
                name="uq_enrollment_student_class_not_cancelled",
            ),
        ]

    def __str__(self):
        return f"ĐK{self.enrollment_id} – {self.student.full_name} – {self.course}"

    @property
    def is_effective(self):
        return self.enrollment_status in self.EFFECTIVE_STATUSES

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.class_obj_id and self.course_id and self.class_obj.course_id != self.course_id:
            raise ValidationError({"class_obj": "Lớp phải thuộc đúng khóa học của lượt đăng ký."})


class AssignmentRole(models.TextChoices):
    TEACHER = "TEACHER", "Giáo viên"
    TEACHING_ASSISTANT = "TEACHING_ASSISTANT", "Trợ giảng"


class AssignmentStatus(models.TextChoices):
    ACTIVE = "ACTIVE", "Đang phân công"
    INACTIVE = "INACTIVE", "Đã kết thúc"


class ClassStaff(models.Model):
    """Bảng 8. CLASS_STAFF."""

    AssignmentRole = AssignmentRole
    AssignmentStatus = AssignmentStatus

    class_staff_id = models.BigAutoField(primary_key=True)
    class_obj = models.ForeignKey(Class, on_delete=models.PROTECT, db_column="class_id",
                                  related_name="staff_assignments", verbose_name="Lớp")
    staff = models.ForeignKey("accounts.Staff", on_delete=models.PROTECT, db_column="staff_id",
                              related_name="class_assignments", verbose_name="Nhân sự")
    assignment_role = models.CharField("Vai trò trong lớp", max_length=30, choices=AssignmentRole.choices)
    assigned_at = models.DateTimeField("Thời điểm phân công", default=timezone.now)
    assigned_by = models.ForeignKey("accounts.Staff", on_delete=models.PROTECT, null=True, blank=True,
                                    db_column="assigned_by", related_name="made_class_assignments",
                                    verbose_name="Người phân công")
    assignment_status = models.CharField("Trạng thái phân công", max_length=20,
                                         choices=AssignmentStatus.choices, default=AssignmentStatus.ACTIVE)

    class Meta:
        db_table = "class_staff"
        verbose_name = "Phân công nhân sự lớp"
        verbose_name_plural = "Phân công nhân sự lớp"
        constraints = [
            choices_check("assignment_role", AssignmentRole.choices, "class_staff"),
            choices_check("assignment_status", AssignmentStatus.choices, "class_staff"),
            models.UniqueConstraint(fields=["class_obj", "staff", "assignment_role"],
                                    condition=models.Q(assignment_status="ACTIVE"),
                                    name="uq_class_staff_active_assignment"),
        ]

    def __str__(self):
        return f"{self.class_obj} – {self.staff} ({self.get_assignment_role_display()})"


class SessionStatus(models.TextChoices):
    SCHEDULED = "SCHEDULED", "Sắp diễn ra"
    COMPLETED = "COMPLETED", "Đã học"
    CANCELLED = "CANCELLED", "Đã hủy"


class Session(models.Model):
    """Bảng 9. SESSION."""

    SessionStatus = SessionStatus

    session_id = models.BigAutoField(primary_key=True)
    class_obj = models.ForeignKey(Class, on_delete=models.PROTECT, db_column="class_id",
                                  related_name="sessions", verbose_name="Lớp")
    session_number = models.PositiveIntegerField("Buổi số")
    session_date = models.DateField("Ngày học")
    start_time = models.TimeField("Giờ bắt đầu")
    end_time = models.TimeField("Giờ kết thúc")
    meeting_link = models.URLField("Link phòng học trực tuyến", max_length=500, null=True, blank=True)
    session_status = models.CharField("Trạng thái buổi học", max_length=20,
                                      choices=SessionStatus.choices, default=SessionStatus.SCHEDULED)
    notes = models.TextField("Ghi chú", null=True, blank=True)
    # Liên kết với chương trình chuẩn của khóa; lesson_content cũ vẫn được giữ để
    # lưu ghi chú/điều chỉnh riêng của buổi học và bảo toàn dữ liệu hiện hữu.
    lesson = models.ForeignKey(Lesson, on_delete=models.SET_NULL, null=True, blank=True,
                               db_column="lesson_id", related_name="sessions", verbose_name="Bài học")
    lesson_content = models.TextField("Ghi chú nội dung riêng của buổi học", null=True, blank=True)
    created_at = models.DateTimeField("Ngày tạo", default=timezone.now)

    class Meta:
        db_table = "session"
        verbose_name = "Buổi học"
        verbose_name_plural = "Buổi học"
        ordering = ["session_date", "start_time", "session_number"]
        constraints = [
            choices_check("session_status", SessionStatus.choices, "session"),
            models.UniqueConstraint(fields=["class_obj", "session_number"], name="uq_session_class_number"),
            models.CheckConstraint(condition=models.Q(session_number__gte=1), name="ck_session_number_positive"),
            models.CheckConstraint(condition=models.Q(end_time__gt=models.F("start_time")),
                                   name="ck_session_end_after_start"),
        ]

    def __str__(self):
        return f"{self.class_obj} – Buổi {self.session_number}"

    @property
    def join_link(self):
        """Link vào học của buổi: link riêng của buổi được ưu tiên, nếu không có thì dùng link chung của lớp."""
        return self.meeting_link or self.class_obj.meeting_link or None

    @property
    def join_link_source(self):
        if self.meeting_link:
            return "riêng"
        return "chung" if self.class_obj.meeting_link else ""

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.lesson_id and self.class_obj_id and self.lesson.course_id != self.class_obj.course_id:
            raise ValidationError({"lesson": "Bài học phải thuộc khóa học của lớp đang tổ chức buổi học."})


class AttendanceStatus(models.TextChoices):
    PRESENT = "PRESENT", "Có mặt"
    ABSENT = "ABSENT", "Vắng"
    LATE = "LATE", "Đi muộn"
    EXCUSED = "EXCUSED", "Vắng có phép"


class Attendance(models.Model):
    """Bảng 10. ATTENDANCE – điểm danh theo Enrollment."""

    AttendanceStatus = AttendanceStatus

    attendance_id = models.BigAutoField(primary_key=True)
    session = models.ForeignKey(Session, on_delete=models.PROTECT, db_column="session_id",
                                related_name="attendances", verbose_name="Buổi học")
    enrollment = models.ForeignKey(Enrollment, on_delete=models.PROTECT, db_column="enrollment_id",
                                   related_name="attendances", verbose_name="Lượt đăng ký")
    attendance_status = models.CharField("Trạng thái điểm danh", max_length=20, choices=AttendanceStatus.choices)
    recorded_by = models.ForeignKey("accounts.Staff", on_delete=models.PROTECT, db_column="recorded_by",
                                    related_name="recorded_attendances", verbose_name="Người ghi nhận")
    recorded_at = models.DateTimeField("Thời điểm ghi nhận", default=timezone.now)
    notes = models.TextField("Ghi chú", null=True, blank=True)

    class Meta:
        db_table = "attendance"
        verbose_name = "Điểm danh"
        verbose_name_plural = "Điểm danh"
        constraints = [
            choices_check("attendance_status", AttendanceStatus.choices, "attendance"),
            models.UniqueConstraint(fields=["session", "enrollment"], name="uq_attendance_session_enrollment"),
        ]

    def __str__(self):
        return f"{self.session} – {self.enrollment.student.full_name}: {self.get_attendance_status_display()}"
