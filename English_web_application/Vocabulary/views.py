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

        # Fetch due cards that are not yet learned (count < 8).
        # Note: your FK fields are named `user_id` and `word_id`.
        due_vocabs = (
            UserVoc.objects.select_related("word_id")
            .filter(
                user_id=request.user,
                date__lte=today,
                count__lt=self.LEARNED_COUNT,
            )
            .order_by("-date", "-id")
        )

        flashcards = [
            {
                "id": uv.id,
                "word": uv.word_id.word,
                "meaning": uv.word_id.meaning,
            }
            for uv in due_vocabs
        ]

        context = {
            "flashcards": flashcards,
            "max_review_cards": self.MAX_REVIEW_CARDS,   # frontend uses this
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
            return JsonResponse({"ok": True, "updated": 0})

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

                # For known=True  -> 2**(count + 1)
                # For known=False -> 2**(count - 1) when count >= 1, or 2**0 (1 day) when count == 0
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