import json

from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views import View
from django.views.generic import TemplateView

from Vocabulary.models import UserVoc, Vocabulary
from .services import SUPPORTED_PAIRS, TranslationError, translate_text

MAX_INPUT_LENGTH = 5000
MAX_WORD_LENGTH = Vocabulary._meta.get_field("word").max_length
MAX_MEANING_LENGTH = Vocabulary._meta.get_field("meaning").max_length


def _normalize_vocab_pair(source: str, target: str, raw_word: str, raw_meaning: str):
    """
    Always store English in Vocabulary.word and Persian in Vocabulary.meaning,
    regardless of translation direction (en->fa or fa->en).
    Returns (en_word, fa_meaning) or (None, None) if invalid.
    """
    if (source, target) not in SUPPORTED_PAIRS:
        return None, None

    word_text = (raw_word or "").strip()
    meaning_text = (raw_meaning or "").strip()
    if not word_text or not meaning_text:
        return None, None

    if source == "en" and target == "fa":
        return word_text.lower(), meaning_text

    # source == "fa" and target == "en"
    return meaning_text.lower(), word_text


def _is_word_saved(user, source: str, target: str, text: str, translated: str) -> bool:
    en_word, _ = _normalize_vocab_pair(source, target, text, translated)
    if not en_word or len(en_word) > MAX_WORD_LENGTH:
        return False
    return UserVoc.objects.filter(user_id=user, word_id__word=en_word).exists()


def _save_user_vocab(user, en_word: str, fa_meaning: str, today) -> tuple[bool, str | None]:
    """
    Save Vocabulary + UserVoc without resetting existing Leitner progress.
    Returns (ok, error_reason).
    """
    if len(en_word) > MAX_WORD_LENGTH:
        return False, f"Word must be {MAX_WORD_LENGTH} characters or fewer."
    if len(fa_meaning) > MAX_MEANING_LENGTH:
        return False, f"Meaning must be {MAX_MEANING_LENGTH} characters or fewer."

    vocab, _ = Vocabulary.objects.get_or_create(
        word=en_word,
        defaults={"meaning": fa_meaning},
    )
    UserVoc.objects.get_or_create(
        user_id=user,
        word_id=vocab,
        defaults={"date": today, "count": 0},
    )
    return True, None


class _AjaxLoginRequiredMixin(LoginRequiredMixin):
    login_url = "Account:sign_in"

    def handle_no_permission(self):
        if self.request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return JsonResponse({"ok": False, "error": "Authentication required."}, status=401)
        return super().handle_no_permission()


class TranslatorView(LoginRequiredMixin, TemplateView):
    """Render the translator page and handle standard form POST translation."""

    template_name = "Translator/translator_page.html"
    login_url = "Account:sign_in"
    max_input_length = MAX_INPUT_LENGTH

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.setdefault("from", "en")
        context.setdefault("to", "fa")
        context.setdefault("text", "")
        context.setdefault("translate", "")
        context.setdefault("error", "")
        context.setdefault("is_favorited", False)
        return context

    def post(self, request, *args, **kwargs):
        context = self.get_context_data(**kwargs)
        source = request.POST.get("from", "en").strip() or "en"
        target = request.POST.get("to", "fa").strip() or "fa"
        text = request.POST.get("text", "")
        wants_save = request.POST.get("is_favorited", "false").lower() == "true"

        context.update({"from": source, "to": target, "text": text})

        if (source, target) not in SUPPORTED_PAIRS:
            context["error"] = "Unsupported language pair."
            return self.render_to_response(context)

        if len(text) > self.max_input_length:
            context["error"] = f"Text must be {self.max_input_length} characters or fewer."
            return self.render_to_response(context)

        if not text.strip():
            return self.render_to_response(context)

        try:
            translated = translate_text(text, source, target)
            context["translate"] = translated
        except TranslationError:
            context["error"] = "Translation is temporarily unavailable. Please try again."
            return self.render_to_response(context)

        # Save only when explicitly flagged; never silently delete on a normal Translate click.
        if wants_save:
            en_word, fa_meaning = _normalize_vocab_pair(source, target, text, translated)
            if en_word and fa_meaning:
                ok, err = _save_user_vocab(request.user, en_word, fa_meaning, timezone.localdate())
                if ok:
                    context["is_favorited"] = True
                else:
                    context["error"] = err
        else:
            context["is_favorited"] = _is_word_saved(request.user, source, target, text, translated)

        return self.render_to_response(context)


class LiveTranslateView(_AjaxLoginRequiredMixin, View):
    """
    JSON endpoint for debounced live translation (`data-live-url` in translator_page.html).
    Expects:  {"text": "...", "from": "en", "to": "fa"}
    Returns:  {"translate": "...", "is_favorited": true|false}
    """

    def post(self, request, *args, **kwargs):
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON body."}, status=400)

        if not isinstance(data, dict):
            return JsonResponse({"error": "Expected a JSON object."}, status=400)

        text = data.get("text", "")
        source = str(data.get("from", "en")).strip() or "en"
        target = str(data.get("to", "fa")).strip() or "fa"

        if not isinstance(text, str):
            return JsonResponse({"error": "Text must be a string."}, status=400)
        if (source, target) not in SUPPORTED_PAIRS:
            return JsonResponse({"error": "Unsupported language pair."}, status=400)
        if len(text) > MAX_INPUT_LENGTH:
            return JsonResponse(
                {"error": f"Text must be {MAX_INPUT_LENGTH} characters or fewer."},
                status=400,
            )
        if not text.strip():
            return JsonResponse({"translate": "", "is_favorited": False})

        try:
            translated = translate_text(text, source, target)
        except TranslationError:
            return JsonResponse(
                {"error": "Translation is temporarily unavailable."},
                status=503,
            )

        return JsonResponse({
            "translate": translated,
            "is_favorited": _is_word_saved(request.user, source, target, text, translated),
        })


class SaveWordsView(_AjaxLoginRequiredMixin, View):
    """
    JSON endpoint for debounced & coalesced Save/Unsave toggling (`data-sync-url`).
    Expects:  {"items": [{"word": "...", "meaning": "...", "from": "en", "to": "fa", "is_favorited": true}]}
    Returns:  {"ok": true, "saved": int, "removed": int, "skipped": [...]}
    """

    def post(self, request, *args, **kwargs):
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError:
            return JsonResponse({"ok": False, "error": "Invalid JSON body."}, status=400)

        items = data.get("items") if isinstance(data, dict) else None
        if not isinstance(items, list):
            return JsonResponse({"ok": False, "error": "Expected an 'items' list."}, status=400)

        today = timezone.localdate()
        saved = 0
        removed = 0
        skipped = []

        with transaction.atomic():
            for item in items:
                if not isinstance(item, dict):
                    continue
                is_favorited = item.get("is_favorited")
                if not isinstance(is_favorited, bool):
                    continue

                source = str(item.get("from", "en")).strip()
                target = str(item.get("to", "fa")).strip()
                en_word, fa_meaning = _normalize_vocab_pair(
                    source,
                    target,
                    item.get("word", ""),
                    item.get("meaning", ""),
                )

                if not en_word or not fa_meaning:
                    skipped.append({"word": item.get("word", ""), "reason": "Invalid word or pair."})
                    continue

                if is_favorited:
                    ok, err = _save_user_vocab(request.user, en_word, fa_meaning, today)
                    if ok:
                        saved += 1
                    else:
                        skipped.append({"word": en_word, "reason": err})
                else:
                    # Only unlink this user's UserVoc row; keep shared Vocabulary intact.
                    deleted_count, _ = UserVoc.objects.filter(
                        user_id=request.user,
                        word_id__word=en_word,
                    ).delete()
                    removed += deleted_count

        if skipped and saved == 0 and removed == 0:
            return JsonResponse(
                {"ok": False, "error": skipped[0]["reason"], "skipped": skipped},
                status=400,
            )

        return JsonResponse({
            "ok": True,
            "saved": saved,
            "removed": removed,
            "skipped": skipped,
        })


# Descriptive page-oriented alias for imports that prefer that name.
TranslatorPageView = TranslatorView







# from django.contrib.auth.mixins import LoginRequiredMixin
# from django.views.generic import TemplateView
# from .services import TranslationError, translate_text

# class TranslatorView(LoginRequiredMixin, TemplateView):
#     """Render the translator page and translate submitted text."""

#     template_name = "Translator/translator_page.html"
#     login_url = "Account:sign_in"
#     max_input_length = 5000

#     def get_context_data(self, **kwargs):
#         context = super().get_context_data(**kwargs)
#         context.setdefault("from", "en")
#         context.setdefault("to", "fa")
#         context.setdefault("text", "")
#         context.setdefault("translate", "")
#         context.setdefault("error", "")
#         return context

#     def post(self, request, *args, **kwargs):
#         context = self.get_context_data(**kwargs)
#         source = request.POST.get("from", "en").strip() or "en"
#         target = request.POST.get("to", "fa").strip() or "fa"
#         text = request.POST.get("text", "")
#         context.update({"from": source, "to": target, "text": text})

#         if len(text) > self.max_input_length:
#             context["error"] = "Text must be 5000 characters or fewer."
#             return self.render_to_response(context)
#         if not text.strip():
#             return self.render_to_response(context)

#         try:
#             context["translate"] = translate_text(text, source, target)
#         except TranslationError:
#             context["error"] = "Translation is temporarily unavailable. Please try again."

#         return self.render_to_response(context)


# # Descriptive page-oriented alias for imports that prefer that name.
# TranslatorPageView = TranslatorView
