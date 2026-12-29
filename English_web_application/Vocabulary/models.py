from django.db import models
from Account.models import User
# Create your models here.

class Vocabulary(models.Model):
    word = models.CharField(max_length = 50,primary_key=True)
    meaning = models.CharField(max_length = 50)
    def __str__(self):
        return self.word+" : "+self.meaning

class UserVoc(models.Model):
    user_id = models.ForeignKey(User,on_delete=models.CASCADE)
    word_id = models.ForeignKey(Vocabulary,on_delete=models.CASCADE)
    date = models.DateField()
    count = models.IntegerField()

    class Meta:
        indexes = [models.Index(fields=["user_id", "date"])]
    
    def __str__(self):
        return str(self.word_id) +" : "+str(self.user_id)