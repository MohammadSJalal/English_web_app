import json
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import UserVoc, Vocabulary

User = get_user_model()


class LeitnerViewTests(TestCase):
    def setUp(self):
        self.url = reverse("Vocabulary:leitner")
        self.today = timezone.localdate()

        self.user = User.objects.create_user(
            username="test_learner",
            email="learner@example.com",
            password="StrongPassword123!",
            full_name="Test Learner",
        )
        self.other_user = User.objects.create_user(
            username="other_learner",
            email="other@example.com",
            password="StrongPassword123!",
            full_name="Other Learner",
        )

        # Vocabulary items (word is the primary key)
        self.v_today = Vocabulary.objects.create(word="persevere", meaning="keep going")
        self.v_overdue = Vocabulary.objects.create(word="mitigate", meaning="make less severe")
        self.v_older = Vocabulary.objects.create(word="candid", meaning="truthful")
        self.v_future = Vocabulary.objects.create(word="eloquent", meaning="persuasive")
        self.v_learned = Vocabulary.objects.create(word="resilient", meaning="recovers quickly")
        self.v_almost_learned = Vocabulary.objects.create(word="lucid", meaning="clear")
        self.v_other = Vocabulary.objects.create(word="ubiquitous", meaning="everywhere")

    def _post_json(self, payload):
        return self.client.post(
            self.url,
            data=json.dumps(payload),
            content_type="application/json",
        )

    def _create_cards(self, count, *, day_offset=0, prefix="word"):
        created = []
        for i in range(count):
            vocab = Vocabulary.objects.create(
                word=f"{prefix}_{i:02d}",
                meaning=f"meaning_{i:02d}",
            )
            uv = UserVoc.objects.create(
                user_id=self.user,
                word_id=vocab,
                date=self.today + timedelta(days=day_offset),
                count=0,
            )
            created.append(uv)
        return created

    # ------------------------------------------------------------------
    # Authentication
    # ------------------------------------------------------------------
    def test_get_requires_login(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_post_requires_login(self):
        response = self._post_json({"results": []})
        self.assertEqual(response.status_code, 302)

    # ------------------------------------------------------------------
    # GET: Today vs Snoozed separation
    # ------------------------------------------------------------------
    def test_get_today_mode_returns_only_exact_today_cards(self):
        due_today = UserVoc.objects.create(
            user_id=self.user,
            word_id=self.v_today,
            date=self.today,
            count=0,
        )
        # Snoozed (should NOT appear in today's flashcards, only in snoozed_count)
        UserVoc.objects.create(
            user_id=self.user,
            word_id=self.v_overdue,
            date=self.today - timedelta(days=2),
            count=2,
        )
        # Excluded from both queues:
        UserVoc.objects.create(
            user_id=self.user,
            word_id=self.v_future,
            date=self.today + timedelta(days=1),
            count=1,
        )
        UserVoc.objects.create(
            user_id=self.user,
            word_id=self.v_learned,
            date=self.today,
            count=8,
        )
        UserVoc.objects.create(
            user_id=self.other_user,
            word_id=self.v_other,
            date=self.today,
            count=0,
        )

        self.client.force_login(self.user)
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "Vocabulary/flashcard.html")
        self.assertEqual(response.context["mode"], "today")
        self.assertEqual(response.context["today_count"], 1)
        self.assertEqual(response.context["snoozed_count"], 1)
        self.assertEqual(response.context["total_in_mode"], 1)
        self.assertEqual(response.context["remaining_after_batch"], 0)
        self.assertEqual(response.context["max_review_cards"], 20)
        self.assertEqual(response.context["submit_url"], self.url)

        expected = [
            {
                "id": due_today.id,
                "word": "persevere",
                "meaning": "keep going",
                "is_snoozed": False,
                "due_date": self.today,
            }
        ]
        self.assertEqual(response.context["flashcards"], expected)

    def test_get_snoozed_mode_returns_only_older_cards_oldest_first(self):
        UserVoc.objects.create(
            user_id=self.user,
            word_id=self.v_today,
            date=self.today,
            count=0,
        )
        newer_snoozed = UserVoc.objects.create(
            user_id=self.user,
            word_id=self.v_overdue,
            date=self.today - timedelta(days=1),
            count=1,
        )
        older_snoozed = UserVoc.objects.create(
            user_id=self.user,
            word_id=self.v_older,
            date=self.today - timedelta(days=5),
            count=0,
        )
        # Learned snoozed card should be excluded
        UserVoc.objects.create(
            user_id=self.user,
            word_id=self.v_learned,
            date=self.today - timedelta(days=3),
            count=8,
        )

        self.client.force_login(self.user)
        response = self.client.get(f"{self.url}?mode=snoozed")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["mode"], "snoozed")
        self.assertEqual(response.context["today_count"], 1)
        self.assertEqual(response.context["snoozed_count"], 2)
        self.assertEqual(response.context["total_in_mode"], 2)
        self.assertEqual(response.context["remaining_after_batch"], 0)

        expected = [
            {
                "id": older_snoozed.id,
                "word": "candid",
                "meaning": "truthful",
                "is_snoozed": True,
                "due_date": self.today - timedelta(days=5),
            },
            {
                "id": newer_snoozed.id,
                "word": "mitigate",
                "meaning": "make less severe",
                "is_snoozed": True,
                "due_date": self.today - timedelta(days=1),
            },
        ]
        self.assertEqual(response.context["flashcards"], expected)

    def test_get_invalid_mode_falls_back_to_today(self):
        self.client.force_login(self.user)
        response = self.client.get(f"{self.url}?mode=random_value")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["mode"], "today")

    def test_empty_today_with_snoozed_shows_review_snoozed_prompt(self):
        UserVoc.objects.create(
            user_id=self.user,
            word_id=self.v_overdue,
            date=self.today - timedelta(days=1),
            count=0,
        )
        UserVoc.objects.create(
            user_id=self.user,
            word_id=self.v_older,
            date=self.today - timedelta(days=3),
            count=0,
        )

        self.client.force_login(self.user)
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["flashcards"], [])
        self.assertEqual(response.context["today_count"], 0)
        self.assertEqual(response.context["snoozed_count"], 2)
        self.assertContains(response, "Today's cards are done!")
        self.assertContains(response, "Review Snoozed (2)")

    # ------------------------------------------------------------------
    # GET: 20-card batch limit
    # ------------------------------------------------------------------
    def test_get_today_mode_caps_batch_at_20_and_reports_remaining(self):
        self._create_cards(25, day_offset=0, prefix="today")

        self.client.force_login(self.user)
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["flashcards"]), 20)
        self.assertEqual(response.context["today_count"], 25)
        self.assertEqual(response.context["total_in_mode"], 25)
        self.assertEqual(response.context["remaining_after_batch"], 5)
        self.assertContains(response, "5 more waiting after this batch.")

    def test_get_snoozed_mode_caps_batch_at_20_and_keeps_oldest_first(self):
        for days_ago in range(1, 24):  # 23 overdue cards (1..23 days ago)
            vocab = Vocabulary.objects.create(
                word=f"old_{days_ago:02d}",
                meaning=f"meaning_{days_ago:02d}",
            )
            UserVoc.objects.create(
                user_id=self.user,
                word_id=vocab,
                date=self.today - timedelta(days=days_ago),
                count=0,
            )

        self.client.force_login(self.user)
        response = self.client.get(f"{self.url}?mode=snoozed")

        cards = response.context["flashcards"]
        self.assertEqual(len(cards), 20)
        self.assertEqual(response.context["snoozed_count"], 23)
        self.assertEqual(response.context["remaining_after_batch"], 3)
        # Oldest card first (23 days ago), newest in batch is 4 days ago
        self.assertEqual(cards[0]["due_date"], self.today - timedelta(days=23))
        self.assertEqual(cards[-1]["due_date"], self.today - timedelta(days=4))

    # ------------------------------------------------------------------
    # POST: Leitner scheduling math
    # ------------------------------------------------------------------
    def test_post_known_increments_count_and_schedules_power_of_two(self):
        uv_from_0 = UserVoc.objects.create(
            user_id=self.user,
            word_id=self.v_today,
            date=self.today,
            count=0,
        )
        uv_from_2 = UserVoc.objects.create(
            user_id=self.user,
            word_id=self.v_overdue,
            date=self.today - timedelta(days=3),  # snoozed card can also be submitted
            count=2,
        )

        self.client.force_login(self.user)
        response = self._post_json({
            "results": [
                {"card_id": str(uv_from_0.id), "known": True, "status": "known"},
                {"card_id": str(uv_from_2.id), "known": True, "status": "known"},
            ]
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"ok": True, "updated": 2, "learned_now": 0})

        uv_from_0.refresh_from_db()
        self.assertEqual(uv_from_0.count, 1)
        self.assertEqual(uv_from_0.date, self.today + timedelta(days=2))  # 2**1

        uv_from_2.refresh_from_db()
        self.assertEqual(uv_from_2.count, 3)
        self.assertEqual(uv_from_2.date, self.today + timedelta(days=8))  # 2**3

    def test_post_unknown_decrements_count_and_clamps_at_zero(self):
        uv_from_3 = UserVoc.objects.create(
            user_id=self.user,
            word_id=self.v_today,
            date=self.today,
            count=3,
        )
        uv_from_0 = UserVoc.objects.create(
            user_id=self.user,
            word_id=self.v_older,
            date=self.today,
            count=0,
        )

        self.client.force_login(self.user)
        response = self._post_json({
            "results": [
                {"card_id": str(uv_from_3.id), "known": False, "status": "unknown"},
                {"card_id": str(uv_from_0.id), "known": False, "status": "unknown"},
            ]
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"ok": True, "updated": 2, "learned_now": 0})

        uv_from_3.refresh_from_db()
        self.assertEqual(uv_from_3.count, 2)
        self.assertEqual(uv_from_3.date, self.today + timedelta(days=4))  # 2**2

        uv_from_0.refresh_from_db()
        self.assertEqual(uv_from_0.count, 0)
        self.assertEqual(uv_from_0.date, self.today + timedelta(days=1))  # 2**0

    def test_post_reaching_learned_threshold_counts_in_learned_now(self):
        uv = UserVoc.objects.create(
            user_id=self.user,
            word_id=self.v_almost_learned,
            date=self.today,
            count=7,
        )

        self.client.force_login(self.user)
        response = self._post_json({
            "results": [{"card_id": str(uv.id), "known": True}]
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"ok": True, "updated": 1, "learned_now": 1})

        uv.refresh_from_db()
        self.assertEqual(uv.count, 8)
        self.assertEqual(uv.date, self.today + timedelta(days=256))  # 2**8

        # Should no longer appear in either queue
        today_resp = self.client.get(self.url)
        snoozed_resp = self.client.get(f"{self.url}?mode=snoozed")
        self.assertEqual(today_resp.context["flashcards"], [])
        self.assertEqual(snoozed_resp.context["flashcards"], [])

    # ------------------------------------------------------------------
    # POST: Batch cap, security, duplicate submit, and validation
    # ------------------------------------------------------------------
    def test_post_rejects_more_than_max_review_cards(self):
        cards = self._create_cards(21, day_offset=0, prefix="over")

        self.client.force_login(self.user)
        response = self._post_json({
            "results": [{"card_id": str(c.id), "known": True} for c in cards]
        })

        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["ok"])
        # Confirm nothing was updated
        self.assertEqual(
            UserVoc.objects.filter(user_id=self.user, count__gt=0).count(),
            0,
        )

    def test_post_accepts_exactly_max_review_cards(self):
        cards = self._create_cards(20, day_offset=0, prefix="exact")

        self.client.force_login(self.user)
        response = self._post_json({
            "results": [{"card_id": str(c.id), "known": True} for c in cards]
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"ok": True, "updated": 20, "learned_now": 0})

    def test_post_prevents_updating_other_users_future_or_learned_cards(self):
        other_uv = UserVoc.objects.create(
            user_id=self.other_user,
            word_id=self.v_other,
            date=self.today,
            count=1,
        )
        future_uv = UserVoc.objects.create(
            user_id=self.user,
            word_id=self.v_future,
            date=self.today + timedelta(days=5),
            count=1,
        )
        learned_uv = UserVoc.objects.create(
            user_id=self.user,
            word_id=self.v_learned,
            date=self.today,
            count=8,
        )

        self.client.force_login(self.user)
        response = self._post_json({
            "results": [
                {"card_id": other_uv.id, "known": True},
                {"card_id": future_uv.id, "known": True},
                {"card_id": learned_uv.id, "known": False},
            ]
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"ok": True, "updated": 0, "learned_now": 0})

        other_uv.refresh_from_db()
        future_uv.refresh_from_db()
        learned_uv.refresh_from_db()
        self.assertEqual(other_uv.count, 1)
        self.assertEqual(future_uv.count, 1)
        self.assertEqual(learned_uv.count, 8)

    def test_post_duplicate_submit_does_not_double_update(self):
        uv = UserVoc.objects.create(
            user_id=self.user,
            word_id=self.v_today,
            date=self.today,
            count=1,
        )
        payload = {"results": [{"card_id": str(uv.id), "known": True}]}

        self.client.force_login(self.user)
        first = self._post_json(payload)
        second = self._post_json(payload)

        self.assertEqual(first.json()["updated"], 1)
        self.assertEqual(second.json()["updated"], 0)

        uv.refresh_from_db()
        self.assertEqual(uv.count, 2)
        self.assertEqual(uv.date, self.today + timedelta(days=4))

    def test_post_invalid_json_returns_400(self):
        self.client.force_login(self.user)
        response = self.client.post(
            self.url,
            data="{not valid json",
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["ok"])

    def test_post_missing_or_invalid_results_returns_400(self):
        self.client.force_login(self.user)
        for bad_body in ({}, {"results": "not-a-list"}, []):
            response = self._post_json(bad_body)
            self.assertEqual(response.status_code, 400)
            self.assertFalse(response.json()["ok"])

    def test_post_ignores_malformed_items_and_updates_valid_ones(self):
        uv = UserVoc.objects.create(
            user_id=self.user,
            word_id=self.v_today,
            date=self.today,
            count=0,
        )

        self.client.force_login(self.user)
        response = self._post_json({
            "results": [
                "not-a-dict",
                {"card_id": "abc", "known": True},
                {"card_id": uv.id, "known": "true"},  # string, not bool
                {"card_id": uv.id, "known": True},
            ]
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"ok": True, "updated": 1, "learned_now": 0})

        uv.refresh_from_db()
        self.assertEqual(uv.count, 1)

    def test_post_empty_results_returns_zero_updated(self):
        self.client.force_login(self.user)
        response = self._post_json({"results": []})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"ok": True, "updated": 0, "learned_now": 0})