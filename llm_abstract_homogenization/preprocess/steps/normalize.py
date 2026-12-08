"""PDF item 3: text normalization."""

from collections import Counter

from llm_abstract_homogenization.preprocess.repair import (
    HEAVILY_GLUED,
    REPAIRS,
    build_vocabulary,
    count_glued_words,
    repair_with_changes,
)
from llm_abstract_homogenization.preprocess.reporting import PERIOD_ORDER, Rows, StepReport
from llm_abstract_homogenization.preprocess.steps.standardize import period_of
from llm_abstract_homogenization.preprocess.text import (
    REPLACEMENT_CHARACTER,
    TRANSFORMS,
    has_formula,
    normalize_with_changes,
)

TITLE = "PDF item 3: text normalization"
TEXT_COLUMNS = ("title_en", "abstract_en", "department", "programme")
KEYWORD_COLUMNS = ("keywords_en",)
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

    repaired: Counter = Counter()
    vocabulary = build_vocabulary(row[column] for row in rows for column in ("title_en", "abstract_en"))

    def repair(row: dict, column: str) -> list[str]:
        value = row[column]
        result, changed = repair_with_changes(value, vocabulary, title=column == "title_en")
        for change in changed:
            repaired[(change, period_of(row["year"]) or "outside")] += 1
            if column == "abstract_en" and shown[change] < EXAMPLES_PER_CHANGE:
                shown[change] += 1
                examples.append(_example(row["handle"], column, change, value, result))
        row[column] = result
        return changed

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
        texts = (row["title_en"], row["abstract_en"])
        row["flag_corrupted_text_en"] = any(REPLACEMENT_CHARACTER in text for text in texts if text)
        repair(row, "title_en")
        changed = repair(row, "abstract_en")
        row["flag_translator_footer_en"] = "translator footer" in changed
        row["flag_lookalike_letters_en"] = "lookalike letters" in changed
        for column in TEXT_COLUMNS:
            row[column] = clean(row, column, row[column])
        for column in KEYWORD_COLUMNS:
            row[column] = list(filter(None, (clean(row, column, value) for value in row[column])))

    for row in rows:
        row["flag_has_formula_en"] = has_formula(row["abstract_en"])
        glued = count_glued_words(row["abstract_en"], vocabulary)
        row["flag_glued_words_en"] = glued > 0
        row["flag_heavily_glued_words_en"] = glued >= HEAVILY_GLUED

    columns = [*TEXT_COLUMNS, *KEYWORD_COLUMNS]
    report = StepReport(
        metrics={
            "values changed by anything": sum(changes.values()),
            "theses with unrecoverable characters (U+FFFD)": sum(row["flag_corrupted_text_en"] for row in rows),
            "abstracts with LaTeX formulas, which are kept as written": sum(row["flag_has_formula_en"] for row in rows),
            "abstracts with words written together": sum(row["flag_glued_words_en"] for row in rows),
        },
        tables={
            "Titles and abstracts repaired, per period": (
                ["repair", *PERIOD_ORDER],
                [[name, *(repaired[(name, period)] for period in PERIOD_ORDER)] for name, *_ in REPAIRS],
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
