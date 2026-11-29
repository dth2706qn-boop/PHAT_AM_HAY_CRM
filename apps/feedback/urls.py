from django.urls import path

from . import views

app_name = "feedback"
urlpatterns = [
    path("", views.ReviewQueueView.as_view(), name="review_queue"),
    path("pending/", views.PendingFeedbackView.as_view(), name="pending_list"),
    path("submissions/<int:pk>/", views.submission_review, name="submission_review"),
    path("enrollments/<int:enrollment_id>/progress/", views.progress_feedback_create, name="progress_create"),
    path("<int:pk>/", views.feedback_detail, name="feedback_detail"),
]
