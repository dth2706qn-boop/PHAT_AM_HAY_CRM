from django.urls import path

from . import views

app_name = "students"
urlpatterns = [
    path("", views.StudentListView.as_view(), name="student_list"),
    path("new/", views.StudentFormView.as_view(title="Tạo hồ sơ học viên"), name="student_create"),
    path("<int:pk>/", views.student_360_view, name="student_360"),
    path("<int:pk>/edit/", views.StudentFormView.as_view(title="Cập nhật hồ sơ học viên"), name="student_edit"),
]
