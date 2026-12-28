from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class TranslatorViewTests(TestCase):
    """Tests for the translator Class-Based View without network access."""

    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            email="translator@example.com",
            password="StrongPassword123!",
            full_name="Translator Tester",
        )

    def setUp(self):
        self.url = reverse("Translator:translator_page")
        self.client.force_login(self.user)

    def test_requires_authentication(self):
        self.client.logout()
        response = self.client.get(self.url)

        self.assertRedirects(
            response,
            f"{reverse('Account:sign_in')}?next={self.url}",
            fetch_redirect_response=False,
        )

    def test_get_renders_translator_template_with_defaults(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "Translator/translator_page.html")
        self.assertEqual(response.context["from"], "en")
        self.assertEqual(response.context["to"], "en")
        self.assertEqual(response.context["text"], "")
        self.assertEqual(response.context["translate"], "")

    @patch("Translator.views.GoogleTranslator")
    def test_post_translates_text_and_preserves_context(self, translator_class):
        translator = Mock()
        translator.translate.return_value = "Bonjour le monde"
        translator_class.return_value = translator

        response = self.client.post(
            self.url,
            {"from": "en", "to": "fr", "text": "Hello world"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "Translator/translator_page.html")
        translator_class.assert_called_once_with(source="en", target="fr")
        translator.translate.assert_called_once_with("Hello world")
        self.assertEqual(response.context["from"], "en")
        self.assertEqual(response.context["to"], "fr")
        self.assertEqual(response.context["text"], "Hello world")
        self.assertEqual(response.context["translate"], "Bonjour le monde")

    @patch("Translator.views.GoogleTranslator")
    def test_empty_text_does_not_call_translation_api(self, translator_class):
        response = self.client.post(
            self.url,
            {"from": "en", "to": "fr", "text": "   "},
        )

        self.assertEqual(response.status_code, 200)
        translator_class.assert_not_called()
        self.assertEqual(response.context["translate"], "")

    @patch("Translator.views.GoogleTranslator")
    def test_translation_failure_renders_page_with_error(self, translator_class):
        translator_class.side_effect = RuntimeError("API unavailable")

        response = self.client.post(
            self.url,
            {"from": "en", "to": "de", "text": "Hello"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "Translator/translator_page.html")
        self.assertEqual(
            response.context["error"],
            "Translation is temporarily unavailable. Please try again.",
        )
        self.assertEqual(response.context["translate"], "")

    @patch("Translator.views.GoogleTranslator")
    def test_missing_language_values_use_english_defaults(self, translator_class):
        translator = Mock()
        translator.translate.return_value = "Hello"
        translator_class.return_value = translator

        response = self.client.post(self.url, {"text": "Hello"})

        self.assertEqual(response.status_code, 200)
        translator_class.assert_called_once_with(source="en", target="en")
        self.assertEqual(response.context["from"], "en")
        self.assertEqual(response.context["to"], "en")

