from django.contrib import admin

from .models import Feedback


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ("feedback_id", "enrollment", "feedback_type", "feedback_status", "created_by", "reviewed_by", "reviewed_at")
    list_filter = ("feedback_status", "feedback_type")
