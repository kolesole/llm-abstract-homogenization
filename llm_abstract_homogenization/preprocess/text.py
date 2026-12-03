"""Normalization of free text that keeps letters, diacritics and punctuation."""

import html
import re
import unicodedata

# A tag may only carry name="value" attributes, so that "a<b and c>d" stays untouched.
_ATTRIBUTES = r"""(?:\s+[\w:-]+\s*=\s*(?:"[^"<>]*"|'[^'<>]*'|[^\s"'<>]+))*\s*/?>"""
_BLOCK_TAGS = re.compile(r"</?(?:p|br|div|ul|ol|li|table|tr|td|h[1-6])" + _ATTRIBUTES, re.IGNORECASE)
_INLINE_TAGS = re.compile(r"</?(?:a|b|i|u|em|strong|sub|sup|span|font)" + _ATTRIBUTES, re.IGNORECASE)
_REFERENCES = re.compile(r"\\(?:cite[tp]?|ref|label)\*?\{[^{}]*\}")
_COMMAND_WITH_TEXT = re.compile(r"\\[a-zA-Z]+\*?\{([^{}]*)\}")
_NAMED_LOGOS = re.compile(r"\\(LaTeX|TeX)\b(?:\{\})?")
_MATH = re.compile(r"\$([^$]*[\\^_][^$]*)\$")
_MATH_COMMAND = re.compile(r"\\[a-zA-Z]+")
_ESCAPED = re.compile(r"\\([%&_$#{}])")
_TIE = re.compile(r"(?<=\w)~(?=\w)")
_LINE_BREAK = re.compile(r"\\\\|\\(?:newline|linebreak|par|noindent|item)(?![a-zA-Z])")
# Old-style switches such as {\it text}.
_FONT_SWITCH = re.compile(r"\{\\(?:it|bf|em|sl|sc|rm|sf|tt)(?![a-zA-Z])\s*([^{}]*)\}")
_WHITESPACE = re.compile(r"\s+")


def _strip_latex(text: str) -> str:
    text = _LINE_BREAK.sub(" ", text)
    text = _REFERENCES.sub("", text)
    text = _NAMED_LOGOS.sub(r"\1", text)
    text = _FONT_SWITCH.sub(r"\1", text)
    # Repeat to unwrap nested commands such as \textbf{\emph{x}}.
    while (unwrapped := _COMMAND_WITH_TEXT.sub(r"\1", text)) != text:
        text = unwrapped
    text = _MATH.sub(lambda match: _MATH_COMMAND.sub("", match.group(1)), text)
    text = _ESCAPED.sub(r"\1", text)
    return _TIE.sub(" ", text)


def normalize_text(text: str | None) -> str | None:
    """Remove markup, control characters and redundant whitespace.

    Args:
        text: Raw value from the repository.

    Returns:
        The cleaned text, or ``None`` when nothing remains.
    """
    if not text:
        return None
    # Some records are escaped twice, e.g. "&amp;lt;".
    while (unescaped := html.unescape(text)) != text:
        text = unescaped
    text = _BLOCK_TAGS.sub(" ", text)
    text = _INLINE_TAGS.sub("", text)
    text = _strip_latex(text)
    # Control (Cc) and invisible format (Cf) characters, such as soft hyphens, are not part of the text.
    text = "".join(
        " " if char.isspace() else char for char in text if char.isspace() or unicodedata.category(char)[0] != "C"
    )
    text = _WHITESPACE.sub(" ", unicodedata.normalize("NFC", text)).strip()
    return text or None
