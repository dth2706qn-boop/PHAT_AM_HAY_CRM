from django.contrib import admin

from .models import Attendance, Class, ClassStaff, Course, Enrollment, Session, Lesson


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("course_id", "course_name", "category", "level", "duration", "tuition_fee", "course_status")
    list_filter = ("category", "course_status")
    search_fields = ("course_name",)


@admin.register(Class)
class ClassAdmin(admin.ModelAdmin):
    list_display = ("class_id", "class_name", "course", "start_date", "end_date", "min_capacity", "max_capacity", "class_status")
    list_filter = ("class_status", "course")
    search_fields = ("class_name",)


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ("enrollment_id", "student", "course", "class_obj", "enrollment_status", "payment_status", "registration_date")
    list_filter = ("enrollment_status", "payment_status", "course")
    search_fields = ("student__full_name", "student__phone")
    raw_id_fields = ("student", "class_obj")


@admin.register(ClassStaff)
class ClassStaffAdmin(admin.ModelAdmin):
    list_display = ("class_staff_id", "class_obj", "staff", "assignment_role", "assignment_status", "assigned_at")
    list_filter = ("assignment_role", "assignment_status")


@admin.register(Session)
class SessionAdmin(admin.ModelAdmin):
    list_display = ("session_id", "class_obj", "session_number", "lesson", "session_date", "start_time", "end_time", "session_status")
    list_filter = ("session_status",)


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ("attendance_id", "session", "enrollment", "attendance_status", "recorded_by", "recorded_at")
    list_filter = ("attendance_status",)

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display = ("lesson_id", "course", "lesson_number", "title", "estimated_minutes", "lesson_status")
    list_filter = ("lesson_status", "course")
    search_fields = ("title", "course__course_name")
    ordering = ("course", "lesson_number")
