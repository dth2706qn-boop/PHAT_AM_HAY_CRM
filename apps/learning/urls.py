from django.urls import path

from . import views

app_name = "learning"
urlpatterns = [
    path("", views.AssignmentListView.as_view(), name="assignment_list"),
    path("new/", views.AssignmentFormView.as_view(title="Tạo bài tập"), name="assignment_create"),
    path("<int:pk>/", views.assignment_detail, name="assignment_detail"),
    path("<int:pk>/edit/", views.AssignmentFormView.as_view(title="Sửa bài tập nháp"), name="assignment_edit"),
    path("notifications/", views.notification_list, name="notification_list"),
    path("notifications/<int:pk>/", views.notification_open, name="notification_open"),
    path("notifications/read-all/", views.notification_mark_all_read, name="notification_mark_all_read"),
]
