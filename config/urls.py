"""URL gốc – Hệ thống CRM Phát Âm Hay."""
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from apps.dashboard.views import home_router

admin.site.site_header = "Phát Âm Hay CRM – Django Admin"
admin.site.site_title = "Phát Âm Hay CRM"
admin.site.index_title = "Quản trị kỹ thuật"

urlpatterns = [
    path("", home_router, name="home"),
    path("admin/", admin.site.urls),
    path("accounts/login/", auth_views.LoginView.as_view(template_name="registration/login.html", redirect_authenticated_user=True), name="login"),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("dashboard/", include("apps.dashboard.urls")),
    path("staff/", include("apps.accounts.urls")),
    path("crm/", include("apps.crm.urls")),
    path("students/", include("apps.students.urls")),
    path("training/", include("apps.training.urls")),
    path("learning/", include("apps.learning.urls")),
    path("feedback/", include("apps.feedback.urls")),
    path("pronunciation/", include("apps.pronunciation.urls")),
    path("care/", include("apps.care.urls")),
    path("hoc-vien/", include("apps.portal.urls")),
]
