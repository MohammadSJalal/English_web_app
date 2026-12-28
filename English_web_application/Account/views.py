from base64 import urlsafe_b64decode , urlsafe_b64encode
from django.utils.http import url_has_allowed_host_and_scheme, urlsafe_base64_encode, urlsafe_base64_decode
from django.shortcuts import render,redirect
from django.contrib.auth import login , authenticate , logout
from django.contrib.auth.tokens import default_token_generator
from django.utils.encoding import force_str,force_bytes
from django.core.mail import send_mail
from django.contrib.auth import get_user_model
from django.conf import settings
from django.db import IntegrityError ,transaction
from .models import User
from django.urls import reverse
from django.views.decorators.http import require_http_methods
import json


def sign_in(request):
    if request.method == "POST":

        # Normalize the same way sign_up stores it, otherwise
        # "Test@Example.com" at login won't match "test@example.com".
        email = (request.POST.get("email") or "").strip().lower()
        password = request.POST.get("password") or ""
        User = get_user_model()

        normalized_email = User.objects.normalize_email(email).strip()

        # Case-insensitive check (recommended for emails)
        exists = User.objects.filter(email__iexact=normalized_email).exists()
        if not exists:
            return render (request,
                           "Account/message.html",
                           {"title":"email not found","message":"the email does not exists"})
        # Checkbox is present (value "on") when checked, absent otherwise.
        remember = request.POST.get("remember") is not None

        # username=email, not email=email: ModelBackend maps `username`
        # through USERNAME_FIELD, so this works whatever USERNAME_FIELD is.
        user = authenticate(request, username=email, password=password)
        context = dict()
        if user is not None:
            login(request, user)  # rotates the session key (fixation safe)
            if remember:
                # 1209600 s = 2 weeks. (64800 was 18 hours — likely a typo.)
                request.session.set_expiry(1209600)
            else:
                request.session.set_expiry(0)  # expire at browser close

            next_url = request.POST.get("next") or request.GET.get("next")
            if next_url and url_has_allowed_host_and_scheme(
                next_url,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            ):
                return redirect(next_url)
            return redirect("Dashboard:dashboard")
        
        return render(
            request,
            "Account/message.html",
            {"title": "Invalid email or password.","message":"password or email is invalid"},
        )

    return render(request, "Account/sign_in.html")


def sign_up(request):
    context = {}

    if request.method != "POST":
        return render(request, "Account/sign_up.html", context)

    fullname = (request.POST.get("fullname") or "").strip()
    email    = (request.POST.get("email")    or "").strip().lower()
    password =  request.POST.get("password")         or ""
    confirm  =  request.POST.get("confirmPassword")  or ""

    if not fullname or not email or not password:
        context["error"] = "Full name, email and password are required."
        return render(request, "Account/sign_up.html", context)

    if password != confirm:
        context["error"] = "Passwords do not match."
        return render(request, "Account/sign_up.html", context)

    if User.objects.filter(email__iexact=email).exists():
        context["error"] = "Email already registered."
        return render(request, "Account/sign_up.html", context)

    try:
        # Inner atomic() creates a savepoint. If create_user() raises
        # IntegrityError, only this savepoint rolls back — the outer
        # transaction (a TestCase's, or ATOMIC_REQUESTS') stays usable.
        with transaction.atomic():
            user = User.objects.create_user(
                email=email,
                password=password,
                full_name=fullname,
            )
    except IntegrityError:
        context["error"] = "Email already registered."
        return render(request, "Account/sign_up.html", context)

    authenticated_user = authenticate(
        request,
        username=email,
        password=password,
    )
    if authenticated_user is None:
        context["error"] = "Could not sign you in. Please try again."
        return render(request, "Account/sign_up.html", context)

    login(request, authenticated_user)

    next_url = request.POST.get("next") or request.GET.get("next")
    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(next_url)
    return redirect("Dashboard:dashboard")

# Account/views.py

from django.contrib.auth import logout
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods


@require_http_methods(["GET", "POST"])
def sign_out(request):
    if request.method == "GET":
        # Never mutate auth state on GET: an <img src="/Account/sign_out/">
        # on a third-party page would otherwise log the user out (CSRF).
        # Render a confirmation page whose form POSTs back here.
        return render(request, "Account/sign_out.html")

    logout(request)   # flushes the session: data cleared + key rotated

    # Optional: honor a safe ?next= target, fall back to Home otherwise.
    next_url = request.POST.get("next") or request.GET.get("next")
    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(next_url)
    return redirect("Home:home")

def forgot_password(request):
    if request.method == "POST":
        email = request.POST.get("email")
        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            context = {
                "title": "user doesn't exist",
                "message": "this email hasn't signed up",
            }
            return render(request, "Account/message.html", context)
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = default_token_generator.make_token(user)

        verify_url = request.build_absolute_uri(
            reverse("Account:verify_token", kwargs={"uid": uid, "token": token})
        )

        send_mail(
            "Reset Your Password",
            f"Click this secure link to reset your password: {verify_url}",
            "noreply@example.com",
            [user.email],
        )

        context = {
            "title": "success message",
            "message": (
                "we sent a reset password link to your account. "
                "click it and reset your password. "
                "notice it may be stuck in your spam folder."
            ),
        }
        return render(request, "Account/message.html", context)

    return render(request, "Account/forgot_password.html")

def reset_password(request, uid, token):
    try:
        pk = force_str(urlsafe_base64_decode(uid))
        user = User.objects.get(pk=pk)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        return render(
            request,
            "Account/message.html",
            {
                "title": "invalid link",
                "message": "something went wrong with your link.",
            },
        )

    if not default_token_generator.check_token(user, token):
        return render(
            request,
            "Account/message.html",
            {
                "title": "expired link",
                "message": "your reset link has expired. please request a new one.",
            },
        )

    if request.method == "POST":
        new_password = request.POST.get("password")
        confirm_password = request.POST.get("confirmPassword")

        if new_password != confirm_password:
            return render(
                request,
                "Account/message.html",
                {
                    "title": "passwords don't match",
                    "message": "this password does not match"
                },
            )
        print(new_password)
        print(confirm_password)
        user.set_password(new_password)
        user.save()  # ← this was missing
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        return redirect("Dashboard:dashboard")

    return render(
        request,
        "Account/reset_password.html",
        {"uid": uid, "token": token},
    )


def verify_token(request, uid, token):
    try:
        pk = force_str(urlsafe_base64_decode(uid))
        user = User.objects.get(pk=pk)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        return render(
            request,
            "Account/message.html",
            {
                "title": "invalid link",
                "message": "this link is invalid. please request a new reset link.",
            },
        )

    if default_token_generator.check_token(user, token):
        return redirect("Account:reset_password", uid=uid, token=token)

    return render(
        request,
        "Account/message.html",
        {
            "title": "expired link",
            "message": "that link has expired. please request a new one.",
        },
    )


