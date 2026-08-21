from django.contrib.auth.views import login_required
from django.shortcuts import render
from deep_translator import GoogleTranslator
# Create your views here.

@login_required
def leitner(request):
    return render(request,"Vocabulary/leitner.html")


