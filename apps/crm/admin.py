from django.contrib import admin

from .models import ConsultationLog, FacebookInboundMessage, Lead


@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    list_display = ("lead_id", "full_name", "phone", "lead_source", "lead_status", "assigned_to", "created_at")
    list_filter = ("lead_status", "lead_source")
    search_fields = ("full_name", "phone", "email")
    autocomplete_fields = ("assigned_to",)

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ConsultationLog)
class ConsultationLogAdmin(admin.ModelAdmin):
    list_display = ("consultation_log_id", "lead", "interaction_type", "channel", "performed_by", "interaction_at")
    list_filter = ("interaction_type", "channel")
    search_fields = ("lead__full_name", "content")

    def has_change_permission(self, request, obj=None):
        return False  # không ghi đè nhật ký

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(FacebookInboundMessage)
class FacebookInboundMessageAdmin(admin.ModelAdmin):
    list_display = ("facebook_message_id", "sender_name", "sender_id", "verification_status", "linked_lead",
                    "linked_student", "received_at")
    list_filter = ("verification_status",)
    search_fields = ("sender_id", "sender_name", "content")
    readonly_fields = ("external_message_id", "sender_id", "content", "attachment_url", "received_at")
