"""Normalization of free text that keeps letters, diacritics and punctuation."""

import html
import re
import unicodedata
from collections.abc import Callable

# A tag may only carry name="value" attributes, so that "a<b and c>d" stays untouched.
_ATTRIBUTES = r"""(?:\s+[\w:-]+\s*=\s*(?:"[^"<>]*"|'[^'<>]*'|[^\s"'<>]+))*\s*/?>"""
_BLOCK_TAGS = re.compile(r"</?(?:p|br|div|ul|ol|li|table|tr|td|h[1-6])" + _ATTRIBUTES, re.IGNORECASE)
_INLINE_TAGS = re.compile(r"</?(?:a|b|i|u|em|strong|sub|sup|span|font)" + _ATTRIBUTES, re.IGNORECASE)
_REFERENCES = re.compile(r"\\(?:cite[tp]?|ref|label)\*?\{[^{}]*\}")
_COMMAND_WITH_TEXT = re.compile(r"\\[a-zA-Z]+\*?\{([^{}]*)\}")
_NAMED_LOGOS = re.compile(r"\\(LaTeX|TeX)\b(?:\{\})?")
# $$...$$, $...$ with LaTeX inside, short $x$, \(...\) and \[...\]. Formulas are kept exactly as written.
_FORMULA = re.compile(
    r"(?<!\\)(?:\$\$.+?\$\$|\$[^$]*[\\^_][^$]*(?<!\\)\$|\$[^$\s]{1,20}\$|\\\(.+?\\\)|\\\[.+?\\\])", re.DOTALL
)
# Private use characters stand in for formulas while markup is removed.
_HIDDEN_FORMULA = re.compile("\ue000(\\d+)\ue001")
_ESCAPED = re.compile(r"\\([%&_$#{}])")
_TIE = re.compile(r"(?<=\w)~(?=\w)")
_LINE_BREAK = re.compile(r"\\\\|\\(?:newline|linebreak|par|noindent|item)(?![a-zA-Z])")
# Old-style switches such as {\it text}.
_FONT_SWITCH = re.compile(r"\{\\(?:it|bf|em|sl|sc|rm|sf|tt)(?![a-zA-Z])\s*([^{}]*)\}")
REPLACEMENT_CHARACTER = "\ufffd"
# UTF-8 punctuation that was once read as Windows-1252; it is repaired, because punctuation is part of style.
_MOJIBAKE = {
    mark.encode().decode("cp1252", "ignore"): mark for mark in "\u2013\u2014\u2018\u2019\u201a\u201c\u201e\u2022\u2026"
}
_NEWLINES = re.compile("[\r\n\u2028\u2029]+")
_WHITESPACE = re.compile(r"\s+")


def has_formula(text: str | None) -> bool:
    """Tell whether a text contains a LaTeX formula.

    Args:
        text: Raw or normalized text.
    """
    return bool(text) and _FORMULA.search(text) is not None


def remove_formulas(text: str) -> str:
    """Replace every LaTeX formula with a space.

    Args:
        text: Normalized text.
    """
    return _FORMULA.sub(" ", text)


def _outside_formulas(text: str, transform: Callable[[str], str]) -> str:
    """Apply ``transform`` to the text while leaving every formula untouched."""
    formulas: list[str] = []

    def hide(match: re.Match[str]) -> str:
        formulas.append(match.group(0))
        return f"\ue000{len(formulas) - 1}\ue001"

    result = transform(_FORMULA.sub(hide, text))
    return _HIDDEN_FORMULA.sub(lambda match: formulas[int(match.group(1))], result)


def _unescape(text: str) -> str:
    # Some records are escaped twice, e.g. "&amp;lt;".
    while (unescaped := html.unescape(text)) != text:
        text = unescaped
    return text


def _strip_html(text: str) -> str:
    return _INLINE_TAGS.sub("", _BLOCK_TAGS.sub(" ", text))


def _strip_latex(text: str) -> str:
    text = _LINE_BREAK.sub(" ", text)
    text = _REFERENCES.sub("", text)
    text = _NAMED_LOGOS.sub(r"\1", text)
    text = _FONT_SWITCH.sub(r"\1", text)
    # Repeat to unwrap nested commands such as \textbf{\emph{x}}.
    while (unwrapped := _COMMAND_WITH_TEXT.sub(r"\1", text)) != text:
        text = unwrapped
    text = _ESCAPED.sub(r"\1", text)
    return _TIE.sub(" ", text)


def _repair_corrupted(text: str) -> str:
    for broken, mark in _MOJIBAKE.items():
        text = text.replace(broken, mark)
    return text.replace(REPLACEMENT_CHARACTER, "")


def _remove_control(text: str) -> str:
    # Control (Cc) and invisible format (Cf) characters, such as soft hyphens, are not part of the text.
    return "".join(char for char in text if char.isspace() or unicodedata.category(char)[0] != "C")


def _compose(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def _join_lines(text: str) -> str:
    return _NEWLINES.sub(" ", text)


def _collapse_whitespace(text: str) -> str:
    return _WHITESPACE.sub(" ", text).strip()


# Applied in this order; the names appear in the normalization report.
TRANSFORMS = (
    ("HTML entities", _unescape),
    ("HTML markup", lambda text: _outside_formulas(text, _strip_html)),
    ("LaTeX markup", lambda text: _outside_formulas(text, _strip_latex)),
    ("corrupted characters", _repair_corrupted),
    ("control characters", _remove_control),
    ("Unicode composition (NFC)", _compose),
    ("line breaks", _join_lines),
    ("redundant whitespace", _collapse_whitespace),
)


def normalize_with_changes(text: str | None) -> tuple[str | None, list[str]]:
    """Normalize a text and name the transformations that changed it.

    Args:
        text: Raw value from the repository.

    Returns:
        The cleaned text, or ``None`` when nothing remains, and the names of the applied changes.
    """
    changed: list[str] = []
    if not text:
        return None, changed
    for name, transform in TRANSFORMS:
        result = transform(text)
        if result != text:
            changed.append(name)
        text = result
    return text or None, changed


def normalize_text(text: str | None) -> str | None:
    """Remove markup, control and corrupted characters, line breaks and redundant whitespace.

    Args:
        text: Raw value from the repository.

    Returns:
        The cleaned text, or ``None`` when nothing remains.
    """
    return normalize_with_changes(text)[0]
