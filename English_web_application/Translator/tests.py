from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .services import TranslationError


class TranslatorViewTests(TestCase):
    """Tests for the translator Class-Based View without network access."""

    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            username="translator_tester",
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
        self.assertEqual(response.context["to"], "fa")
        self.assertEqual(response.context["text"], "")
        self.assertEqual(response.context["translate"], "")

    @patch("Translator.views.translate_text", return_value="سلام")
    def test_post_translates_text_and_preserves_context(self, translate):

        response = self.client.post(
            self.url,
            {"from": "en", "to": "fa", "text": "Hello world"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "Translator/translator_page.html")
        translate.assert_called_once_with("Hello world", "en", "fa")
        self.assertEqual(response.context["from"], "en")
        self.assertEqual(response.context["to"], "fa")
        self.assertEqual(response.context["text"], "Hello world")
        self.assertEqual(response.context["translate"], "سلام")

    @patch("Translator.views.translate_text")
    def test_empty_text_does_not_call_translation_service(self, translate):
        response = self.client.post(
            self.url,
            {"from": "en", "to": "fa", "text": "   "},
        )

        self.assertEqual(response.status_code, 200)
        translate.assert_not_called()
        self.assertEqual(response.context["translate"], "")

    @patch(
        "Translator.views.translate_text",
        side_effect=TranslationError("Argos unavailable"),
    )
    def test_translation_failure_renders_page_with_error(self, translate):

        response = self.client.post(
            self.url,
            {"from": "en", "to": "fa", "text": "Hello"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "Translator/translator_page.html")
        self.assertEqual(
            response.context["error"],
            "Translation is temporarily unavailable. Please try again.",
        )
        self.assertEqual(response.context["translate"], "")

    @patch("Translator.views.translate_text", return_value="سلام")
    def test_missing_language_values_use_english_and_persian_defaults(self, translate):

        response = self.client.post(self.url, {"text": "Hello"})

        self.assertEqual(response.status_code, 200)
        translate.assert_called_once_with("Hello", "en", "fa")
        self.assertEqual(response.context["from"], "en")
        self.assertEqual(response.context["to"], "fa")

    @patch("Translator.views.translate_text")
    def test_rejects_text_over_5000_characters(self, translate):
        response = self.client.post(self.url, {"text": "x" * 5001})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["error"], "Text must be 5000 characters or fewer."
        )
        translate.assert_not_called()

