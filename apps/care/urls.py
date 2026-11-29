from django.urls import path

from . import views

app_name = "care"
urlpatterns = [
    path("", views.TicketListView.as_view(), name="ticket_list"),
    path("tickets/new/", views.ticket_create, name="ticket_create"),
    path("tickets/<int:pk>/", views.ticket_detail, name="ticket_detail"),
    path("conversations/", views.ConversationListView.as_view(), name="conversation_list"),
    path("conversations/new/", views.conversation_create, name="conversation_create"),
    path("conversations/<int:pk>/", views.conversation_detail, name="conversation_detail"),
]
