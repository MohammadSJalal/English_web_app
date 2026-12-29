from django.urls import path
from .views import (
    ForgotPasswordView,
    ResetPasswordView,
    SignInView,
    SignOutView,
    SignUpView,
    VerifyTokenView,
)

app_name = "Account"

urlpatterns = [
    path("sign_in/", SignInView.as_view(), name="sign_in"),
    path("sign_up/", SignUpView.as_view(), name="sign_up"),
    path("sign_out/", SignOutView.as_view(), name="sign_out"),
    path("forgot_password/", ForgotPasswordView.as_view(), name="forgot_password"),
    path("verify_token/<str:uid>/<str:token>/", VerifyTokenView.as_view(), name="verify_token"),
    path("reset_password/<str:uid>/<str:token>/", ResetPasswordView.as_view(), name="reset_password"),
]