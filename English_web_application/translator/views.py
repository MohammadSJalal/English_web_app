from django.shortcuts import render
from deep_translator import GoogleTranslator
# Create your views here.

def translator_page(request):
    context = {
        "from" : "en",
        "to" : "en",
        "text" : "",
        "translate" : ""
    }
    if request.method == "POST":
        context["from"] = request.POST.get("from")
        context["to"] = request.POST.get("to")
        context["text"] = request.POST.get("text")
        translator = GoogleTranslator(context["from"],context["to"])
        context["translate"] = translator.translate(context["text"])

    return render(request,"translator/translator_page.html",context)
