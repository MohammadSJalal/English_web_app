from django.urls import path

from . import views

app_name = "Account"
urlpatterns = [
    path("sign_in/",views.sign_in,name = "sign_in"),
    path("sign_up/",views.sign_up,name = "sign_up"),
    path("forgot_password/",views.forgot_password,name = "forgot_password"),
    path("dashbord/",views.dashboard, name = "dashboard"),
]