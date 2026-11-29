from django.contrib import admin

from .models import Staff


@admin.register(Staff)
class StaffAdmin(admin.ModelAdmin):
    list_display = ("staff_code", "staff_name", "staff_type", "department", "staff_status", "user")
    list_filter = ("staff_type", "staff_status")
    search_fields = ("staff_code", "staff_name", "user__username")
    autocomplete_fields = ("user",)

    def has_delete_permission(self, request, obj=None):
        return False  # ERD STAFF ràng buộc 5: không xóa, chuyển INACTIVE
