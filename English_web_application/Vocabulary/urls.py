from django.urls import path
from .views import LeitnerView

app_name = "Vocabulary"

urlpatterns = [
    path("", LeitnerView.as_view(), name="leitner"),
]
