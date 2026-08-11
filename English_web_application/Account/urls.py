from django.urls import path, include
from . import views

app_name = "Account"
urlpatterns = [
    path("sign_in/",views.sign_in,name = "sign_in"),
    path("sign_up/",views.sign_up,name = "sign_up"),
    path("sign_out/",views.sign_out,name = "sign_out"),
    path("forgot_password/",views.forgot_password,name = "forgot_password"),
    path("verify_token/<uid>/<token>/",views.verify_token,name = "verify_token"),
    path("reset_password/<uid>/<token>/",views.reset_password,name = "reset_password"),
]