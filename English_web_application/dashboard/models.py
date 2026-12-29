from django.conf import settings
from django.db import models
from django.core.validators import MaxValueValidator, MinValueValidator

class UserProfile(models.Model):
    LEVEL_CHOICES = [
        ("A1", "A1"),
        ("A2", "A2"),
        ("B1", "B1"),
        ("B2", "B2"),
        ("C1", "C1"),
        ("C2", "C2"),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    is_premium = models.BooleanField(default=False)
    total_minutes = models.PositiveIntegerField(default=0)
    xp = models.PositiveIntegerField(default=0)
    streak = models.PositiveIntegerField(default=0)
    level = models.CharField(max_length=2, choices=LEVEL_CHOICES, default="A1")
    daily_goal = models.PositiveIntegerField(default=50)
    last_active_date = models.DateField(null=True, blank=True)

    @property
    def hours_spent(self) -> float:
        return round(self.total_minutes / 60, 1)

    def __str__(self) -> str:
        return f"{self.user} ({self.level} · {self.xp} XP)"


class Activity(models.Model):
    """Daily activity log (schema ready; tracking logic will be added later)."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="activities",
    )
    date = models.DateField()
    xp_earned = models.PositiveIntegerField(default=0)
    minutes_spent = models.PositiveIntegerField(default=0)
    words_reviewed = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-date"]
        verbose_name_plural = "Activities"
        constraints = [
            models.UniqueConstraint(
                fields=["user", "date"],
                name="unique_user_activity_date",
            )
        ]
        indexes = [
            models.Index(fields=["user", "date"]),
        ]

    def __str__(self) -> str:
        return f"{self.user} · {self.date} ({self.xp_earned} XP)"


class UserSettings(models.Model):
    """User-editable learning preferences (separate from plan entitlements)."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="settings",
    )

    # Leitner formula: days = clamp(base ** (count + prize / count - penalty), 1, 365)
    base = models.FloatField(
        default=2.0,
        validators=[MinValueValidator(1.1), MaxValueValidator(5.0)],
    )
    prize = models.FloatField(
        default=1.0,
        validators=[MinValueValidator(0.0), MaxValueValidator(5.0)],
    )
    penalty = models.FloatField(
        default=1.0,
        validators=[MinValueValidator(0.0), MaxValueValidator(5.0)],
    )

    max_review = models.PositiveIntegerField(
        default=20,
        validators=[MinValueValidator(1), MaxValueValidator(200)],
    )

    def __str__(self) -> str:
        return f"Settings({self.user})"
