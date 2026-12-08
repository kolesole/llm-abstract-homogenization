"""Rules that mark missing and invalid values. Rows are flagged, never removed."""

import re
from functools import cache

from wordfreq import top_n_list, zipf_frequency

from llm_abstract_homogenization.preprocess.features import words

MIN_ABSTRACT_WORDS = 30
TERMINAL_PUNCTUATION = ".!?…"
CLOSING_MARKS = ")]}\"'”“’»"
# A last word rarer than this (Zipf scale) that begins a common word was cut.
RARE_WORD = 2.0
# A text that ends like this stops in the middle of a sentence.
CUT_MARKS = ",;:-–—("
CUT_WORDS = frozenset(
    [
        *("the", "a", "an", "of", "and", "or", "to", "in", "for", "with", "on", "by", "is", "are", "be", "was"),
        *("which", "that", "as", "from", "this", "these", "their", "its", "at", "will", "can", "has", "have"),
    ]
)
METADATA_COLUMNS = ("faculty", "department", "programme", "supervisor", "reviewer")

# Matched against the whole abstract, ignoring case and a final period.
_PLACEHOLDER = re.compile(
    r"(?:abstract|abstrakt|anotace|annotation|summary|todo|tbd|test|none|null|n\s*/?\s*a|není|neuvedeno"
    r"|není k dispozici|not available|no abstract|viz .{0,40}|see (?:the )?(?:thesis|attachment|text).{0,20}"
    r"|[-–—_.?*x\s]+)\.?",
    re.IGNORECASE,
)


# A thesis with any of these flags is left out of the analysis. The other flags only inform.
EXCLUDING_FLAGS = (
    "flag_missing_abstract_en",
    "flag_placeholder_abstract_en",
    "flag_title_only_abstract_en",
    "flag_short_abstract_en",
    "flag_truncated_abstract_en",
    "flag_wrong_language_en",
    "flag_heavily_glued_words_en",
    "flag_duplicate_abstract_en",
    "flag_duplicate_record",
)


def is_analyzed(row: dict[str, object]) -> bool:
    """Tell whether a thesis belongs to the analysis.

    Args:
        row: Thesis with all flags.
    """
    return not any(row[flag] for flag in EXCLUDING_FLAGS)


def is_placeholder(text: str) -> bool:
    """Tell whether an abstract only stands in for a missing one.

    Args:
        text: Normalized abstract.
    """
    return _PLACEHOLDER.fullmatch(text) is not None or text.casefold().startswith(("lorem ipsum", "sed ut perspiciatis"))


@cache
def _word_starts() -> frozenset[str]:
    """All proper beginnings of common English words."""
    return frozenset(word[:length] for word in top_n_list("en", 50000) for length in range(4, len(word)))


def is_truncated(text: str) -> bool:
    """Tell whether an abstract stops in the middle of a sentence or of a word.

    A missing final period alone does not count, because such texts are mostly complete.

    Args:
        text: Normalized abstract.
    """
    end = text.rstrip(CLOSING_MARKS + " ")
    if not end or end.endswith(tuple(TERMINAL_PUNCTUATION)):
        return False
    last = end.split()[-1]
    if end.endswith(tuple(CUT_MARKS)) or last.casefold() in CUT_WORDS:
        return True
    return last.isalpha() and last.islower() and zipf_frequency(last, "en") < RARE_WORD and last in _word_starts()


def repeats_title(text: str, title: str | None) -> bool:
    """Tell whether an abstract is only the title, possibly written several times.

    Args:
        text: Normalized abstract.
        title: Normalized title.
    """
    text_words, title_words = (" ".join(re.findall(r"\w+", value.casefold())) for value in (text, title or ""))
    return bool(text_words and title_words) and not text_words.replace(title_words, "").strip()


def abstract_flags(text: str | None, title: str | None = None) -> dict[str, bool]:
    """Evaluate one abstract.

    A missing or placeholder abstract is not additionally reported as short or truncated.

    Args:
        text: Normalized abstract.
        title: Normalized title.
    """
    missing = not text
    placeholder = not missing and is_placeholder(text)
    usable = not missing and not placeholder
    return {
        "missing": missing,
        "placeholder": placeholder,
        "short": usable and len(words(text)) < MIN_ABSTRACT_WORDS,
        "truncated": usable and is_truncated(text),
        "title_only": usable and repeats_title(text, title),
    }


def quality_flags(row: dict[str, object]) -> dict[str, bool]:
    """Compute all ``flag_*`` columns that depend on a single thesis.

    Args:
        row: Cleaned row.
    """
    flags = {
        f"flag_{name}_abstract_en": value for name, value in abstract_flags(row["abstract_en"], row["title_en"]).items()
    }
    flags["flag_missing_metadata"] = any(not row[column] for column in METADATA_COLUMNS)
    return flags
