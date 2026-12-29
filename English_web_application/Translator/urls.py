from django.urls import path
from thinc import api
from .views import LiveTranslateView, SaveWordsView, TranslatorView
from . import api
app_name = "Translator"

urlpatterns = [
    path("", TranslatorView.as_view(), name="translator_page"),
    path("live/", LiveTranslateView.as_view(), name="live_translate"),
    path("save-words/", SaveWordsView.as_view(), name="save_words"),
    path("live/", api.live, name="live"),
    path("save/", api.save, name="save")
]
