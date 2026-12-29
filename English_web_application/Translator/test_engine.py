from types import SimpleNamespace
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase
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


User = get_user_model()

class ViewTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.user = User.objects.create_user(
            email="test@example.com",
            password="StrongPassword123!",
        )

    def post(self, text):
        request = self.factory.post("/Translator/", {"from": "en", "to": "fa", "text": text})
        request.user = self.user  # real User instead of SimpleNamespace
        return TranslatorView.as_view()(request).context_data

