from datetime import timedelta
from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from Account.models import Plan
from Vocabulary.scheduling import MAX_INTERVAL_DAYS, MIN_INTERVAL_DAYS, compute_next_review
from .forms import UserSettingsForm
from .models import UserProfile, UserSettings
from .permissions import FREE_HISTORY_DAYS, FREE_VOCAB_LIMIT, get_user_limits

User = get_user_model()


class UserSettingsModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="settings@example.com",
            username="settings_user",
            password="StrongPassword123!",
            full_name="Settings User",
        )

    def test_defaults(self):
        s = UserSettings.objects.create(user=self.user)
        self.assertEqual(s.base, 2.0)
        self.assertEqual(s.prize, 1.0)
        self.assertEqual(s.penalty, 1.0)
        self.assertEqual(s.max_review, 20)

    def test_validation_rejects_out_of_range_values(self):
        for kwargs in (
            {"base": 10.0},
            {"base": -1.0},
            {"base": 0.5},
            {"prize": -0.1},
            {"prize": 5.5},
            {"penalty": -1.0},
            {"penalty": 6.0},
            {"max_review": 0},
            {"max_review": 201},
        ):
            s = UserSettings(user=self.user, **kwargs)
            with self.assertRaises(ValidationError, msg=f"Should reject {kwargs}"):
                s.full_clean()


class SchedulingTests(TestCase):
    def setUp(self):
        self.today = timezone.localdate()
        self.defaults = SimpleNamespace(base=2.0, prize=1.0, penalty=1.0)

    def test_default_formula_matches_existing_leitner_math(self):
        new_count, next_date = compute_next_review(
            SimpleNamespace(count=0), True, self.defaults, self.today
        )
        self.assertEqual(new_count, 1)
        self.assertEqual(next_date, self.today + timedelta(days=2))  # 2**1

        new_count, next_date = compute_next_review(
            SimpleNamespace(count=3), False, self.defaults, self.today
        )
        self.assertEqual(new_count, 2)
        self.assertEqual(next_date, self.today + timedelta(days=4))  # 2**2

        new_count, next_date = compute_next_review(
            SimpleNamespace(count=0), False, self.defaults, self.today
        )
        self.assertEqual(new_count, 0)
        self.assertEqual(next_date, self.today + timedelta(days=1))  # 2**0

    def test_clamps_extreme_high_and_overflow_values(self):
        huge = SimpleNamespace(base=5.0, prize=5.0, penalty=1.0)
        new_count, next_date = compute_next_review(
            SimpleNamespace(count=7), True, huge, self.today
        )
        self.assertEqual(new_count, 8)
        self.assertEqual(next_date, self.today + timedelta(days=MAX_INTERVAL_DAYS))

        overflow = SimpleNamespace(base=10.0, prize=400.0, penalty=1.0)
        _, next_date = compute_next_review(
            SimpleNamespace(count=5), True, overflow, self.today
        )
        self.assertEqual(next_date, self.today + timedelta(days=MAX_INTERVAL_DAYS))

    def test_clamps_minimum_interval_to_one_day(self):
        tiny = SimpleNamespace(base=0.2, prize=2.0, penalty=1.0)
        _, next_date = compute_next_review(
            SimpleNamespace(count=3), True, tiny, self.today
        )
        self.assertEqual(next_date, self.today + timedelta(days=MIN_INTERVAL_DAYS))

    def test_handles_fractional_exponents(self):
        custom = SimpleNamespace(base=2.0, prize=2.5, penalty=0.5)
        # 2 ** 2.5 = 5.656... -> rounds to 6 days
        _, next_date = compute_next_review(
            SimpleNamespace(count=0), True, custom, self.today
        )
        self.assertEqual(next_date, self.today + timedelta(days=6))


class EntitlementsTests(TestCase):
    def setUp(self):
        self.free_plan = Plan.objects.create(
            name="free",
            display_name="Free",
            is_paid=False,
            vocab_limit=500,
            can_access_lessons=False,
            activity_history_days=7,
        )
        self.premium_plan = Plan.objects.create(
            name="premium",
            display_name="Premium",
            is_paid=True,
            vocab_limit=None,
            can_access_lessons=True,
            activity_history_days=None,
        )

    def test_no_plan_falls_back_to_free_defaults(self):
        user = User.objects.create_user(
            email="noplan@example.com", username="no_plan", password="StrongPassword123!"
        )
        limits = get_user_limits(user)
        self.assertFalse(limits["is_premium"])
        self.assertEqual(limits["vocab_limit"], FREE_VOCAB_LIMIT)
        self.assertFalse(limits["can_access_lessons"])
        self.assertEqual(limits["activity_history_days"], FREE_HISTORY_DAYS)

    def test_free_plan_limits(self):
        user = User.objects.create_user(
            email="free@example.com",
            username="free_user",
            password="StrongPassword123!",
            plan=self.free_plan,
        )
        limits = get_user_limits(user)
        self.assertFalse(limits["is_premium"])
        self.assertEqual(limits["vocab_limit"], 500)
        self.assertFalse(limits["can_access_lessons"])
        self.assertEqual(limits["activity_history_days"], 7)

    def test_active_premium_has_full_access(self):
        user = User.objects.create_user(
            email="pro@example.com",
            username="pro_user",
            password="StrongPassword123!",
            plan=self.premium_plan,
            premium_until=timezone.now() + timedelta(days=30),
        )
        limits = get_user_limits(user)
        self.assertTrue(limits["is_premium"])
        self.assertIsNone(limits["vocab_limit"])
        self.assertTrue(limits["can_access_lessons"])
        self.assertIsNone(limits["activity_history_days"])

    def test_expired_premium_falls_back_to_free_defaults(self):
        user = User.objects.create_user(
            email="expired@example.com",
            username="expired_user",
            password="StrongPassword123!",
            plan=self.premium_plan,
            premium_until=timezone.now() - timedelta(days=1),
        )
        limits = get_user_limits(user)
        self.assertFalse(limits["is_premium"])
        self.assertEqual(limits["vocab_limit"], FREE_VOCAB_LIMIT)
        self.assertFalse(limits["can_access_lessons"])
        self.assertEqual(limits["activity_history_days"], FREE_HISTORY_DAYS)


class SettingsFormAndViewTests(TestCase):
    def setUp(self):
        self.url = reverse("Dashboard:settings")
        self.user = User.objects.create_user(
            email="ali@example.com",
            username="ali_r",
            password="StrongPassword123!",
            full_name="Ali",
        )
        self.other = User.objects.create_user(
            email="sara@example.com",
            username="sara_k",
            password="StrongPassword123!",
            full_name="Sara",
        )
        self.profile = UserProfile.objects.create(user=self.user, daily_goal=50)
        self.settings = UserSettings.objects.create(user=self.user)

    def _form(self, **overrides):
        data = {
            "full_name": "Ali Rezaei",
            "username": "ali_r",
            "daily_goal": 60,
            "base": 2.0,
            "prize": 1.0,
            "penalty": 1.0,
            "max_review": 25,
        }
        data.update(overrides)
        return UserSettingsForm(
            data, user=self.user, profile=self.profile, user_settings=self.settings
        )

    def test_username_normalization_uniqueness_format_and_reserved(self):
        form = self._form(username="  Ali_New  ")
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["username"], "ali_new")

        # Duplicate belonging to another user
        self.assertFalse(self._form(username="sara_k").is_valid())
        # Reserved name
        self.assertFalse(self._form(username="admin").is_valid())
        # Invalid characters / too short
        self.assertFalse(self._form(username="ab").is_valid())
        self.assertFalse(self._form(username="bad-name!").is_valid())

    def test_settings_view_requires_login(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_settings_view_post_saves_all_preferences(self):
        self.client.force_login(self.user)
        response = self.client.post(
            self.url,
            {
                "full_name": "Ali Updated",
                "username": "ali_updated",
                "daily_goal": 80,
                "base": 2.5,
                "prize": 1.5,
                "penalty": 0.5,
                "max_review": 30,
            },
        )
        self.assertRedirects(response, f"{self.url}?saved=1")

        self.user.refresh_from_db()
        self.profile.refresh_from_db()
        self.settings.refresh_from_db()

        self.assertEqual(self.user.full_name, "Ali Updated")
        self.assertEqual(self.user.username, "ali_updated")
        self.assertEqual(self.profile.daily_goal, 80)
        self.assertEqual(self.settings.base, 2.5)
        self.assertEqual(self.settings.prize, 1.5)
        self.assertEqual(self.settings.penalty, 0.5)
        self.assertEqual(self.settings.max_review, 30)

    def test_settings_view_rejects_invalid_formula_values(self):
        self.client.force_login(self.user)
        response = self.client.post(
            self.url,
            {
                "full_name": "Ali",
                "username": "ali_r",
                "daily_goal": 50,
                "base": 10.0,
                "prize": 1.0,
                "penalty": 1.0,
                "max_review": 0,
            },
        )
        self.assertEqual(response.status_code, 400)
        self.settings.refresh_from_db()
        self.assertEqual(self.settings.base, 2.0)
        self.assertEqual(self.settings.max_review, 20)