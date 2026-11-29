from django.contrib import admin

from .models import Assignment, AssignmentRecipient, Submission


@admin.register(Assignment)
class AssignmentAdmin(admin.ModelAdmin):
    list_display = ("assignment_id", "title", "class_obj", "lesson", "created_by", "due_at", "assignment_status")
    list_filter = ("assignment_status",)
    search_fields = ("title",)


@admin.register(AssignmentRecipient)
class AssignmentRecipientAdmin(admin.ModelAdmin):
    list_display = ("recipient_id", "assignment", "enrollment", "recipient_status", "assigned_at")


@admin.register(Submission)
class SubmissionAdmin(admin.ModelAdmin):
    list_display = ("submission_id", "recipient", "submitted_at", "submission_status", "is_final")
    list_filter = ("submission_status", "is_final")
