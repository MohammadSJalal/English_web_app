from django.urls import path

from . import views

app_name = "DB"

urlpatterns = [
    path("console/", views.console, name="console"),
    path("", views.AdminLoginView.as_view(), name="admin_login"),
]