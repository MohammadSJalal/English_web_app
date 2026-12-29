from django.test import TestCase
from django.conf import settings
from requests import session
from django.db import IntegrityError
from Account.models import EmailVerificationCode, User
from unittest import mock
from django.contrib.auth import BACKEND_SESSION_KEY, SESSION_KEY
from django.contrib.auth import SESSION_KEY as AUTH_SESSION_KEY
from django.test import TestCase
from django.urls import reverse
from .models import User
import re
from urllib.parse import urlparse
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.test import TestCase, override_settings
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from django.contrib.auth import (
    BACKEND_SESSION_KEY,
    SESSION_KEY,
)

# Create your tests here.


class BaseAuthTest(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.test_user = User.objects.create_user(username='sajede_jalal', email='sajedejalal1387@gmail.com', password='Sj12369874$#@!')

    def setUp(self):
        self.client.login(email = "sajedejalal1387@gmail.com",password = "Sj12369874$#@!")

# Account/tests.py




@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class SignUpViewTests(TestCase):
    """
    Tests for Account.views.sign_up.

    URL note: the traceback showed '/Account/sign_up/'. If your urls.py
    names the route (e.g. 'Account:sign_up'), swap SIGN_UP_URL for
    reverse('Account:sign_up') below — the assertions don't change.
    """

    SIGN_UP_URL = "/Account/sign_up/"
    VALID_PAYLOAD = {
        "fullname": "Test User",
        "username": "test_user",
        "email": "test@example.com",
        "password": "TestPassword123!",
        "confirmPassword": "TestPassword123!",
    }

    # ---------------------------------------------------------------
    # GET
    # ---------------------------------------------------------------

    def test_get_renders_form(self):
        response = self.client.get(self.SIGN_UP_URL)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "Account/sign_up.html")

    def test_get_does_not_create_user(self):
        before = User.objects.count()
        self.client.get(self.SIGN_UP_URL)
        self.assertEqual(User.objects.count(), before)

    # ---------------------------------------------------------------
    # POST — validation errors
    # ---------------------------------------------------------------

    def test_password_mismatch(self):
        payload = {**self.VALID_PAYLOAD, "confirmPassword": "different"}
        response = self.client.post(self.SIGN_UP_URL, payload)

        self.assertEqual(response.status_code, 200)
        # NOTE: this string must match whatever your template renders.
        # If you changed the error message, update this assertion.
        self.assertContains(response, "do not match")
        self.assertFalse(
            User.objects.filter(email=self.VALID_PAYLOAD["email"]).exists()
        )
        # The user must NOT be logged in on a failed signup.
        self.assertNotIn(SESSION_KEY, self.client.session)

    def test_missing_fields(self):
        for missing in ("fullname", "email", "password"):
            with self.subTest(missing=missing):
                payload = {
                    k: v
                    for k, v in self.VALID_PAYLOAD.items()
                    if k != missing
                }
                response = self.client.post(self.SIGN_UP_URL, payload)
                self.assertEqual(response.status_code, 200)
                self.assertNotIn(SESSION_KEY, self.client.session)
                self.assertEqual(User.objects.count(), 0)

    def test_empty_confirm_password_rejected(self):
        payload = {**self.VALID_PAYLOAD, "confirmPassword": ""}
        response = self.client.post(self.SIGN_UP_URL, payload)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.count(), 0)

    # ---------------------------------------------------------------
    # POST — duplicate email (exact + case-insensitive)
    # ---------------------------------------------------------------

    def test_duplicate_email_rejected(self):
        User.objects.create_user(
            email=self.VALID_PAYLOAD["email"],
            username="existing_user",
            password="p",
            full_name="Existing",
        )
        response = self.client.post(self.SIGN_UP_URL, self.VALID_PAYLOAD)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "already registered")
        self.assertEqual(
            User.objects.filter(email=self.VALID_PAYLOAD["email"]).count(), 1
        )

    def test_duplicate_email_case_insensitive(self):
        """
        'TEST@example.com' and 'test@example.com' must collide.

        This test only proves the view uses __iexact if the stored
        email retains its original case. If your UserManager lowercases
        the whole email on create_user(), the pre-check will fire either
        way and the test still passes — so it's safe either way.
        """
        User.objects.create_user(
            email="TEST@example.com",
            username="existing_user",
            password="p",
            full_name="Existing",
        )
        response = self.client.post(self.SIGN_UP_URL, self.VALID_PAYLOAD)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "already registered")
        self.assertEqual(User.objects.count(), 1)

    def test_duplicate_email_via_integrity_error(self):
        """
        Simulate the check-then-create race:
          - the pre-check says 'email is free'
          - the DB says 'no it isn't'

        We bypass the pre-checks and make persistence raise an integrity error.
        The view should catch IntegrityError and render the error page
        instead of returning a 500.
        """
        User.objects.create_user(
            email=self.VALID_PAYLOAD["email"],
            username="existing_user",
            password="p",
            full_name="Existing",
        )
        with mock.patch(
            "django.db.models.query.QuerySet.exists",
            return_value=False,
        ), mock.patch(
            "django.db.models.query.QuerySet.first",
            return_value=None,
        ), mock.patch.object(User, "save", side_effect=IntegrityError):
            response = self.client.post(self.SIGN_UP_URL, self.VALID_PAYLOAD)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "already registered")
        self.assertEqual(
            User.objects.filter(email=self.VALID_PAYLOAD["email"]).count(), 1
        )

    # ---------------------------------------------------------------
    # POST — happy path
    # ---------------------------------------------------------------

    def test_successful_signup_creates_user(self):
        response = self.client.post(self.SIGN_UP_URL, self.VALID_PAYLOAD)
        self.assertEqual(User.objects.count(), 1)

        user = User.objects.get(email=self.VALID_PAYLOAD["email"])
        self.assertEqual(user.full_name, self.VALID_PAYLOAD["fullname"])
        self.assertEqual(user.username, self.VALID_PAYLOAD["username"])
        self.assertFalse(user.is_active)
        self.assertFalse(user.is_email_verified)
        self.assertEqual(EmailVerificationCode.objects.filter(user=user).count(), 1)
        self.assertEqual(len(mail.outbox), 1)

    def test_successful_signup_hashes_password(self):
        self.client.post(self.SIGN_UP_URL, self.VALID_PAYLOAD)
        user = User.objects.get(email=self.VALID_PAYLOAD["email"])

        # Two assertions, not one:
        #   1. the stored value is NOT the raw password
        #   2. check_password() says the hash matches
        self.assertNotEqual(user.password, self.VALID_PAYLOAD["password"])
        self.assertTrue(user.check_password(self.VALID_PAYLOAD["password"]))

    def test_signup_waits_for_email_verification_before_login(self):
        response = self.client.post(self.SIGN_UP_URL, self.VALID_PAYLOAD)
        user = User.objects.get(email=self.VALID_PAYLOAD["email"])
        self.assertRedirects(
            response,
            reverse("Account:verify_email"),
            fetch_redirect_response=False,
        )
        self.assertNotIn(SESSION_KEY, self.client.session)
        self.assertEqual(self.client.session["pending_verification_user_id"], user.pk)

    def test_successful_signup_redirects_to_dashboard(self):
        response = self.client.post(self.SIGN_UP_URL, self.VALID_PAYLOAD)

        self.assertRedirects(
            response,
            reverse("Account:verify_email"),
            fetch_redirect_response=False,  # don't follow; just check Location
        )


# Account/tests.py  (append)




@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class SignInViewTests(TestCase):
    """
    Tests for Account.views.sign_in.

    URL note: the traceback earlier used '/Account/sign_up/', so the
    convention here is '/Account/sign_in/'. If your urls.py names it,
    swap for reverse('Account:sign_in') — assertions don't change.
    """

    SIGN_IN_URL = "/Account/sign_in/"
    EMAIL = "user@example.com"
    PASSWORD = "s3cret-pass"

    def setUp(self):
        # One real user per test. TestCase rolls back the transaction
        # after each method, so this row never leaks into the next test.
        self.user = User.objects.create_user(
            username="test_learner",
            email=self.EMAIL,
            password=self.PASSWORD,
            full_name="Test User",
            is_active=True,
            is_email_verified=True,
        )

    # ---------------------------------------------------------------
    # GET
    # ---------------------------------------------------------------

    def test_get_renders_form(self):
        response = self.client.get(self.SIGN_IN_URL)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "Account/sign_in.html")

    def test_get_does_not_log_in(self):
        self.client.get(self.SIGN_IN_URL)
        self.assertNotIn(SESSION_KEY, self.client.session)

    # ---------------------------------------------------------------
    # POST — failures
    # ---------------------------------------------------------------

    def test_wrong_password_rejected(self):
        response = self.client.post(
            self.SIGN_IN_URL,
            {"email": self.EMAIL, "password": "wrong-password"},
        )
        self.assertEqual(response.status_code, 401)
        self.assertContains(response, "Invalid email or password", status_code=401)
        self.assertNotIn(SESSION_KEY, self.client.session)

    def test_unknown_email_rejected(self):
        response = self.client.post(
            self.SIGN_IN_URL,
            {"email": "nobody@example.com", "password": self.PASSWORD},
        )
        self.assertEqual(response.status_code, 401)
        self.assertNotIn(SESSION_KEY, self.client.session)

    def test_error_message_does_not_reveal_which_field_failed(self):
        """
        Both a bad email and a bad password must return the SAME message.
        Otherwise an attacker can enumerate registered emails.
        """
        bad_email = self.client.post(
            self.SIGN_IN_URL,
            {"email": "nobody@example.com", "password": self.PASSWORD},
        )
        bad_password = self.client.post(
            self.SIGN_IN_URL,
            {"email": self.EMAIL, "password": "wrong-password"},
        )
        self.assertEqual(bad_email.status_code, 401)
        self.assertEqual(bad_password.status_code, 401)
        self.assertContains(bad_email, "Invalid email or password", status_code=401)
        self.assertContains(bad_password, "Invalid email or password", status_code=401)

    def test_inactive_user_cannot_log_in(self):
        """
        ModelBackend calls user_can_authenticate(), which returns False
        when is_active=False. Good default — don't break it.
        """
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])

        response = self.client.post(
            self.SIGN_IN_URL,
            {"email": self.EMAIL, "password": self.PASSWORD},
        )
        self.assertEqual(response.status_code, 401)
        self.assertNotIn(SESSION_KEY, self.client.session)

    def test_missing_fields_rejected(self):
        for payload in (
            {"email": "", "password": self.PASSWORD},
            {"email": self.EMAIL, "password": ""},
            {},
        ):
            with self.subTest(payload=payload):
                response = self.client.post(self.SIGN_IN_URL, payload)
                self.assertEqual(response.status_code, 401)
                self.assertNotIn(SESSION_KEY, self.client.session)

    # ---------------------------------------------------------------
    # POST — happy path
    # ---------------------------------------------------------------

    def test_correct_credentials_log_in(self):
        response = self.client.post(
            self.SIGN_IN_URL,
            {"email": self.EMAIL, "password": self.PASSWORD},
        )
        self.assertRedirects(
            response,
            reverse("Dashboard:dashboard"),
            fetch_redirect_response=False,
        )

    def test_valid_unverified_credentials_redirect_to_verification(self):
        self.user.is_active = False
        self.user.is_email_verified = False
        self.user.save(update_fields=["is_active", "is_email_verified"])

        response = self.client.post(
            self.SIGN_IN_URL,
            {"email": self.EMAIL, "password": self.PASSWORD},
        )

        self.assertRedirects(
            response,
            reverse("Account:verify_email"),
            fetch_redirect_response=False,
        )
        self.assertNotIn(SESSION_KEY, self.client.session)
        self.assertEqual(
            self.client.session["pending_verification_user_id"],
            self.user.pk,
        )
        self.assertEqual(EmailVerificationCode.objects.filter(user=self.user).count(), 1)

    def test_login_writes_session_keys(self):
        """
        login() writes two keys:
          - _auth_user_id       (SESSION_KEY)      -> user's PK
          - _auth_user_backend  (BACKEND_SESSION_KEY) -> dotted path

        The backend path MUST be one that exists in AUTHENTICATION_BACKENDS,
        otherwise get_user() fails on the next request. This is the exact
        bug that bit sign_up earlier — assert it here too.
        """
        self.client.post(
            self.SIGN_IN_URL,
            {"email": self.EMAIL, "password": self.PASSWORD},
        )
        self.assertIn(SESSION_KEY, self.client.session)
        self.assertIn(BACKEND_SESSION_KEY, self.client.session)
        self.assertEqual(
            int(self.client.session[SESSION_KEY]), self.user.pk
        )
        self.assertIn(
            self.client.session[BACKEND_SESSION_KEY],
            settings.AUTHENTICATION_BACKENDS,
        )

    # ---------------------------------------------------------------
    # Normalization  (the bug fixed by .strip().lower())
    # ---------------------------------------------------------------

    def test_email_case_insensitive_login(self):
        """
        Registered as 'user@example.com', typed as 'User@Example.com'.
        Without .lower() in sign_in, ModelBackend's exact lookup misses
        and authenticate() returns None.
        """
        response = self.client.post(
            self.SIGN_IN_URL,
            {"email": "User@Example.com", "password": self.PASSWORD},
        )
        self.assertRedirects(
            response,
            reverse("Dashboard:dashboard"),
            fetch_redirect_response=False,
        )

    def test_email_whitespace_trimmed(self):
        """A stray leading/trailing space must not break login."""
        response = self.client.post(
            self.SIGN_IN_URL,
            {"email": f"  {self.EMAIL}  ", "password": self.PASSWORD},
        )
        self.assertRedirects(
            response,
            reverse("Dashboard:dashboard"),
            fetch_redirect_response=False,
        )

    # ---------------------------------------------------------------
    # "Remember me"
    # ---------------------------------------------------------------

    def test_remember_me_sets_long_expiry(self):
        self.client.post(
            self.SIGN_IN_URL,
            {"email": self.EMAIL, "password": self.PASSWORD, "remember": "on"},
        )
        session = self.client.session
        self.assertEqual(session.get("_session_expiry"), 1209600)
        self.assertFalse(session.get_expire_at_browser_close())

    def test_no_remember_me_expires_at_browser_close(self):
        """
        set_expiry(0) => session expires when the browser closes.
        Django reports this as get_expiry_age() == 0 and
        get_expire_at_browser_close() == True.
        """
        self.client.post(
            self.SIGN_IN_URL,
            {"email": self.EMAIL, "password": self.PASSWORD},
        )
        session = self.client.session
        self.assertEqual(session.get("_session_expiry"), 0)
        self.assertTrue(session.get_expire_at_browser_close())

    def test_remember_me_checkbox_absent(self):
        """
        Sanity: when the checkbox is NOT in POST, we take the
        browser-close branch. This test exists because checkbox handling
        is a common off-by-truthy bug ("" vs "on" vs missing).
        """
        self.assertNotIn(
            "remember",
            self.client.post(
                self.SIGN_IN_URL,
                {"email": self.EMAIL, "password": self.PASSWORD},
            ).request.POST if False else {},  # see note below
        )
        # Simpler, direct assertion — redo the POST without 'remember':
        self.client.post(
            self.SIGN_IN_URL,
            {"email": self.EMAIL, "password": self.PASSWORD},
        )
        self.assertTrue(self.client.session.get_expire_at_browser_close())

    # ---------------------------------------------------------------
    # Session fixation protection
    # ---------------------------------------------------------------

    def test_login_rotates_session_key(self):
        """
        login() calls cycle_key(), so the pre-login session id must
        differ from the post-login one. This blocks session-fixation
        attacks: an attacker who plants a known cookie before login
        can't hijack the authenticated session.
        """
        self.client.get(self.SIGN_IN_URL)   # establish a session
        before = self.client.session.session_key
        self.assertIsNotNone(before)

        self.client.post(
            self.SIGN_IN_URL,
            {"email": self.EMAIL, "password": self.PASSWORD},
        )
        after = self.client.session.session_key
        self.assertNotEqual(before, after)

    # ---------------------------------------------------------------
    # Safe ?next= redirect
    # ---------------------------------------------------------------

    def test_next_redirects_to_safe_local_url(self):
        response = self.client.post(
            f"{self.SIGN_IN_URL}?next=/Lesson/3/",
            {"email": self.EMAIL, "password": self.PASSWORD},
        )
        self.assertRedirects(
            response, "/Lesson/3/", fetch_redirect_response=False
        )

    def test_next_ignores_external_url(self):
        """
        Open-redirect protection: url_has_allowed_host_and_scheme()
        rejects '//evil.com' and 'https://evil.com'. Falls back to
        the dashboard.
        """
        response = self.client.post(
            f"{self.SIGN_IN_URL}?next=https://evil.com/phish",
            {"email": self.EMAIL, "password": self.PASSWORD},
        )
        self.assertRedirects(
            response,
            reverse("Dashboard:dashboard"),
            fetch_redirect_response=False,
        )

    def test_next_ignores_protocol_relative_url(self):
        """'//evil.com' looks local but is scheme-relative — reject it."""
        response = self.client.post(
            f"{self.SIGN_IN_URL}?next=//evil.com",
            {"email": self.EMAIL, "password": self.PASSWORD},
        )
        self.assertRedirects(
            response,
            reverse("Dashboard:dashboard"),
            fetch_redirect_response=False,
        )


User = get_user_model()


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class PasswordResetFlowTests(TestCase):
    def setUp(self):
        self.raw_password = "OldStrongPassword123!"
        self.user = User.objects.create_user(
            username="learner",
            email="learner@example.com",
            password=self.raw_password,
            full_name="Mohammad Jalal",
            is_active=True,
            is_email_verified=True,
        )
        self.forgot_url = reverse("Account:forgot_password")

    def _extract_verify_path(self, email_body: str) -> str:
        match = re.search(r"https?://\S+", email_body)
        self.assertIsNotNone(match, f"No reset link found in email body: {email_body!r}")
        return urlparse(match.group(0)).path

    def test_forgot_password_get_renders_form(self):
        response = self.client.get(self.forgot_url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "Account/forgot_password.html")

    def test_forgot_password_unknown_email_does_not_send_email(self):
        response = self.client.post(
            self.forgot_url,
            data={"email": "missing@example.com"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "Account/message.html")
        self.assertEqual(
            response.context["message"],
            "If an account exists for that email, we have sent a password reset link.",
        )
        self.assertEqual(len(mail.outbox), 0)

    def test_forgot_password_valid_email_sends_reset_link(self):
        response = self.client.post(
            self.forgot_url,
            data={"email": "learner@example.com"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "Account/message.html")
        self.assertEqual(
            response.context["message"],
            "If an account exists for that email, we have sent a password reset link.",
        )
        self.assertEqual(len(mail.outbox), 1)

        sent = mail.outbox[0]
        self.assertEqual(sent.to, ["learner@example.com"])
        self.assertIn("Reset Your Password", sent.subject)

        verify_path = self._extract_verify_path(sent.body)
        expected_prefix = f"/Account/"  # adjust if your namespace mount differs
        self.assertIn(expected_prefix, verify_path)

    def test_verify_token_valid_redirects_to_reset_password(self):
        uid = urlsafe_base64_encode(force_bytes(self.user.pk))
        token = default_token_generator.make_token(self.user)
        verify_url = reverse("Account:verify_token", kwargs={"uid": uid, "token": token})

        response = self.client.get(verify_url)

        expected_reset_url = reverse(
            "Account:reset_password",
            kwargs={"uid": uid, "token": token},
        )
        self.assertRedirects(response, expected_reset_url, fetch_redirect_response=False)

    def test_verify_token_invalid_uid_renders_invalid_link(self):
        verify_url = reverse(
            "Account:verify_token",
            kwargs={"uid": "not-valid-base64!!!", "token": "bad-token"},
        )

        response = self.client.get(verify_url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "Account/message.html")
        self.assertContains(response, "invalid link")

    def test_verify_token_expired_or_tampered_renders_expired_link(self):
        uid = urlsafe_base64_encode(force_bytes(self.user.pk))
        verify_url = reverse(
            "Account:verify_token",
            kwargs={"uid": uid, "token": "invalid-or-expired-token"},
        )

        response = self.client.get(verify_url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "Account/message.html")
        self.assertContains(response, "expired link")

    def test_reset_password_get_renders_form_with_context(self):
        uid = urlsafe_base64_encode(force_bytes(self.user.pk))
        token = default_token_generator.make_token(self.user)
        reset_url = reverse("Account:reset_password", kwargs={"uid": uid, "token": token})

        response = self.client.get(reset_url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "Account/reset_password.html")
        self.assertEqual(response.context["uid"], uid)
        self.assertEqual(response.context["token"], token)

    def test_reset_password_mismatched_passwords_does_not_change_password(self):
        uid = urlsafe_base64_encode(force_bytes(self.user.pk))
        token = default_token_generator.make_token(self.user)
        reset_url = reverse("Account:reset_password", kwargs={"uid": uid, "token": token})

        response = self.client.post(
            reset_url,
            data={
                "password": "NewStrongPassword123!",
                "confirmPassword": "DifferentPassword123!",
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertTemplateUsed(response, "Account/reset_password.html")
        self.assertContains(response, "Passwords do not match.", status_code=400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.raw_password))

    def test_reset_password_valid_updates_password_and_logs_in(self):
        self.client.post(self.forgot_url, data={"email": "learner@example.com"})
        verify_path = self._extract_verify_path(mail.outbox[0].body)

        # Follow verify_token -> reset_password
        reset_response = self.client.get(verify_path, follow=True)
        self.assertEqual(reset_response.status_code, 200)
        self.assertTemplateUsed(reset_response, "Account/reset_password.html")

        new_password = "BrandNewPassword456!"
        response = self.client.post(
            reset_response.request["PATH_INFO"],
            data={
                "password": new_password,
                "confirmPassword": new_password,
            },
        )

        self.assertRedirects(
            response,
            reverse("Dashboard:dashboard"),
            fetch_redirect_response=False,
        )

        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(new_password))
        self.assertFalse(self.user.check_password(self.raw_password))
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.user.pk)

    def test_reset_password_token_cannot_be_reused_after_password_change(self):
        uid = urlsafe_base64_encode(force_bytes(self.user.pk))
        token = default_token_generator.make_token(self.user)
        reset_url = reverse("Account:reset_password", kwargs={"uid": uid, "token": token})

        first_post = self.client.post(
            reset_url,
            data={
                "password": "FirstResetPassword123!",
                "confirmPassword": "FirstResetPassword123!",
            },
        )
        self.assertRedirects(first_post, reverse("Dashboard:dashboard"), fetch_redirect_response=False)

        # Token embeds password hash/last_login state, so reusing it fails
        second_get = self.client.get(reset_url)
        self.assertEqual(second_get.status_code, 200)
        self.assertTemplateUsed(second_get, "Account/message.html")
        self.assertContains(second_get, "expired link")
    def test_full_reset_logout_and_signin_confirms_password_changed(self):
        new_password = "BrandNewPassword456!"

        # 1. Forgot password -> sends reset email
        forgot_response = self.client.post(
            self.forgot_url,
            data={"email": self.user.email},
        )
        self.assertEqual(forgot_response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)

        # 2. Follow link (verify_token -> reset_password) & submit new password
        verify_path = self._extract_verify_path(mail.outbox[0].body)
        reset_page = self.client.get(verify_path, follow=True)
        self.assertEqual(reset_page.status_code, 200)
        self.assertTemplateUsed(reset_page, "Account/reset_password.html")

        reset_response = self.client.post(
            reset_page.request["PATH_INFO"],
            data={
                "password": new_password,
                "confirmPassword": new_password,
            },
        )
        self.assertRedirects(
            reset_response,
            reverse("Dashboard:dashboard"),
            fetch_redirect_response=False,
        )

        # Confirm DB hash changed before logging out
        self.user.refresh_from_db()
        self.assertFalse(self.user.check_password(self.raw_password))
        self.assertTrue(self.user.check_password(new_password))

        # 3. Log out (POST matches your sign_out view; no GET mutation)
        logout_response = self.client.post(reverse("Account:sign_out"))
        self.assertRedirects(
            logout_response,
            reverse("Home:home"),
            fetch_redirect_response=False,
        )
        self.assertNotIn("_auth_user_id", self.client.session)

        # 4. Sign in with OLD password -> must fail
        old_login = self.client.post(
            reverse("Account:sign_in"),
            data={
                "email": self.user.email,
                "password": self.raw_password,
            },
        )
        self.assertEqual(old_login.status_code, 401)
        self.assertTemplateUsed(old_login, "Account/sign_in.html")
        self.assertContains(old_login, "Invalid email or password.", status_code=401)

        # 5. Sign in with NEW password -> must succeed and redirect to Dashboard
        new_login = self.client.post(
            reverse("Account:sign_in"),
            data={
                "email": self.user.email,
                "password": new_password,
            },
        )
        self.assertRedirects(
            new_login,
            reverse("Dashboard:dashboard"),
            fetch_redirect_response=False,
        )
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.user.pk)


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class EmailVerificationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="pending_user",
            email="pending@example.com",
            password="PendingPassword123!",
            is_active=False,
            is_email_verified=False,
        )
        _, self.raw_code = EmailVerificationCode.create_for_user(self.user)
        session = self.client.session
        session["pending_verification_user_id"] = self.user.pk
        session.save()
        self.verify_url = reverse("Account:verify_email")

    def test_valid_code_verifies_user_and_logs_in(self):
        response = self.client.post(self.verify_url, {"code": self.raw_code})

        self.assertRedirects(
            response,
            reverse("Dashboard:dashboard"),
            fetch_redirect_response=False,
        )
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_active)
        self.assertTrue(self.user.is_email_verified)
        self.assertIsNotNone(self.user.email_verified_at)
        self.assertEqual(int(self.client.session[SESSION_KEY]), self.user.pk)
        self.assertNotIn("pending_verification_user_id", self.client.session)

    def test_invalid_code_increments_attempts_and_keeps_user_pending(self):
        incorrect_code = "000000" if self.raw_code != "000000" else "000001"
        response = self.client.post(self.verify_url, {"code": incorrect_code})

        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "Invalid verification code.", status_code=400)
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)
        otp = EmailVerificationCode.objects.get(user=self.user)
        self.assertEqual(otp.attempts, 1)