import sqlite3
import time
from contextlib import closing
from pathlib import Path

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.shortcuts import render
from functools import wraps
from urllib.parse import urlencode

from django.contrib.auth import authenticate, login
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View
from functools import wraps

ADMIN_LOGIN_URL = "/DB/"
ADMIN_CONSOLE_URL = "/DB/console/"

ADMIN_GATE_USER_KEY = "admin_gate_user_id"
ADMIN_GATE_TIME_KEY = "admin_gate_verified_at"
ADMIN_GATE_TTL_SECONDS = 15 * 60  # 15 minutes (set to 0 or pop below to ask every single time)


def admin_gate_required(view_func=None, *, login_url_name="Account:admin_login", superuser_only=False, ask_every_time=False):
    """
    Protect any admin function view so it requires fresh admin verification.
    - ask_every_time=False: valid for ADMIN_GATE_TTL_SECONDS (15 mins)
    - ask_every_time=True:  consumes verification on access (asks every visit)
    """
    def decorator(func):
        @wraps(func)
        def wrapper(request, *args, **kwargs):
            user = request.user
            is_admin = user.is_authenticated and user.is_active and (
                user.is_superuser if superuser_only else (user.is_staff or user.is_superuser)
            )

            verified_user_id = request.session.get(ADMIN_GATE_USER_KEY)
            verified_at = request.session.get(ADMIN_GATE_TIME_KEY)
            now_ts = timezone.now().timestamp()

            gate_valid = (
                is_admin
                and verified_user_id == user.pk
                and isinstance(verified_at, (int, float))
                and (now_ts - verified_at) <= ADMIN_GATE_TTL_SECONDS
            )

            if not gate_valid:
                login_url = reverse(login_url_name)
                query = urlencode({"next": request.get_full_path()})
                return redirect(f"{login_url}?{query}")

            if ask_every_time:
                request.session.pop(ADMIN_GATE_USER_KEY, None)
                request.session.pop(ADMIN_GATE_TIME_KEY, None)

            return func(request, *args, **kwargs)

        return wrapper

    return decorator(view_func) if view_func is not None else decorator


MAX_ROWS = 200
TIMEOUT_SECONDS = 3
ALLOWED = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ,
           sqlite3.SQLITE_FUNCTION, 33}  # 33 = recursive query
HIDDEN = {("Account_user", "password"), ("django_session", "session_data"),
          ("django_session", "session_key")}


def authorize(action, arg1, arg2, database, source):
    if action == sqlite3.SQLITE_READ and (arg1, arg2) in HIDDEN:
        return sqlite3.SQLITE_IGNORE  # the column reads as NULL
    return sqlite3.SQLITE_OK if action in ALLOWED else sqlite3.SQLITE_DENY


def connect():
    path = Path(settings.DATABASES["default"]["NAME"]).resolve()
    return sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)


def run_query(sql):
    with closing(connect()) as connection:
        connection.set_authorizer(authorize)
        deadline = time.monotonic() + TIMEOUT_SECONDS
        connection.set_progress_handler(lambda: time.monotonic() > deadline, 1000)
        cursor = connection.execute(sql)
        columns = [column[0] for column in cursor.description or []]
        rows = cursor.fetchmany(MAX_ROWS + 1)
    clean = [[f"<blob {len(v)} bytes>" if isinstance(v, bytes) else v for v in row]
             for row in rows[:MAX_ROWS]]
    return {"columns": columns, "rows": clean, "truncated": len(rows) > MAX_ROWS}


@login_required(login_url="Account:sign_in")
def console(request):
    if not request.user.is_superuser:
        raise PermissionDenied
    if request.method == "POST":
        sql = request.POST.get("sql", "").strip()
        if not sql:
            return JsonResponse({"error": "Write a query first."}, status=400)
        try:
            return JsonResponse(run_query(sql))
        except (sqlite3.Error, sqlite3.Warning, ValueError, OverflowError) as error:
            return JsonResponse({"error": str(error)}, status=400)
    with closing(connect()) as connection:
        tables = [row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    return render(request, "DB/console.html", {"tables": tables})

class AdminLoginView(View):
    """
    Verification gate at /DB/.
    GET  -> shows email/password form
    POST -> verifies admin credentials, sets gate session, redirects to /DB/console/
    """

    template_name = "DB/admin_login.html"  # change to "Account/admin_login.html" if stored there
    superuser_only = True                  # recommended for full DB query access

    def _is_admin(self, user) -> bool:
        if self.superuser_only:
            return user.is_superuser
        return user.is_staff or user.is_superuser

    def get(self, request, *args, **kwargs):
        return render(request, self.template_name, {"email": "", "error": ""})

    def post(self, request, *args, **kwargs):
        email = (request.POST.get("email") or "").strip().lower()
        password = request.POST.get("password") or ""
        context = {"email": email, "error": ""}

        if not email or not password:
            context["error"] = "Email and password are required."
            return render(request, self.template_name, context, status=400)

        user = authenticate(request, username=email, password=password)
        if user is None or not user.is_active:
            context["error"] = "Invalid email or password."
            return render(request, self.template_name, context, status=401)

        if not self._is_admin(user):
            context["error"] = "This account does not have admin permission."
            return render(request, self.template_name, context, status=403)

        # Rotates session key (prevents session fixation)
        login(request, user)
        request.session[ADMIN_GATE_USER_KEY] = user.pk
        request.session[ADMIN_GATE_TIME_KEY] = timezone.now().timestamp()

        return redirect(ADMIN_CONSOLE_URL)


def admin_gate_required(view_func=None, *, superuser_only=True, ask_every_time=False):
    """
    Protect /DB/console/ so only verified admins can access it.
    Unverified requests are redirected straight to /DB/.
    """
    def decorator(func):
        @wraps(func)
        def wrapper(request, *args, **kwargs):
            user = request.user
            is_admin = user.is_authenticated and user.is_active and (
                user.is_superuser if superuser_only else (user.is_staff or user.is_superuser)
            )

            verified_user_id = request.session.get(ADMIN_GATE_USER_KEY)
            verified_at = request.session.get(ADMIN_GATE_TIME_KEY)
            now_ts = timezone.now().timestamp()

            gate_valid = (
                is_admin
                and verified_user_id == user.pk
                and isinstance(verified_at, (int, float))
                and (now_ts - verified_at) <= ADMIN_GATE_TTL_SECONDS
            )

            if not gate_valid:
                return redirect(ADMIN_LOGIN_URL)

            if ask_every_time:
                request.session.pop(ADMIN_GATE_USER_KEY, None)
                request.session.pop(ADMIN_GATE_TIME_KEY, None)

            return func(request, *args, **kwargs)

        return wrapper

    return decorator(view_func) if view_func is not None else decorator


@admin_gate_required(superuser_only=True, ask_every_time=False)
def db_console_view(request):
    # Your DB console logic goes here
    return render(request, "DB/console.html")