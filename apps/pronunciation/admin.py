from django.contrib import admin

from .models import PronunciationError, PronunciationHistory, StudentPronunciationError, StudentPronunciationProfile


@admin.register(PronunciationError)
class PronunciationErrorAdmin(admin.ModelAdmin):
    list_display = ("error_code", "error_name", "error_category", "error_status", "created_by")
    list_filter = ("error_status", "error_category")
    search_fields = ("error_code", "error_name")

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(StudentPronunciationProfile)
class StudentPronunciationProfileAdmin(admin.ModelAdmin):
    list_display = ("pronunciation_profile_id", "student", "confirmed_by", "last_reviewed_at")


@admin.register(StudentPronunciationError)
class StudentPronunciationErrorAdmin(admin.ModelAdmin):
    list_display = ("student_pronunciation_error_id", "pronunciation_profile", "pronunciation_error", "current_status", "identified_by")
    list_filter = ("current_status",)
    readonly_fields = ("current_status",)


@admin.register(PronunciationHistory)
class PronunciationHistoryAdmin(admin.ModelAdmin):
    list_display = ("pronunciation_history_id", "student_pronunciation_error", "old_status", "new_status", "updated_by", "updated_at")

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
