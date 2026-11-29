from django.contrib import admin

from .models import Student


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ("student_id", "full_name", "phone", "email", "student_status", "user", "created_at")
    list_filter = ("student_status",)
    search_fields = ("full_name", "phone", "email")
    autocomplete_fields = ("user",)
    raw_id_fields = ("converted_from_lead",)
