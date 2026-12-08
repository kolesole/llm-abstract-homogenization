"""Verification that the Czech and English fields contain their languages."""

import re

from lingua import Language, LanguageDetectorBuilder

LANGUAGES = (
    Language.CZECH,
    Language.SLOVAK,
    Language.ENGLISH,
    Language.GERMAN,
    Language.RUSSIAN,
    Language.FRENCH,
    Language.SPANISH,
)


# The detector is misled by Czech names of streets and towns, so a text full of English function words is English.
_ENGLISH_WORDS = frozenset(
    [
        "the",
        "of",
        "and",
        "is",
        "are",
        "a",
        "an",
        "in",
        "to",
        "for",
        "with",
        "on",
        "this",
        "that",
        "which",
        "be",
        "was",
        "by",
        "as",
        "it",
        "its",
        "from",
    ]
)
MIN_ENGLISH_SHARE = 0.15


def looks_english(text: str) -> bool:
    """Tell whether enough words of a text are English function words.

    Args:
        text: Normalized abstract.
    """
    words = re.findall(r"\w+", text.casefold())
    return bool(words) and sum(word in _ENGLISH_WORDS for word in words) / len(words) >= MIN_ENGLISH_SHARE


def detect_languages(texts: list[str | None]) -> list[str | None]:
    """Detect the language of every text.

    Args:
        texts: Texts to examine.

    Returns:
        Two letter codes aligned with ``texts``; ``None`` for a missing or undecidable text.
    """
    present = [text for text in texts if text]
    if not present:
        return [None] * len(texts)
    detector = LanguageDetectorBuilder.from_languages(*LANGUAGES).build()
    detected = iter(detector.detect_languages_in_parallel_of(present))
    codes: list[str | None] = []
    for text in texts:
        language = next(detected) if text else None
        codes.append(language.iso_code_639_1.name.lower() if language else None)
    return codes
