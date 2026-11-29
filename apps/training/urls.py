from django.urls import path

from . import views

app_name = "training"
urlpatterns = [
    path("courses/", views.CourseListView.as_view(), name="course_list"),
    path("courses/new/", views.CourseFormView.as_view(title="Thêm khóa học"), name="course_create"),
    path("courses/<int:pk>/edit/", views.CourseFormView.as_view(title="Cập nhật khóa học"), name="course_edit"),
    path("courses/<int:course_id>/lessons/new/", views.LessonFormView.as_view(title="Thêm bài học"), name="lesson_create"),
    path("lessons/<int:pk>/", views.lesson_detail, name="lesson_detail"),
    path("lessons/<int:pk>/edit/", views.LessonFormView.as_view(title="Cập nhật bài học"), name="lesson_edit"),
    path("", views.ClassListView.as_view(), name="class_list"),
    path("new/", views.ClassFormView.as_view(title="Tạo lớp học"), name="class_create"),
    path("<int:pk>/", views.class_detail, name="class_detail"),
    path("courses/<int:pk>/", views.CourseDetailView.as_view(), name="course_detail"),
    path("<int:pk>/edit/", views.ClassFormView.as_view(title="Cập nhật lớp học"), name="class_edit"),
    path("<int:class_id>/sessions/new/", views.SessionFormView.as_view(title="Thêm buổi học"), name="session_create"),
    path("sessions/<int:pk>/edit/", views.SessionFormView.as_view(title="Cập nhật buổi học"), name="session_edit"),
    path("sessions/<int:session_id>/attendance/", views.attendance_view, name="attendance"),
    path("enrollments/", views.EnrollmentListView.as_view(), name="enrollment_list"),
    path("enrollments/<int:pk>/", views.enrollment_detail, name="enrollment_detail"),
]
