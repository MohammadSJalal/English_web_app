from datetime import timedelta

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError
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
from .models import EmailVerificationCode, Plan, User


def _send_verification_code(user, raw_code):
    from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@example.com")
    send_mail(
        "Verify your LinguaNeon email",
        f"Your LinguaNeon verification code is {raw_code}. "
        "It expires in 5 minutes.",
        from_email,
        [user.email],
    )


def _begin_email_verification(request, user):
    request.session["pending_verification_user_id"] = user.pk
    has_active_code = EmailVerificationCode.objects.filter(
        user=user,
        is_used=False,
        expires_at__gt=timezone.now(),
    ).exists()
    if not has_active_code:
        _, raw_code = EmailVerificationCode.create_for_user(user)
        _send_verification_code(user, raw_code)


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

    def get(self, request, *args, **kwargs):
        return render(request, self.template_name)

    def post(self, request, *args, **kwargs):
        email = (request.POST.get("email") or "").strip().lower()
        password = request.POST.get("password") or ""
        remember = request.POST.get("remember") is not None

        user = authenticate(request, username=email, password=password)
        if user is None:
            candidate = User.objects.filter(email__iexact=email).first()
            if (
                candidate is not None
                and candidate.check_password(password)
                and not candidate.is_email_verified
            ):
                _begin_email_verification(request, candidate)
                return redirect("Account:verify_email")
            return render(
                request,
                self.template_name,
                {"email": email, "error": "Invalid email or password."},
                status=401,
            )

        if not user.is_email_verified:
            _begin_email_verification(request, user)
            return redirect("Account:verify_email")

        login(request, user)  # rotates the session key (fixation safe)
        if remember:
            request.session.set_expiry(1209600)  # 2 weeks
        else:
            request.session.set_expiry(0)  # expire on browser close

        return redirect(_get_safe_next_url(request) or "Dashboard:dashboard")


class SignUpView(View):
    template_name = "Account/sign_up.html"
    DEFAULT_LEVEL = "A1"
    DEFAULT_DAILY_GOAL = 50

    def get(self, request, *args, **kwargs):
        return render(request, self.template_name, {})

    def post(self, request, *args, **kwargs):
        fullname = (request.POST.get("fullname") or "").strip()
        username = (request.POST.get("username") or "").strip().lower()
        email = (request.POST.get("email") or "").strip().lower()
        password = request.POST.get("password") or ""
        confirm = request.POST.get("confirmPassword") or ""
        context = {"fullname": fullname, "username": username, "email": email}

        if not fullname or not username or not email or not password:
            context["error"] = "Full name, username, email and password are required."
            return render(request, self.template_name, context)

        if password != confirm:
            context["error"] = "Passwords do not match."
            return render(request, self.template_name, context)

        try:
            validate_password(password)
        except ValidationError as error:
            context["error"] = "; ".join(error.messages)
            return render(request, self.template_name, context)

        if User.objects.filter(username__iexact=username).exists():
            context["error"] = "Username already registered."
            return render(request, self.template_name, context)

        existing_email_user = User.objects.filter(email__iexact=email).first()
        if existing_email_user is not None:
            context["error"] = (
                "Email already registered."
                if existing_email_user.is_email_verified
                else "Email already registered. If unverified, sign in to complete verification."
            )
            return render(request, self.template_name, context)

        today = timezone.localdate()

        try:
            # Inner atomic() creates a savepoint so IntegrityError won't break
            # an outer transaction (e.g., TestCase or ATOMIC_REQUESTS).
            with transaction.atomic():
                free_plan = Plan.objects.filter(name="free").first()
                user = User.objects.create_user(
                    email=email,
                    username=username,
                    password=password,
                    full_name=fullname,
                    plan=free_plan,
                    is_active=False,
                    is_email_verified=False,
                    email_verified_at=None,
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
                _, raw_code = EmailVerificationCode.create_for_user(user)
        except IntegrityError:
            context["error"] = "Email or username already registered."
            return render(request, self.template_name, context)
        except ValidationError as error:
            context["error"] = "; ".join(error.messages)
            return render(request, self.template_name, context)

        _send_verification_code(user, raw_code)
        request.session["pending_verification_user_id"] = user.pk
        return redirect("Account:verify_email")


class VerifyEmailView(View):
    template_name = "Account/verify_email.html"

    def _get_pending_user(self, request):
        user_id = request.session.get("pending_verification_user_id")
        if user_id is None:
            return None
        return User.objects.filter(pk=user_id).first()

    def _redirect_for_missing_or_verified_user(self, request, user):
        if user is None:
            request.session.pop("pending_verification_user_id", None)
            return redirect("Account:sign_up")
        if user.is_email_verified:
            request.session.pop("pending_verification_user_id", None)
            return redirect(
                "Dashboard:dashboard" if request.user.is_authenticated else "Account:sign_up"
            )
        return None

    def get(self, request, *args, **kwargs):
        user = self._get_pending_user(request)
        redirect_response = self._redirect_for_missing_or_verified_user(request, user)
        if redirect_response is not None:
            return redirect_response
        return render(request, self.template_name, {"email": user.email})

    def post(self, request, *args, **kwargs):
        user = self._get_pending_user(request)
        redirect_response = self._redirect_for_missing_or_verified_user(request, user)
        if redirect_response is not None:
            return redirect_response

        code = (request.POST.get("code") or "").strip()
        if len(code) != 6 or not code.isdigit():
            return render(
                request,
                self.template_name,
                {"email": user.email, "error": "Enter a valid 6-digit verification code."},
                status=400,
            )

        with transaction.atomic():
            otp = (
                EmailVerificationCode.objects.select_for_update()
                .filter(user=user, is_used=False)
                .order_by("-created_at")
                .first()
            )
            if otp is None:
                return render(
                    request,
                    self.template_name,
                    {
                        "email": user.email,
                        "error": "No active verification code. Please request a new one.",
                    },
                    status=400,
                )

            ok, error = otp.verify(code)
            if not ok:
                return render(
                    request,
                    self.template_name,
                    {"email": user.email, "error": error},
                    status=400,
                )

            user.is_active = True
            user.is_email_verified = True
            user.email_verified_at = timezone.now()
            user.save(update_fields=["is_active", "is_email_verified", "email_verified_at"])
            request.session.pop("pending_verification_user_id", None)
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")

        return redirect("Dashboard:dashboard")


class ResendVerificationCodeView(View):
    template_name = "Account/verify_email.html"

    def post(self, request, *args, **kwargs):
        user_id = request.session.get("pending_verification_user_id")
        if user_id is None:
            return redirect("Account:sign_up")
        user = User.objects.filter(pk=user_id).first()
        if user is None:
            request.session.pop("pending_verification_user_id", None)
            return redirect("Account:sign_up")
        if user.is_email_verified:
            request.session.pop("pending_verification_user_id", None)
            return redirect(
                "Dashboard:dashboard" if request.user.is_authenticated else "Account:sign_up"
            )

        latest_code = (
            EmailVerificationCode.objects.filter(user=user)
            .order_by("-created_at")
            .first()
        )
        if latest_code is not None and timezone.now() - latest_code.created_at < timedelta(seconds=60):
            return render(
                request,
                self.template_name,
                {"email": user.email, "error": "Please wait before requesting another code."},
            )

        _, raw_code = EmailVerificationCode.create_for_user(user)
        _send_verification_code(user, raw_code)
        return render(
            request,
            self.template_name,
            {
                "email": user.email,
                "info": "A new 6-digit verification code has been sent.",
            },
        )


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
        user = User.objects.filter(email__iexact=email).first()
        if user is not None:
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
                "title": "Password reset requested",
                "message": "If an account exists for that email, we have sent a password reset link.",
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
                self.template_name,
                {"uid": uid, "token": token, "error": "Passwords do not match."},
                status=400,
            )

        try:
            validate_password(new_password, user=user)
        except ValidationError as error:
            return render(
                request,
                self.template_name,
                {"uid": uid, "token": token, "error": "; ".join(error.messages)},
                status=400,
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
verify_email = VerifyEmailView.as_view()
resend_verification = ResendVerificationCodeView.as_view()
verify_token = VerifyTokenView.as_view()
reset_password = ResetPasswordView.as_view()