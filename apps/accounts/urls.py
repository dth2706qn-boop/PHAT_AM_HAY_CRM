from django.urls import path

from . import views

app_name = "accounts"
urlpatterns = [
    path("", views.StaffListView.as_view(), name="staff_list"),
    path("new/", views.staff_create, name="staff_create"),
    path("<int:pk>/", views.staff_detail, name="staff_detail"),
]
