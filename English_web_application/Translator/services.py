import logging
import re
from functools import lru_cache
from typing import Any

from argostranslate import translate as argos_translate


logger = logging.getLogger(__name__)
SUPPORTED_PAIRS = {("en", "fa"), ("fa", "en")}
LINE_BREAKS = re.compile(r"(\r\n|\r|\n)")
SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?؟])\s+")


class TranslationError(Exception):
    pass


class _PassThroughSentencizer:
    def split_sentences(self, text: str) -> list[str]:
        return [text]


@lru_cache(maxsize=2)
def _get_translation(source: str, target: str) -> Any:
    try:
        languages = argos_translate.get_installed_languages()
        source_language = next(
            (language for language in languages if language.code == source), None
        )
        target_language = next(
            (language for language in languages if language.code == target), None
        )
        if source_language is None or target_language is None:
            raise TranslationError(f"Argos language model is missing: {source}->{target}")

        translation = source_language.get_translation(target_language)
        if translation is None:
            raise TranslationError(f"Argos translation is missing: {source}->{target}")
        return translation
    except TranslationError as error:
        logger.error("Argos translation unavailable for %s->%s: %s", source, target, error)
        raise
    except Exception as error:
        logger.exception("Failed to load Argos translation for %s->%s", source, target)
        raise TranslationError(f"Could not load Argos translation: {source}->{target}") from error


def _translate_line(line: str, translation: Any) -> str:
    if not line.strip():
        return line

    leading = line[: len(line) - len(line.lstrip())]
    trailing = line[len(line.rstrip()) :]
    content = line.strip()
    sentences = SENTENCE_BOUNDARY.split(content)
    return leading + " ".join(translation.translate(sentence) for sentence in sentences) + trailing


def translate_text(text: str, source: str, target: str) -> str:
    if (source, target) not in SUPPORTED_PAIRS:
        raise TranslationError(f"Unsupported translation pair: {source}->{target}")
    if not text.strip():
        return text

    translation = _get_translation(source, target)
    try:
        engine = getattr(translation, "underlying", translation)
        if hasattr(engine, "sentencizer"):
            engine.sentencizer = _PassThroughSentencizer()

        parts = LINE_BREAKS.split(text)
        translated_parts = [
            _translate_line(part, translation) if index % 2 == 0 else part
            for index, part in enumerate(parts)
        ]
        return "".join(translated_parts)
    except Exception as error:
        logger.exception("Argos translation failed for %s->%s", source, target)
        raise TranslationError(f"Argos translation failed: {source}->{target}") from error
