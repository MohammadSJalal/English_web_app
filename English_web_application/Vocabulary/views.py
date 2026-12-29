import json
from datetime import timedelta

from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.views import View

from .models import UserVoc


class LeitnerView(LoginRequiredMixin, View):
    template_name = "Vocabulary/flashcard.html"
    LEARNED_COUNT = 8
    MAX_REVIEW_CARDS = 20

    def get(self, request, *args, **kwargs):
        today = timezone.localdate()
        mode = "snoozed" if request.GET.get("mode") == "snoozed" else "today"

        base_qs = UserVoc.objects.select_related("word_id").filter(
            user_id=request.user,
            count__lt=self.LEARNED_COUNT,
        )

        # Separate exact-today cards from older forgotten ("snoozed") cards
        today_qs = base_qs.filter(date=today)
        snoozed_qs = base_qs.filter(date__lt=today)

        today_count = today_qs.count()
        snoozed_count = snoozed_qs.count()

        if mode == "snoozed":
            # Oldest forgotten first so old cards don't starve
            active_qs = snoozed_qs.order_by("date", "id")
            total_in_mode = snoozed_count
        else:
            active_qs = today_qs.order_by("id")
            total_in_mode = today_count

        # Enforce the batch limit on the backend
        due_vocabs = list(active_qs[: self.MAX_REVIEW_CARDS])

        flashcards = [
            {
                "id": uv.id,
                "word": uv.word_id.word,
                "meaning": uv.word_id.meaning,
                "is_snoozed": uv.date < today,
                "due_date": uv.date,
            }
            for uv in due_vocabs
        ]

        context = {
            "flashcards": flashcards,
            "mode": mode,
            "today_count": today_count,
            "snoozed_count": snoozed_count,
            "total_in_mode": total_in_mode,
            "remaining_after_batch": max(0, total_in_mode - len(flashcards)),
            "max_review_cards": self.MAX_REVIEW_CARDS,
            "submit_url": reverse("Vocabulary:leitner"),
        }
        return render(request, self.template_name, context)

    def post(self, request, *args, **kwargs):
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError:
            return JsonResponse({"ok": False, "error": "Invalid JSON body."}, status=400)

        if not isinstance(data, dict) or not isinstance(data.get("results"), list):
            return JsonResponse({"ok": False, "error": "Expected a 'results' list."}, status=400)

        # Build {UserVoc.id: known_bool} safely
        decisions = {}
        for item in data["results"]:
            if not isinstance(item, dict):
                continue
            known = item.get("known")
            if not isinstance(known, bool):
                continue
            try:
                uv_id = int(item.get("card_id"))
            except (TypeError, ValueError):
                continue
            decisions[uv_id] = known

        if not decisions:
            return JsonResponse({"ok": True, "updated": 0, "learned_now": 0})

        # Defense in depth: reject oversized payloads
        if len(decisions) > self.MAX_REVIEW_CARDS:
            return JsonResponse(
                {"ok": False, "error": f"Maximum {self.MAX_REVIEW_CARDS} cards per batch."},
                status=400,
            )

        today = timezone.localdate()
        learned_now = 0

        with transaction.atomic():
            # Lock rows and ensure users can only update their own due, unlearned cards.
            # Filtering `date__lte=today` also prevents double-updating on duplicate submits.
            user_vocs = list(
                UserVoc.objects.select_for_update().filter(
                    user_id=request.user,
                    id__in=decisions.keys(),
                    date__lte=today,
                    count__lt=self.LEARNED_COUNT,
                )
            )

            for uv in user_vocs:
                known = decisions[uv.id]

                if known:
                    new_count = uv.count + 1
                else:
                    # Keep count >= 0
                    new_count = max(0, uv.count - 1)

                # known=True  -> 2**(count + 1)
                # known=False -> 2**(count - 1) when count >= 1, or 2**0 (1 day) when count == 0
                days_to_add = 2 ** new_count

                uv.count = new_count
                uv.date = today + timedelta(days=days_to_add)

                if new_count >= self.LEARNED_COUNT:
                    learned_now += 1

            if user_vocs:
                UserVoc.objects.bulk_update(user_vocs, ["count", "date"])

        return JsonResponse({
            "ok": True,
            "updated": len(user_vocs),
            "learned_now": learned_now,
        })