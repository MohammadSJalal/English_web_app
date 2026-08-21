from django.urls import path
from . import views

app_name = "Translator"

urlpatterns = [
    path("", views.translator_page, name="translator_page"),
]
