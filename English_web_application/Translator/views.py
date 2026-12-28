from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import TemplateView
from deep_translator import GoogleTranslator

from deep_translator import GoogleTranslator

def test_translation(source="auto", target="fa"):
    """
    Simple connection test for deep_translator.
    Translates 'hello' to the target language (default: Persian/Farsi).
    """
    try:
        translator = GoogleTranslator(source=source, target=target)
        result = translator.translate("hello")
        print(f"✅ Connection OK")
        print(f"   'hello' → '{result}' (target: {target})")
        return result
    except Exception as e:
        print(f"❌ Connection FAILED: {type(e).__name__}: {e}")
        return None

if __name__ == "__main__":
    test_translation()          # auto → Persian
    test_translation(target="en")  # quick sanity check

class TranslatorView(LoginRequiredMixin, TemplateView):
    """Render the translator page and translate submitted text."""

    template_name = "Translator/translator_page.html"
    login_url = "Account:sign_in"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.setdefault("from", "en")
        context.setdefault("to", "en")
        context.setdefault("text", "")
        context.setdefault("translate", "")
        context.setdefault("error", "")
        return context

    def post(self, request, *args, **kwargs):
        context = self.get_context_data(**kwargs)
        source = request.POST.get("from", "en").strip() or "en"
        target = request.POST.get("to", "en").strip() or "en"
        text = request.POST.get("text", "")
        context.update({"from": source, "to": target, "text": text})
        print("text:"+text)
        if not text.strip():
            return self.render_to_response(context)

        try:
            translator = GoogleTranslator(source=source, target=target)
            context["translate"] = translator.translate(text)
            print(context["translate"])
        except Exception:
            context["error"] = "Translation is temporarily unavailable. Please try again."

        return self.render_to_response(context)


# Descriptive page-oriented alias for imports that prefer that name.
TranslatorPageView = TranslatorView
