from django.test import TestCase,Client
from Account.models import User
# Create your tests here.

class VocabularyTestCase(TestCase):
    def test_render_translator(self):
        client = Client()
        self.user = User.objects.create_user(full_name = "sajede jalal" ,
                                             email='sajedejalal1387@gmail.com',
                                             password='Sj12369874$#@!')
        success_dashboard_entry = self.client.post('sign_in/',email = "sajedejalal1387@gmail.com",password = "'Sj12369874$#@!",follow= True)
        self.assertEqual(success_dashboard_entry.status_code, 200)




