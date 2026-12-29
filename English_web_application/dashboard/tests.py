from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from Vocabulary.models import UserVoc, Vocabulary
from .models import Activity, UserProfile

User = get_user_model()


class DashboardModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="model_tester",
            email="model@example.com",
            password="StrongPassword123!",
            full_name="Model Tester",
        )

    def test_user_profile_defaults_and_hours_spent_property(self):
        profile = UserProfile.objects.create(user=self.user)
        self.assertFalse(profile.is_premium)
        self.assertEqual(profile.total_minutes, 0)
        self.assertEqual(profile.hours_spent, 0.0)
        self.assertEqual(profile.xp, 0)
        self.assertEqual(profile.streak, 0)
        self.assertEqual(profile.level, "A1")
        self.assertEqual(profile.daily_goal, 50)
        self.assertIsNone(profile.last_active_date)

        profile.total_minutes = 95
        self.assertEqual(profile.hours_spent, 1.6)

    def test_activity_unique_per_user_and_date(self):
        today = timezone.localdate()
        Activity.objects.create(user=self.user, date=today, xp_earned=20)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Activity.objects.create(user=self.user, date=today, xp_earned=40)


class DashboardViewTests(TestCase):
    def setUp(self):
        self.url = reverse("Dashboard:dashboard")
        self.today = timezone.localdate()

        self.user = User.objects.create_user(
            username="ali_rezaei",
            email="ali@example.com",
            password="StrongPassword123!",
            full_name="Ali Rezaei",
        )
        self.other_user = User.objects.create_user(
            username="other_user",
            email="other@example.com",
            password="StrongPassword123!",
            full_name="Other User",
        )

    def test_dashboard_requires_login(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_dashboard_auto_creates_profile_when_missing(self):
        self.assertFalse(UserProfile.objects.filter(user=self.user).exists())

        self.client.force_login(self.user)
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "Dashboard/dashboard.html")
        self.assertTrue(UserProfile.objects.filter(user=self.user).exists())

        self.assertEqual(response.context["full_name"], "Ali Rezaei")
        self.assertEqual(response.context["email"], "ali@example.com")
        self.assertEqual(response.context["avatar_initial"], "A")
        self.assertEqual(response.context["level"], "A1")
        self.assertEqual(response.context["xp"], 0)
        self.assertEqual(response.context["streak"], 0)
        self.assertEqual(response.context["hours_spent"], 0.0)
        self.assertEqual(response.context["daily_xp"], 0)
        self.assertEqual(response.context["daily_goal"], 50)
        self.assertEqual(response.context["daily_goal_percent"], 0)
        self.assertFalse(response.context["is_premium"])
        self.assertContains(response, 'id="accountBtn"')
        self.assertContains(response, 'id="accountPanel"')
        self.assertContains(response, "Settings")
        self.assertContains(response, "Sign Out")
        self.assertNotContains(response, "Premium Active")

    def test_dashboard_fallbacks_to_email_prefix_when_full_name_blank(self):
        blank_user = User.objects.create_user(
            username="zara_user",
            email="zara@example.com",
            password="StrongPassword123!",
            full_name="",
        )
        self.client.force_login(blank_user)
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["full_name"], "zara")
        self.assertEqual(response.context["avatar_initial"], "Z")

    def test_dashboard_counts_only_current_users_learned_words(self):
        v1 = Vocabulary.objects.create(word="persevere", meaning="keep going")
        v2 = Vocabulary.objects.create(word="resilient", meaning="recovers quickly")
        v3 = Vocabulary.objects.create(word="mitigate", meaning="lessen")
        v4 = Vocabulary.objects.create(word="candid", meaning="truthful")

        # Counted (>= 8 for self.user)
        UserVoc.objects.create(user_id=self.user, word_id=v1, date=self.today, count=8)
        UserVoc.objects.create(user_id=self.user, word_id=v2, date=self.today, count=10)
        # Not counted (count < 8)
        UserVoc.objects.create(user_id=self.user, word_id=v3, date=self.today, count=7)
        # Not counted (belongs to another user)
        UserVoc.objects.create(user_id=self.other_user, word_id=v4, date=self.today, count=8)

        self.client.force_login(self.user)
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["learned_words"], 2)

    def test_dashboard_weekly_activity_scales_and_ignores_older_than_7_days(self):
        UserProfile.objects.create(
            user=self.user,
            is_premium=True,
            total_minutes=150,
            xp=420,
            streak=5,
            level="B1",
            daily_goal=50,
        )
        # Outside 7-day window — must be ignored
        Activity.objects.create(
            user=self.user,
            date=self.today - timedelta(days=7),
            xp_earned=500,
        )
        # Inside 7-day window
        Activity.objects.create(
            user=self.user,
            date=self.today - timedelta(days=3),
            xp_earned=100,
        )
        Activity.objects.create(
            user=self.user,
            date=self.today,
            xp_earned=25,
        )

        self.client.force_login(self.user)
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["is_premium"])
        self.assertContains(response, "Premium Active")
        self.assertEqual(response.context["hours_spent"], 2.5)
        self.assertEqual(response.context["xp"], 420)
        self.assertEqual(response.context["streak"], 5)
        self.assertEqual(response.context["level"], "B1")
        self.assertEqual(response.context["daily_xp"], 25)
        self.assertEqual(response.context["daily_goal_percent"], 50)

        week = response.context["weekly_activity"]
        self.assertEqual(len(week), 7)
        self.assertEqual(week[0]["date"], self.today - timedelta(days=6))
        self.assertEqual(week[3]["xp"], 100)
        self.assertEqual(week[3]["height"], 100)
        self.assertEqual(week[-1]["date"], self.today)
        self.assertTrue(week[-1]["is_today"])
        self.assertEqual(week[-1]["xp"], 25)
        self.assertEqual(week[-1]["height"], 25)

    def test_daily_goal_percent_clamps_at_100_and_handles_zero_goal(self):
        profile = UserProfile.objects.create(user=self.user, daily_goal=50)
        Activity.objects.create(user=self.user, date=self.today, xp_earned=80)

        self.client.force_login(self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.context["daily_goal_percent"], 100)

        profile.daily_goal = 0
        profile.save(update_fields=["daily_goal"])
        response = self.client.get(self.url)
        self.assertEqual(response.context["daily_goal_percent"], 0)

    def test_signup_creates_user_profile_with_a1_and_today_activity(self):
        signup_url = reverse("Account:sign_up")
        response = self.client.post(
            signup_url,
            {
                "fullname": "New Learner",
                "username": "new_learner",
                "email": "newlearner@example.com",
                "password": "StrongPassword123!",
                "confirmPassword": "StrongPassword123!",
            },
        )

        self.assertRedirects(
            response,
            reverse("Account:verify_email"),
            fetch_redirect_response=False,
        )

        new_user = User.objects.get(email="newlearner@example.com")
        self.assertFalse(new_user.is_active)
        self.assertFalse(new_user.is_email_verified)
        profile = UserProfile.objects.get(user=new_user)
        self.assertEqual(profile.level, "A1")
        self.assertEqual(profile.xp, 0)
        self.assertEqual(profile.streak, 0)
        self.assertEqual(profile.total_minutes, 0)
        self.assertEqual(profile.daily_goal, 50)
        self.assertFalse(profile.is_premium)
        self.assertIsNone(profile.last_active_date)

        activity = Activity.objects.get(user=new_user, date=self.today)
        self.assertEqual(activity.xp_earned, 0)
        self.assertEqual(activity.minutes_spent, 0)
        self.assertEqual(activity.words_reviewed, 0)