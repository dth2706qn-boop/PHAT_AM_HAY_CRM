from django.urls import path

from . import views, excel_import

app_name = "pronunciation"
urlpatterns = [
    path("", views.CatalogListView.as_view(), name="catalog"),
    path("import/", excel_import.catalog_import, name="catalog_import"),
    path("template.xlsx", excel_import.catalog_template, name="catalog_template"),
    path("new/", views.CatalogFormView.as_view(title="Thêm lỗi vào danh mục"), name="catalog_create"),
    path("<int:pk>/edit/", views.CatalogFormView.as_view(title="Cập nhật lỗi trong danh mục"), name="catalog_edit"),
    path("students/<int:student_id>/", views.student_profile, name="student_profile"),
]
