from types import SimpleNamespace
from unittest.mock import patch

from django.test import RequestFactory, SimpleTestCase

from Translator import services
from Translator.views import TranslatorView


class FakeTranslation:
    def translate(self, text):
        return f"[{text}]"


class ServiceTests(SimpleTestCase):
    @patch.object(services, "_get_translation", return_value=FakeTranslation())
    def test_sentences_and_line_breaks(self, _):
        result = services.translate_text("Hi. Bye.\n\nOk.", "en", "fa")
        self.assertEqual(result, "[Hi.] [Bye.]\n\n[Ok.]")

    @patch.object(services, "_get_translation")
    def test_empty_input(self, get):
        self.assertEqual(services.translate_text("  ", "en", "fa"), "  ")
        get.assert_not_called()

    def test_unsupported_pair(self):
        with self.assertRaises(services.TranslationError):
            services.translate_text("Hi", "en", "fr")

    def test_missing_model(self):
        services._get_translation.cache_clear()
        with patch.object(services.argos_translate,
                          "get_installed_languages", return_value=[]):
            with self.assertRaises(services.TranslationError):
                services.translate_text("Hi", "en", "fa")


class ViewTests(SimpleTestCase):
    def post(self, text):
        request = RequestFactory().post(
            "/Translator/", {"from": "en", "to": "fa", "text": text})
        request.user = SimpleNamespace(is_authenticated=True)
        return TranslatorView.as_view()(request).context_data

    @patch("Translator.views.translate_text", return_value="سلام")
    def test_success(self, translate):
        self.assertEqual(self.post("Hello")["translate"], "سلام")
        translate.assert_called_once_with("Hello", "en", "fa")

    @patch("Translator.views.translate_text",
           side_effect=services.TranslationError("x"))
    def test_failure_shows_error(self, _):
        self.assertTrue(self.post("Hello")["error"])
