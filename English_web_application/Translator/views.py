from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import TemplateView
from .services import TranslationError, translate_text

class TranslatorView(LoginRequiredMixin, TemplateView):
    """Render the translator page and translate submitted text."""

    template_name = "Translator/translator_page.html"
    login_url = "Account:sign_in"
    max_input_length = 5000

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.setdefault("from", "en")
        context.setdefault("to", "fa")
        context.setdefault("text", "")
        context.setdefault("translate", "")
        context.setdefault("error", "")
        return context

    def post(self, request, *args, **kwargs):
        context = self.get_context_data(**kwargs)
        source = request.POST.get("from", "en").strip() or "en"
        target = request.POST.get("to", "fa").strip() or "fa"
        text = request.POST.get("text", "")
        context.update({"from": source, "to": target, "text": text})

        if len(text) > self.max_input_length:
            context["error"] = "Text must be 5000 characters or fewer."
            return self.render_to_response(context)
        if not text.strip():
            return self.render_to_response(context)

        try:
            context["translate"] = translate_text(text, source, target)
        except TranslationError:
            context["error"] = "Translation is temporarily unavailable. Please try again."

        return self.render_to_response(context)


# Descriptive page-oriented alias for imports that prefer that name.
TranslatorPageView = TranslatorView
