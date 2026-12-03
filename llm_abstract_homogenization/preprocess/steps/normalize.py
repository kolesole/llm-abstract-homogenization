"""PDF item 3: text normalization."""

from collections import Counter

from llm_abstract_homogenization.preprocess.reporting import LANGUAGES, Rows, StepReport
from llm_abstract_homogenization.preprocess.text import (
    REPLACEMENT_CHARACTER,
    TRANSFORMS,
    has_formula,
    normalize_with_changes,
)

TITLE = "PDF item 3: text normalization"
TEXT_COLUMNS = ("title_cs", "title_en", "abstract_cs", "abstract_en", "department", "programme")
KEYWORD_COLUMNS = ("keywords_cs", "keywords_en")
EXAMPLES_PER_CHANGE = 20
# Line breaks and spaces are too common to be worth showing.
NO_EXAMPLES = ("line breaks", "redundant whitespace")


def _example(handle: str, column: str, change: str, before: str, after: str | None) -> dict[str, object]:
    after = after or ""
    # Show the surroundings of the first difference.
    first = next((i for i, (a, b) in enumerate(zip(before, after, strict=False)) if a != b), 0)
    start = max(first - 40, 0)
    return {
        "handle": handle,
        "column": column,
        "change": change,
        "before": before[start : start + 120],
        "after": after[start : start + 120],
    }


def run(rows: Rows, context: dict) -> tuple[Rows, StepReport]:
    """Clean all texts in place and flag values that contained corrupted characters.

    Args:
        rows: Extracted theses.
        context: Unused.
    """
    changes: Counter = Counter()
    examples = []
    shown: Counter = Counter()
    emptied: Counter = Counter()

    def clean(row: dict, column: str, value: str | None) -> str | None:
        result, changed = normalize_with_changes(value)
        for change in changed:
            changes[(change, column)] += 1
            if change not in NO_EXAMPLES and shown[change] < EXAMPLES_PER_CHANGE:
                shown[change] += 1
                examples.append(_example(row["handle"], column, change, value, result))
        if value and not result:
            emptied[column] += 1
        return result

    for row in rows:
        for lang in LANGUAGES:
            texts = (row[f"title_{lang}"], row[f"abstract_{lang}"])
            row[f"flag_corrupted_text_{lang}"] = any(REPLACEMENT_CHARACTER in text for text in texts if text)
        for column in TEXT_COLUMNS:
            row[column] = clean(row, column, row[column])
        for column in KEYWORD_COLUMNS:
            row[column] = list(filter(None, (clean(row, column, value) for value in row[column])))

    for row in rows:
        for lang in LANGUAGES:
            row[f"flag_has_formula_{lang}"] = has_formula(row[f"abstract_{lang}"])

    columns = [*TEXT_COLUMNS, *KEYWORD_COLUMNS]
    report = StepReport(
        metrics={
            "values changed by anything": sum(changes.values()),
            "theses with unrecoverable characters (U+FFFD)": sum(
                row["flag_corrupted_text_cs"] or row["flag_corrupted_text_en"] for row in rows
            ),
        },
        tables={
            "Abstracts with LaTeX formulas, which are kept as written": (
                ["abstract", "theses"],
                [[lang, sum(row[f"flag_has_formula_{lang}"] for row in rows)] for lang in LANGUAGES],
            ),
            "Values changed, per kind of change and column": (
                ["change", *columns],
                [[name, *(changes[(name, column)] for column in columns)] for name, _ in TRANSFORMS],
            ),
            "Values left empty after cleaning": (["column", "values"], [[c, emptied[c]] for c in columns]),
        },
        details={"normalization_examples": examples},
    )
    return rows, report
