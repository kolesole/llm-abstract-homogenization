"""Rules that mark missing and invalid values. Rows are flagged, never removed."""

import re

MIN_ABSTRACT_WORDS = 30
TERMINAL_PUNCTUATION = ".!?…"
CLOSING_MARKS = ")]}\"'”“’»"
REPLACEMENT_CHARACTER = "�"
METADATA_COLUMNS = ("faculty", "department", "programme", "supervisor", "reviewer")

# Matched against the whole abstract, ignoring case and a final period.
_PLACEHOLDER = re.compile(
    r"(?:abstract|abstrakt|anotace|annotation|summary|todo|tbd|test|none|null|n\s*/?\s*a|není|neuvedeno"
    r"|není k dispozici|not available|no abstract|viz .{0,40}|see (?:the )?(?:thesis|attachment|text).{0,20}"
    r"|[-–—_.?*x\s]+)\.?",
    re.IGNORECASE,
)


def is_placeholder(text: str) -> bool:
    """Tell whether an abstract only stands in for a missing one.

    Args:
        text: Normalized abstract.
    """
    return _PLACEHOLDER.fullmatch(text) is not None or text.casefold().startswith("lorem ipsum")


def abstract_flags(text: str | None) -> dict[str, bool]:
    """Evaluate one abstract.

    A missing or placeholder abstract is not additionally reported as short or truncated.

    Args:
        text: Normalized abstract.
    """
    missing = not text
    placeholder = not missing and is_placeholder(text)
    usable = not missing and not placeholder
    return {
        "missing": missing,
        "placeholder": placeholder,
        "short": usable and len(text.split()) < MIN_ABSTRACT_WORDS,
        "truncated": usable and not text.rstrip(CLOSING_MARKS + " ").endswith(tuple(TERMINAL_PUNCTUATION)),
    }


def quality_flags(row: dict[str, object]) -> dict[str, bool]:
    """Compute all ``flag_*`` columns that depend on a single thesis.

    Args:
        row: Cleaned row.
    """
    flags: dict[str, bool] = {}
    for lang in ("cs", "en"):
        for name, value in abstract_flags(row[f"abstract_{lang}"]).items():
            flags[f"flag_{name}_abstract_{lang}"] = value
        texts = (row[f"title_{lang}"], row[f"abstract_{lang}"])
        flags[f"flag_corrupted_text_{lang}"] = any(REPLACEMENT_CHARACTER in text for text in texts if text)
    flags["flag_missing_metadata"] = any(not row[column] for column in METADATA_COLUMNS)
    return flags
