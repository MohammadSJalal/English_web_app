import math

from django import forms
from django.core.exceptions import ValidationError
from django.db import transaction

from Account.models import User, username_validator, validate_reserved_username


class UserSettingsForm(forms.Form):
    full_name = forms.CharField(
        max_length=150,
        required=False,
        label="Display Name",
    )
    username = forms.CharField(
        max_length=30,
        required=True,
        label="Public Handle",
    )
    daily_goal = forms.IntegerField(
        min_value=1,
        max_value=1000,
        label="Daily XP Goal",
    )
    base = forms.FloatField(
        min_value=1.1,
        max_value=5.0,
        label="Base",
    )
    prize = forms.FloatField(
        min_value=0.0,
        max_value=5.0,
        label="Prize",
    )
    penalty = forms.FloatField(
        min_value=0.0,
        max_value=5.0,
        label="Penalty",
    )
    max_review = forms.IntegerField(
        min_value=1,
        max_value=200,
        label="Cards per Session",
    )

    def __init__(self, *args, user, profile, user_settings, **kwargs):
        self.user = user
        self.profile = profile
        self.user_settings = user_settings

        kwargs.setdefault("initial", {
            "full_name": user.full_name,
            "username": user.username,
            "daily_goal": profile.daily_goal,
            "base": user_settings.base,
            "prize": user_settings.prize,
            "penalty": user_settings.penalty,
            "max_review": user_settings.max_review,
        })
        super().__init__(*args, **kwargs)

    def _clean_finite(self, field_name: str) -> float:
        value = self.cleaned_data[field_name]
        if not math.isfinite(value):
            raise ValidationError("Please enter a valid finite number.")
        return value

    def clean_full_name(self) -> str:
        return (self.cleaned_data.get("full_name") or "").strip()

    def clean_username(self) -> str:
        value = (self.cleaned_data.get("username") or "").strip().lower()
        username_validator(value)
        validate_reserved_username(value)

        if User.objects.filter(username__iexact=value).exclude(pk=self.user.pk).exists():
            raise ValidationError("This username is already taken.")
        return value

    def clean_base(self) -> float:
        return self._clean_finite("base")

    def clean_prize(self) -> float:
        return self._clean_finite("prize")

    def clean_penalty(self) -> float:
        return self._clean_finite("penalty")

    def save(self):
        data = self.cleaned_data
        with transaction.atomic():
            self.user.full_name = data["full_name"]
            self.user.username = data["username"]
            self.user.save(update_fields=["full_name", "username"])

            self.profile.daily_goal = data["daily_goal"]
            self.profile.save(update_fields=["daily_goal"])

            self.user_settings.base = data["base"]
            self.user_settings.prize = data["prize"]
            self.user_settings.penalty = data["penalty"]
            self.user_settings.max_review = data["max_review"]
            self.user_settings.save(
                update_fields=["base", "prize", "penalty", "max_review"]
            )