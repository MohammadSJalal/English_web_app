from django.urls import path
from . import views

app_name = "Translator"

urlpatterns = [
    path("", views.TranslatorView.as_view(), name="translator_page"),
]
