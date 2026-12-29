from django.urls import path
from .views import (
    ForgotPasswordView,
    ResetPasswordView,
    ResendVerificationCodeView,
    SignInView,
    SignOutView,
    SignUpView,
    VerifyEmailView,
    VerifyTokenView,
)

app_name = "Account"

urlpatterns = [
    path("sign_in/", SignInView.as_view(), name="sign_in"),
    path("sign_up/", SignUpView.as_view(), name="sign_up"),
    path("sign_out/", SignOutView.as_view(), name="sign_out"),
    path("forgot_password/", ForgotPasswordView.as_view(), name="forgot_password"),
    path("verify_email/", VerifyEmailView.as_view(), name="verify_email"),
    path("verify_email/resend/", ResendVerificationCodeView.as_view(), name="resend_verification"),
    path("verify_token/<str:uid>/<str:token>/", VerifyTokenView.as_view(), name="verify_token"),
    path("reset_password/<str:uid>/<str:token>/", ResetPasswordView.as_view(), name="reset_password"),
]