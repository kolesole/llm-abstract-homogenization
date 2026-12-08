"""Repair of technical damage in the raw texts, before the general normalization.

Only damage from copying and uploading is repaired. Typos, grammar and wording are the author's style and stay.
"""

import re
from collections import Counter
from collections.abc import Iterable
from functools import cache

from wordfreq import zipf_frequency

_WORD = re.compile(r"[A-Za-z]+(?:-[A-Za-z]+)*")
# A word cut at the end of a line ("im-\nages") or already joined with a space ("im- ages").
_BROKEN_WORD = re.compile(r"(?<![\w-])([A-Za-z]+)([-­])([ \t]*[\r\n]\s*|[ \t]+)([a-z]+)")
# "pre- and post-processing" is correct English.
_SUSPENDED = frozenset(["and", "or", "to", "as", "nor", "but", "versus", "vs", "resp", "respectively", "up"])
_MISSING_SPACE = re.compile(r"(?<=[a-z]{2})\.(?=([A-Z][a-z]+))")
# Names of software written with a dot, such as "Asp.Net" or "System.Text.Json".
_DOTTED_NAMES = frozenset(["Net", "Js", "Io", "Forms", "Android", "Text", "Json", "Constrictor", "Workbench", "Com"])
_ADDRESS = re.compile(r"(?:https?://|www\.)\S+|\S+@\S+")
_FOOTER = re.compile(r"\s*Translated (?:with|by) (?:www\.)?DeepL(?:\.com)?(?:/Translator)?(?: \(free version\))?\.?")
_HEADING = re.compile(
    r"^\s*(?:(?:ABSTRACT|ANNOTATION|ANOTATION)\s*:?|(?:Abstract|Annotation)\s*:|(?:Abstract|Annotation)(?=\s+[A-Z?]))\s*"
)
_KEYWORD_TAIL = re.compile(
    r"\s*(?:The )?(?:Keywords|KEYWORDS|Key words|Key word|key words|Klíčová slova|Slova)\s*:.*$", re.DOTALL
)
# A copy of the title page before the abstract: "Author: ... Annotation: <abstract>" or "Title of the thesis: <title>".
_LIBRARY_HEADER = re.compile(
    r"^\s*(?:Author:.*?\bAnnotation:\s*|Title of the thesis:.*?(?=This (?:bachelor|master|diploma)\b))", re.DOTALL
)
_LATEX = (("\\,", " "), ("---", "—"), (" -- ", " – "), ("``", "“"))
_LIGATURES = str.maketrans({"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl", "ﬅ": "st", "ﬆ": "st"})
# Cyrillic letters that look like Latin ones, from a wrong keyboard layout or to hide text from automatic checks.
_LOOKALIKES = str.maketrans("аеорсухіїѕАВЕКМНОРСТХ", "aeopcyxiisABEKMHOPCTX")
_MIXED_WORD = re.compile(r"[A-Za-z][\u0400-\u04ff]|[\u0400-\u04ff][a-z]")
# A lost dash or space leaves two words as one. Such a word is mostly joined to one of these.
_CONNECTORS = frozenset(
    [
        *("the", "and", "are", "its", "was", "were", "this", "that", "these", "which", "with", "for", "from", "such"),
        *("but", "yet", "both", "particularly", "specifically", "especially", "including", "ranging", "namely"),
        *("whether", "rather", "considering", "offering", "creating", "enabling", "ensuring", "highlighting"),
        *("emphasizing", "employing", "featuring", "reflecting", "making", "allowing", "providing", "benefiting"),
    ]
)
# Prefixes form correct words such as "multicamera" or "underprediction".
_PREFIXES = frozenset(
    [
        *("anti", "auto", "back", "down", "electro", "hydro", "inter", "intra", "macro", "micro", "mini", "multi"),
        *("neuro", "non", "over", "photo", "post", "psycho", "quasi", "radio", "self", "semi", "sub", "super"),
        *("trans", "under"),
    ]
)
_CANDIDATE = re.compile(r"(?<![\w./@\-])[A-Za-z][a-z]{5,}(?![\w/@\-]|\.\w)")
# With this many glued words the counts of words and their variety are wrong.
HEAVILY_GLUED = 3
# Without a connector only very long words are trusted.
LONG_GLUED_LETTERS = 15


def build_vocabulary(texts: Iterable[str | None]) -> Counter:
    """Count the lower-case words of all texts, to decide how broken words are joined.

    Args:
        texts: Raw titles and abstracts.
    """
    return Counter(word.casefold() for text in texts if text for word in _WORD.findall(text))


def _join_broken_words(text: str, vocabulary: Counter) -> str:
    def join(match: re.Match[str]) -> str:
        first, hyphen, gap, second = match.groups()
        line_end = "\n" in gap or "\r" in gap
        if hyphen == "­":
            return first + second
        if second in _SUSPENDED:
            return match.group(0)
        joined = vocabulary[(first + second).casefold()]
        hyphenated = vocabulary[f"{first}-{second}".casefold()]
        if joined or hyphenated:
            return first + second if joined > hyphenated else f"{first}-{second}"
        # An unknown word keeps its hyphen; without a line break it may be a dash, so it stays as written.
        return f"{first}-{second}" if line_end else match.group(0)

    return _BROKEN_WORD.sub(join, text)


def _add_spaces(text: str) -> str:
    addresses = [match.span() for match in _ADDRESS.finditer(text)]

    def space(match: re.Match[str]) -> str:
        inside_address = any(start <= match.start() < end for start, end in addresses)
        return "." if inside_address or match.group(1) in _DOTTED_NAMES else ". "

    return _MISSING_SPACE.sub(space, text)


def _remove_footer(text: str) -> str:
    return _FOOTER.sub("", text)


def _remove_heading(text: str) -> str:
    return _HEADING.sub("", text)


def _remove_library_header(text: str) -> str:
    return _LIBRARY_HEADER.sub("", text)


def _remove_keyword_tail(text: str) -> str:
    match = _KEYWORD_TAIL.search(text)
    # Only a list at the end; "keywords:" in the middle belongs to the text.
    return text[: match.start()] if match and match.start() > len(text) / 2 else text


def _replace_latex(text: str) -> str:
    for written, meant in _LATEX:
        text = text.replace(written, meant)
    return text


def _replace_lookalikes(text: str) -> str:
    return text.translate(_LOOKALIKES) if _MIXED_WORD.search(text) else text


def _split_ligatures(text: str) -> str:
    return text.translate(_LIGATURES)


# Name in the report and the function; the second element tells whether titles are repaired too.
REPAIRS = (
    ("library header", _remove_library_header, False),
    ("translator footer", _remove_footer, False),
    ("heading 'Abstract'", _remove_heading, False),
    ("keyword list at the end", _remove_keyword_tail, False),
    ("broken words", None, True),
    ("missing space after period", _add_spaces, False),
    ("LaTeX punctuation", _replace_latex, True),
    ("ligatures", _split_ligatures, True),
    ("lookalike letters", _replace_lookalikes, True),
)


def repair_with_changes(text: str | None, vocabulary: Counter, title: bool = False) -> tuple[str | None, list[str]]:
    """Repair a raw text and name the repairs that changed it.

    Args:
        text: Raw value from the repository.
        vocabulary: Result of :func:`build_vocabulary`.
        title: Apply only the repairs that make sense for a title.
    """
    changed: list[str] = []
    if not text:
        return text, changed
    for name, repair, for_titles in REPAIRS:
        if title and not for_titles:
            continue
        result = _join_broken_words(text, vocabulary) if repair is None else repair(text)
        if result != text:
            changed.append(name)
        text = result
    return text, changed


@cache
def _is_word(part: str) -> bool:
    # Zipf frequency is the base 10 logarithm of occurrences per billion words of general English.
    needed = {3: 5.0, 4: 4.0}.get(len(part), 3.0)
    return len(part) >= 3 and (part in _CONNECTORS or zipf_frequency(part, "en") >= needed)


@cache
def _splits(word: str) -> tuple[tuple[str, ...], ...]:
    """All ways to write ``word`` as common English words."""
    found = [(word,)] if _is_word(word) else []
    for cut in range(3, len(word) - 2):
        if _is_word(word[:cut]):
            found += [(word[:cut], *rest) for rest in _splits(word[cut:])]
    return tuple(found)


def is_glued(word: str, vocabulary: Counter) -> bool:
    """Tell whether a lower-case word is probably several words written together.

    Args:
        word: Word of at least six letters.
        vocabulary: Result of :func:`build_vocabulary`.
    """
    if vocabulary[word] > 2 or zipf_frequency(word, "en") > 0:
        return False
    return any(
        len(parts) > 1
        and parts[0] not in _PREFIXES
        and (len(word) >= LONG_GLUED_LETTERS or not _CONNECTORS.isdisjoint(parts))
        for parts in _splits(word)
    )


def count_glued_words(text: str | None, vocabulary: Counter) -> int:
    """Count the words of a text that are probably written together, such as "datasetsthe".

    Such words cannot be separated reliably, so they are only counted. Not all of them can be found.

    Args:
        text: Normalized text.
        vocabulary: Result of :func:`build_vocabulary`.
    """
    return sum(is_glued(word.casefold(), vocabulary) for word in _CANDIDATE.findall(text or ""))
