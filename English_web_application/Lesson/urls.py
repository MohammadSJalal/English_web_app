from django.urls import path
from . import views

app_name = "Lesson"

urlpatterns = [
    path("",views.lessons.lesson_page,name = "lesson")
]