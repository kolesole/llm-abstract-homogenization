"""Verification that the Czech and English fields contain their languages."""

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
