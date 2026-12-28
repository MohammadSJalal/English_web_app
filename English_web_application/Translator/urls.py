from django.urls import path
from .views import LiveTranslateView, SaveWordsView, TranslatorView

app_name = "Translator"

urlpatterns = [
    path("", TranslatorView.as_view(), name="translator_page"),
    path("live/", LiveTranslateView.as_view(), name="live_translate"),
    path("save-words/", SaveWordsView.as_view(), name="save_words"),
]
