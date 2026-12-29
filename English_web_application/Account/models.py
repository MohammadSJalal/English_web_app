import hashlib
import hmac
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone

RESERVED_USERNAMES = frozenset({
    "admin",
    "administrator",
    "api",
    "dashboard",
    "db",
    "home",
    "lesson",
    "lessons",
    "linguaneon",
    "root",
    "settings",
    "support",
    "system",
    "translator",
    "vocabulary",
})

username_validator = RegexValidator(
    regex=r"^[a-z0-9_]{3,30}$",
    message="Username must be 3–30 characters using only lowercase letters, numbers, and underscores.",
)


def validate_reserved_username(value):
    if value and value.strip().lower() in RESERVED_USERNAMES:
        raise ValidationError("This username is reserved. Please choose another.")


class Plan(models.Model):
    """Subscription tier & entitlements (e.g., Free vs Premium)."""

    name = models.CharField(max_length=30, unique=True)       # e.g. "free", "premium"
    display_name = models.CharField(max_length=50)            # e.g. "Free", "Premium"
    is_paid = models.BooleanField(default=False)
    vocab_limit = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Max saved words. Leave blank for unlimited.",
    )
    can_access_lessons = models.BooleanField(default=False)
    activity_history_days = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Visible activity history in days. Leave blank for all days.",
    )

    def __str__(self):
        return self.display_name


class UserManager(BaseUserManager):
    def create_user(self, email, username, password=None, **extra_fields):
        if not email or not email.strip():
            raise ValueError("User must have an email.")
        if not username or not username.strip():
            raise ValueError("User must have a username.")

        email = self.normalize_email(email).strip().lower()
        username = username.strip().lower()

        user = self.model(email=email, username=username, **extra_fields)
        user.set_password(password)
        user.full_clean(exclude=["password"])
        user.save(using=self._db)
        return user

    def create_superuser(self, email, username, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        extra_fields.setdefault("is_email_verified", True)
        extra_fields.setdefault("email_verified_at", timezone.now())
        return self.create_user(email, username, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField(unique=True)
    username = models.CharField(
        max_length=30,
        unique=True,  # DB-level UNIQUE constraint
        validators=[username_validator, validate_reserved_username],
        help_text="Required unique public handle (e.g. ali_r).",
    )
    full_name = models.CharField(max_length=150, blank=True)

    # Plan / Premium FK (PROTECT prevents deleting a plan that still has users)
    plan = models.ForeignKey(
        Plan,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="users",
    )
    premium_until = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Expiry timestamp for paid plans. Leave blank for no expiry.",
    )

    # Two-step email verification state
    is_email_verified = models.BooleanField(default=False)
    email_verified_at = models.DateTimeField(null=True, blank=True)
    date_joined = models.DateTimeField(default=timezone.now)

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)

    objects = UserManager()
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]  # createsuperuser will ask for username too

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(username=""),
                name="user_username_not_empty",
            )
        ]

    @property
    def is_premium(self) -> bool:
        if not self.plan or not self.plan.is_paid:
            return False
        if self.premium_until is None:
            return True
        return self.premium_until > timezone.now()

    def save(self, *args, **kwargs):
        if self.email:
            self.email = self.email.strip().lower()
        if self.username is None or not self.username.strip():
            raise ValueError("Username is required.")
        self.username = self.username.strip().lower()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.email


class EmailVerificationCode(models.Model):
    """6-digit OTP code with a 5-minute TTL and brute-force attempt limit."""

    TTL_MINUTES = 5
    MAX_ATTEMPTS = 5

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="verification_codes",
    )
    code_hash = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    is_used = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "is_used", "expires_at"]),
        ]

    @staticmethod
    def hash_code(raw_code: str) -> str:
        return hmac.new(
            settings.SECRET_KEY.encode("utf-8"),
            raw_code.strip().encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    @classmethod
    def create_for_user(cls, user) -> tuple["EmailVerificationCode", str]:
        """Invalidate old unused codes and issue a fresh 6-digit code valid for 5 minutes."""
        cls.objects.filter(user=user, is_used=False).update(is_used=True)

        raw_code = f"{secrets.randbelow(1_000_000):06d}"
        obj = cls.objects.create(
            user=user,
            code_hash=cls.hash_code(raw_code),
            expires_at=timezone.now() + timedelta(minutes=cls.TTL_MINUTES),
        )
        return obj, raw_code

    def is_expired(self) -> bool:
        return timezone.now() >= self.expires_at

    def verify(self, raw_code: str) -> tuple[bool, str | None]:
        """
        Validate a user-submitted 6-digit code.
        Wrap caller in transaction.atomic() + select_for_update() in views.
        Returns (ok, error_message).
        """
        if self.is_used:
            return False, "This code has already been used."
        if self.is_expired():
            self.is_used = True
            self.save(update_fields=["is_used"])
            return False, "This code has expired. Please request a new one."
        if self.attempts >= self.MAX_ATTEMPTS:
            self.is_used = True
            self.save(update_fields=["is_used"])
            return False, "Too many wrong attempts. Please request a new code."

        expected = self.code_hash
        submitted = self.hash_code(raw_code or "")
        if not hmac.compare_digest(expected, submitted):
            self.attempts += 1
            fields = ["attempts"]
            if self.attempts >= self.MAX_ATTEMPTS:
                self.is_used = True
                fields.append("is_used")
            self.save(update_fields=fields)
            return False, "Invalid verification code."

        self.is_used = True
        self.save(update_fields=["is_used"])
        return True, None

    def __str__(self):
        return f"OTP({self.user} · expires {self.expires_at})"