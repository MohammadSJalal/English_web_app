import json

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_POST

from Vocabulary.models import UserVoc, Vocabulary

from .services import TranslationError, translate_text


@login_required
@require_POST
def live(request):
    try:
        data = json.loads(request.body)
        text, source, target = data["text"], data["from"], data["to"]
        if not isinstance(text, str) or len(text) > 1000:
            raise ValueError
        result = translate_text(text, source, target)
    except (ValueError, KeyError, TypeError):
        return JsonResponse({"error": "Invalid request"}, status=400)
    except TranslationError:
        return JsonResponse({"error": "Translation unavailable"}, status=503)
    word = (text if source == "en" else result).strip().lower()
    saved = UserVoc.objects.filter(user_id=request.user, word_id__word=word).exists()
    return JsonResponse({"translate": result, "saved": saved})


@login_required
@require_POST
def save(request):
    try:
        items = [(i["word"].strip().lower(), bool(i["saved"]))
                 for i in json.loads(request.body)["items"][:20]]
        with transaction.atomic():
            for word, saved in items:
                if not 0 < len(word) <= 50:
                    continue
                if not saved:
                    UserVoc.objects.filter(user_id=request.user, word_id__word=word).delete()
                    continue
                entry = Vocabulary.objects.filter(word=word).first()
                if entry is None:
                    # The dictionary is shared, so the server makes the meaning.
                    meaning = translate_text(word, "en", "fa")[:50]
                    entry, _ = Vocabulary.objects.get_or_create(
                        word=word, defaults={"meaning": meaning})
                UserVoc.objects.get_or_create(
                    user_id=request.user, word_id=entry,
                    defaults={"date": timezone.localdate(), "count": 0})
    except (ValueError, KeyError, TypeError, AttributeError):
        return JsonResponse({"error": "Invalid request"}, status=400)
    except TranslationError:
        return JsonResponse({"error": "Translation unavailable"}, status=503)
    return JsonResponse({"ok": True})
