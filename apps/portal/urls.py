from django.urls import path

from . import views

app_name = "portal"

urlpatterns = [
    path("", views.home, name="home"),
    path("khoa-hoc/", views.courses, name="courses"),
    path("khoa-hoc/<int:pk>/", views.course_detail, name="course_detail"),
    path("lop-hoc/", views.classes, name="classes"),
    path("lop-hoc/<int:pk>/", views.class_detail, name="class_detail"),
    path("bai-hoc/<int:pk>/", views.lesson_detail, name="lesson_detail"),
    path("bai-tap/", views.assignments, name="assignments"),
    path("bai-tap/<int:recipient_id>/", views.assignment_detail, name="assignment_detail"),
    path("feedback/", views.feedback, name="feedback"),
    path("feedback/<int:feedback_id>/da-xem/", views.feedback_mark_read, name="feedback_mark_read"),
    path("phat-am/", views.pronunciation, name="pronunciation"),
    path("ho-tro/", views.support, name="support"),
    path("tin-nhan/", views.messages_list, name="messages"),
    path("tin-nhan/tao-moi/", views.conversation_create, name="conversation_create"),
    path("tin-nhan/<int:pk>/", views.conversation, name="conversation"),
    path("thong-bao/", views.notifications, name="notifications"),
    path("ho-so/", views.profile, name="profile"),
    path("ho-so/chinh-sua/", views.profile_edit, name="profile_edit"),
]
