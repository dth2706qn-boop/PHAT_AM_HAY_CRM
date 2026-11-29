from django.urls import path

from . import views

app_name = "crm"
urlpatterns = [
    path("", views.LeadListView.as_view(), name="lead_list"),
    path("new/", views.LeadFormView.as_view(title="Tạo Lead mới"), name="lead_create"),
    path("<int:pk>/", views.lead_detail, name="lead_detail"),
    path("<int:pk>/edit/", views.LeadFormView.as_view(title="Cập nhật Lead"), name="lead_edit"),
    path("consultations/<int:pk>/edit/", views.consultation_edit, name="consultation_edit"),
    # Đánh giá đầu vào (CSKH ↔ Giáo viên)
    path("assessments/", views.AssessmentListView.as_view(), name="assessment_list"),
    path("<int:lead_id>/assessments/new/", views.assessment_create, name="assessment_create"),
    path("assessments/<int:pk>/", views.assessment_detail, name="assessment_detail"),
    path("assessments/<int:pk>/file/<str:kind>/", views.assessment_file, name="assessment_file"),
    # Facebook Messenger
    path("facebook/", views.FacebookInboxView.as_view(), name="facebook_inbox"),
    path("facebook/check-connection/", views.facebook_check_connection, name="facebook_check_connection"),
    path("facebook/<int:pk>/", views.facebook_detail, name="facebook_detail"),
    path("facebook/webhook/", views.facebook_webhook, name="facebook_webhook"),
]
