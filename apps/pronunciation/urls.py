from django.urls import path

from . import views

app_name = "pronunciation"
urlpatterns = [
    path("", views.CatalogListView.as_view(), name="catalog"),
    path("new/", views.CatalogFormView.as_view(title="Thêm lỗi vào danh mục"), name="catalog_create"),
    path("<int:pk>/edit/", views.CatalogFormView.as_view(title="Cập nhật lỗi trong danh mục"), name="catalog_edit"),
    path("students/<int:student_id>/", views.student_profile, name="student_profile"),
]
