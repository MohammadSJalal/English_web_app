from django.urls import path
from . import views
from .views import SettingsView, dashboard
app_name = "Dashboard"

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path("settings/", SettingsView.as_view(), name="settings"),
]