from django.test import TestCase,Client
from Account.models import User
from django.urls import reverse
# Create your tests here.

class VocabularyTestCase(TestCase):
    def test_render_translator(self):
        client = Client()
        email = "sajedejalal1387@gmail.com"
        password = "Sj12369874$#@!"
        User.objects.create_user(
            full_name="sajede jalal",
            email=email,
            password=password,
        )
        client.post(
            reverse("Account:sign_in"),
            {"email": email, "password": password},
        )
        response = client.get(reverse("Vocabulary:leitner"))
        self.assertEqual(response.status_code, 200)




