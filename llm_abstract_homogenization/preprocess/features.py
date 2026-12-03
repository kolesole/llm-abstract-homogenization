"""Text features of Table 4, with the metric formulas of section 3 of the project document.

LaTeX formulas, links and e-mail addresses are not words of the author and are ignored.
"""

import math
import re
from collections import Counter

from llm_abstract_homogenization.preprocess.text import remove_formulas

MATTR_WINDOW = 50
FEATURES = ("n_words", "n_sentences", "sentence_len", "word_len", "mattr50", "commas_per_100w", "entropy")

_ADDRESSES = re.compile(r"(?:https?://|www\.)\S*[^\s.,;:!?)\]]|\S+@\S+\.\w+")
# Dotted abbreviations such as "e.g." are one word; otherwise hyphens and apostrophes join word parts.
_TOKEN = re.compile(r"(?<!\w)(?:[^\W\d_]\.){2,}|[^\W_]+(?:[-‐'’][^\W_]+)*")
_SENTENCE_END = re.compile(r"[.!?…]+[\"'”’)\]]*(?=\s|$)")
_ABBREVIATION = re.compile(r"(?<!\w)(?:e\.g|i\.e|et al|Fig|Figs|Eq|vs|cf|approx|resp|Dr|Prof|Ing|No|[A-Z])$")
_OPENING_MARKS = "\"'“‘([ "
# A comma between two digits separates thousands or decimals and is not punctuation.
_COMMA = re.compile(r"(?<!\d),|,(?!\d)")


def _prose(text: str) -> str:
    return _ADDRESSES.sub(" ", remove_formulas(text))


def words(text: str) -> list[str]:
    """Return the words of a text: tokens with at least one letter.

    Args:
        text: Normalized text.
    """
    return [token for token in _TOKEN.findall(_prose(text)) if any(char.isalpha() for char in token)]


def split_sentences(text: str) -> list[str]:
    """Split a text into sentences.

    A sentence ends with ``. ! ?`` followed by a capital letter, a digit or the end of the text,
    unless the period belongs to a known abbreviation or an initial. Parts without words are dropped.

    Args:
        text: Normalized text.
    """
    prose = _prose(text)
    sentences = []
    start = 0
    for match in _SENTENCE_END.finditer(prose):
        following = prose[match.end() :].lstrip(_OPENING_MARKS)
        if following and not (following[0].isupper() or following[0].isdigit()):
            continue
        if following and match.group(0) == "." and _ABBREVIATION.search(prose[: match.start()]):
            continue
        sentences.append(prose[start : match.end()].strip())
        start = match.end()
    sentences.append(prose[start:].strip())
    return [sentence for sentence in sentences if words(sentence)]


def mattr(tokens: list[str], window: int = MATTR_WINDOW) -> float | None:
    """Moving-average type-token ratio: the mean of ``V_j / w`` over all ``N - w + 1`` windows.

    Args:
        tokens: Lower-case words.
        window: Window size ``w``.

    Returns:
        The ratio, or ``None`` when the text is shorter than one window.
    """
    if len(tokens) < window:
        return None
    inside = Counter(tokens[:window])
    unique = len(inside)
    for leaving, entering in zip(tokens, tokens[window:], strict=False):
        inside[leaving] -= 1
        if not inside[leaving]:
            del inside[leaving]
        inside[entering] += 1
        unique += len(inside)
    return unique / (window * (len(tokens) - window + 1))


def shannon_entropy(tokens: list[str]) -> float:
    """Entropy ``-sum p_i ln p_i`` of the word frequencies.

    Args:
        tokens: Lower-case words, at least one.
    """
    total = len(tokens)
    return sum(count / total * math.log(total / count) for count in Counter(tokens).values())


def text_features(text: str | None) -> dict[str, float | int | None]:
    """Compute all text features of one abstract.

    Args:
        text: Normalized abstract.

    Returns:
        Value per name in ``FEATURES``; all ``None`` for a text without words.
    """
    tokens = words(text) if text else []
    if not tokens:
        return dict.fromkeys(FEATURES)
    lower = [token.casefold() for token in tokens]
    sentences = len(split_sentences(text))
    return {
        "n_words": len(tokens),
        "n_sentences": sentences,
        "sentence_len": len(tokens) / sentences,
        "word_len": sum(char.isalpha() for token in tokens for char in token) / len(tokens),
        "mattr50": mattr(lower),
        "commas_per_100w": 100 * len(_COMMA.findall(_prose(text))) / len(tokens),
        "entropy": shannon_entropy(lower),
    }
