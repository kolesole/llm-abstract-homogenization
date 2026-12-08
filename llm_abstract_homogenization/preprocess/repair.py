"""Repair of technical damage in the raw texts, before the general normalization.

Only damage from copying and uploading is repaired. Typos, grammar and wording are the author's style and stay.
"""

import re
from collections import Counter
from collections.abc import Iterable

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
_KEYWORD_TAIL = re.compile(r"\s*(?:The )?(?:Keywords|KEYWORDS|Key words|Key word|key words)\s*:.*$", re.DOTALL)
_LATEX = (("\\,", " "), ("---", "—"), (" -- ", " – "), ("``", "“"))
_LIGATURES = str.maketrans({"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl", "ﬅ": "st", "ﬆ": "st"})
# Words glued together are searched only among long words that occur once.
GLUED_MIN_LETTERS = 15
PART_MIN_LETTERS = 3
PART_MIN_COUNT = 100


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


def _remove_keyword_tail(text: str) -> str:
    match = _KEYWORD_TAIL.search(text)
    # Only a list at the end; "keywords:" in the middle belongs to the text.
    return text[: match.start()] if match and match.start() > len(text) / 2 else text


def _replace_latex(text: str) -> str:
    for written, meant in _LATEX:
        text = text.replace(written, meant)
    return text


def _split_ligatures(text: str) -> str:
    return text.translate(_LIGATURES)


# Name in the report and the function; the second element tells whether titles are repaired too.
REPAIRS = (
    ("translator footer", _remove_footer, False),
    ("heading 'Abstract'", _remove_heading, False),
    ("keyword list at the end", _remove_keyword_tail, False),
    ("broken words", None, True),
    ("missing space after period", _add_spaces, False),
    ("LaTeX punctuation", _replace_latex, True),
    ("ligatures", _split_ligatures, True),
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


def _splits_into_words(word: str, vocabulary: Counter) -> bool:
    reachable = [True] + [False] * len(word)
    for end in range(PART_MIN_LETTERS, len(word) + 1):
        reachable[end] = any(
            reachable[start] and vocabulary[word[start:end]] >= PART_MIN_COUNT
            for start in range(end - PART_MIN_LETTERS + 1)
        )
    return reachable[-1]


def has_glued_words(text: str | None, vocabulary: Counter) -> bool:
    """Tell whether a text probably contains words written together, such as "analyzestherequirements".

    Such words cannot be separated reliably, so the thesis is only marked.

    Args:
        text: Normalized text.
        vocabulary: Result of :func:`build_vocabulary`.
    """
    for word in re.findall(r"(?<![\w./@-])[A-Za-z][a-z]+(?![\w/@-])", text or ""):
        lower = word.casefold()
        if len(lower) >= GLUED_MIN_LETTERS and vocabulary[lower] <= 1 and _splits_into_words(lower, vocabulary):
            return True
    return False
