from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_bytes, force_str
from django.utils.http import (
    url_has_allowed_host_and_scheme,
    urlsafe_base64_decode,
    urlsafe_base64_encode,
)
from django.views import View

from Dashboard.models import Activity, UserProfile
from .models import User


def _get_safe_next_url(request):
    next_url = request.POST.get("next") or request.GET.get("next")
    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return next_url
    return None


def _get_user_from_uid(uid):
    try:
        pk = force_str(urlsafe_base64_decode(uid))
        return User.objects.get(pk=pk)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        return None


class SignInView(View):
    template_name = "Account/sign_in.html"
    message_template = "Account/message.html"

    def get(self, request, *args, **kwargs):
        return render(request, self.template_name)

    def post(self, request, *args, **kwargs):
        email = (request.POST.get("email") or "").strip().lower()
        password = request.POST.get("password") or ""
        remember = request.POST.get("remember") is not None

        user = authenticate(request, username=email, password=password)
        if user is not None:
            login(request, user)  # rotates the session key (fixation safe)
            if remember:
                request.session.set_expiry(1209600)  # 2 weeks
            else:
                request.session.set_expiry(0)  # expire on browser close

            return redirect(_get_safe_next_url(request) or "Dashboard:dashboard")

        return render(
            request,
            self.message_template,
            {
                "title": "Invalid email or password.",
                "message": "password or email is invalid",
            },
        )


class SignUpView(View):
    template_name = "Account/sign_up.html"
    DEFAULT_LEVEL = "A1"
    DEFAULT_DAILY_GOAL = 50

    def get(self, request, *args, **kwargs):
        return render(request, self.template_name, {})

    def post(self, request, *args, **kwargs):
        context = {}
        fullname = (request.POST.get("fullname") or "").strip()
        email = (request.POST.get("email") or "").strip().lower()
        password = request.POST.get("password") or ""
        confirm = request.POST.get("confirmPassword") or ""

        if not fullname or not email or not password:
            context["error"] = "Full name, email and password are required."
            return render(request, self.template_name, context)

        if password != confirm:
            context["error"] = "Passwords do not match."
            return render(request, self.template_name, context)

        if User.objects.filter(email__iexact=email).exists():
            context["error"] = "Email already registered."
            return render(request, self.template_name, context)

        today = timezone.localdate()

        try:
            # Inner atomic() creates a savepoint so IntegrityError won't break
            # an outer transaction (e.g., TestCase or ATOMIC_REQUESTS).
            with transaction.atomic():
                user = User.objects.create_user(
                    email=email,
                    password=password,
                    full_name=fullname,
                )
                UserProfile.objects.create(
                    user=user,
                    is_premium=False,
                    total_minutes=0,
                    xp=0,
                    streak=0,
                    level=self.DEFAULT_LEVEL,
                    daily_goal=self.DEFAULT_DAILY_GOAL,
                    last_active_date=None,
                )
                Activity.objects.get_or_create(
                    user=user,
                    date=today,
                    defaults={
                        "xp_earned": 0,
                        "minutes_spent": 0,
                        "words_reviewed": 0,
                    },
                )
        except IntegrityError:
            context["error"] = "Email already registered."
            return render(request, self.template_name, context)

        authenticated_user = authenticate(request, username=email, password=password)
        if authenticated_user is None:
            context["error"] = "Could not sign you in. Please try again."
            return render(request, self.template_name, context)

        login(request, authenticated_user)
        return redirect(_get_safe_next_url(request) or "Dashboard:dashboard")


class SignOutView(View):
    template_name = "Account/sign_out.html"

    def get(self, request, *args, **kwargs):
        # Never mutate auth state on GET (CSRF protection)
        return render(request, self.template_name)

    def post(self, request, *args, **kwargs):
        logout(request)
        return redirect(_get_safe_next_url(request) or "Home:home")


class ForgotPasswordView(View):
    template_name = "Account/forgot_password.html"
    message_template = "Account/message.html"

    def get(self, request, *args, **kwargs):
        return render(request, self.template_name)

    def post(self, request, *args, **kwargs):
        email = (request.POST.get("email") or "").strip().lower()
        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return render(
                request,
                self.message_template,
                {
                    "title": "user doesn't exist",
                    "message": "this email hasn't signed up",
                },
            )

        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = default_token_generator.make_token(user)
        verify_url = request.build_absolute_uri(
            reverse("Account:verify_token", kwargs={"uid": uid, "token": token})
        )

        from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@example.com")
        send_mail(
            "Reset Your Password",
            f"Click this secure link to reset your password: {verify_url}",
            from_email,
            [user.email],
        )

        return render(
            request,
            self.message_template,
            {
                "title": "success message",
                "message": (
                    "we sent a reset password link to your account. "
                    "click it and reset your password. "
                    "notice it may be stuck in your spam folder."
                ),
            },
        )


class VerifyTokenView(View):
    message_template = "Account/message.html"

    def get(self, request, uid, token, *args, **kwargs):
        user = _get_user_from_uid(uid)
        if user is None:
            return render(
                request,
                self.message_template,
                {
                    "title": "invalid link",
                    "message": "this link is invalid. please request a new reset link.",
                },
            )

        if default_token_generator.check_token(user, token):
            return redirect("Account:reset_password", uid=uid, token=token)

        return render(
            request,
            self.message_template,
            {
                "title": "expired link",
                "message": "that link has expired. please request a new one.",
            },
        )


class ResetPasswordView(View):
    template_name = "Account/reset_password.html"
    message_template = "Account/message.html"

    def _validate_link(self, request, uid, token):
        user = _get_user_from_uid(uid)
        if user is None:
            return None, render(
                request,
                self.message_template,
                {
                    "title": "invalid link",
                    "message": "something went wrong with your link.",
                },
            )

        if not default_token_generator.check_token(user, token):
            return None, render(
                request,
                self.message_template,
                {
                    "title": "expired link",
                    "message": "your reset link has expired. please request a new one.",
                },
            )

        return user, None

    def get(self, request, uid, token, *args, **kwargs):
        _, error_response = self._validate_link(request, uid, token)
        if error_response is not None:
            return error_response
        return render(request, self.template_name, {"uid": uid, "token": token})

    def post(self, request, uid, token, *args, **kwargs):
        user, error_response = self._validate_link(request, uid, token)
        if error_response is not None:
            return error_response

        new_password = request.POST.get("password") or ""
        confirm_password = request.POST.get("confirmPassword") or ""

        if not new_password or new_password != confirm_password:
            return render(
                request,
                self.message_template,
                {
                    "title": "passwords don't match",
                    "message": "this password does not match",
                },
            )

        user.set_password(new_password)
        user.save(update_fields=["password"])
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        return redirect("Dashboard:dashboard")


# Backward-compatible aliases (keeps existing urls.py/tests working without edits)
sign_in = SignInView.as_view()
sign_up = SignUpView.as_view()
sign_out = SignOutView.as_view()
forgot_password = ForgotPasswordView.as_view()
verify_token = VerifyTokenView.as_view()
reset_password = ResetPasswordView.as_view()