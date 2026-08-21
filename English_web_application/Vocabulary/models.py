from django.db import models

# Create your models here.

class Vocabulary(models.Model):
    word = models.CharField(max_length = 50,primary_key=True)
    meaning = models.CharField(max_length = 50)
    def __str__(self):
        return self.word+" : "+self.meaning
