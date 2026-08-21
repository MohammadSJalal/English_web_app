from django.urls import path
from . import views

app_name = "Vocabulary"
urlpatterns = [
    path('', views.leitner, name='leitner'),
]
