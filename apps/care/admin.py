from django.contrib import admin

from .models import CareTicket, Conversation, Message, TicketHistory


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("conversation_id", "student", "conversation_type", "channel", "started_at")
    list_filter = ("conversation_type", "channel")
    readonly_fields = ("conversation_status", "assigned_to", "closed_at")


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("message_id", "conversation", "sender", "message_type", "sent_at", "message_status")


@admin.register(CareTicket)
class CareTicketAdmin(admin.ModelAdmin):
    list_display = ("care_ticket_id", "student", "ticket_category", "priority", "ticket_status", "assigned_to", "created_at")
    list_filter = ("ticket_status", "ticket_category", "priority")
    search_fields = ("title", "student__full_name")


@admin.register(TicketHistory)
class TicketHistoryAdmin(admin.ModelAdmin):
    list_display = ("ticket_history_id", "care_ticket", "old_status", "new_status", "changed_by", "changed_at")

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
