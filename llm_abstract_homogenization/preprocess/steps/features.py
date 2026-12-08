"""PDF section 2.3: new columns computed from the English abstract."""

import statistics
from collections import Counter

from llm_abstract_homogenization.preprocess.features import FEATURES, MATTR_WINDOW, text_features, words
from llm_abstract_homogenization.preprocess.markers import MAX_BASELINE_SHARE, marker_words
from llm_abstract_homogenization.preprocess.quality import is_analyzed
from llm_abstract_homogenization.preprocess.reporting import PERIOD_ORDER, Rows, StepReport

TITLE = "PDF section 2.3: text features of the English abstract"
MARKER_COLUMNS = ("en_marker_count", "en_has_marker", "en_marker_per_100w", "en_marker_words")
COLUMNS = (*(f"en_{name}" for name in FEATURES), *MARKER_COLUMNS)
INTEGER_COLUMNS = ("en_n_characters", "en_n_words", "en_n_sentences", "en_marker_count")
# Columns that are summarized in the report.
NUMERIC_COLUMNS = tuple(column for column in COLUMNS if column not in ("en_has_marker", "en_marker_words"))


def _distribution(rows: Rows) -> tuple[list[str], list[list[object]]]:
    table = []
    for column in NUMERIC_COLUMNS:
        for period in (*PERIOD_ORDER, "all"):
            values = [
                row[column] for row in rows if period in ("all", row["period"] or "outside") and row[column] is not None
            ]
            if len(values) > 1:
                cuts = statistics.quantiles(values, n=100, method="inclusive")
                numbers = [statistics.fmean(values), cuts[0], cuts[24], cuts[49], cuts[74], cuts[98]]
                table.append([column, period, len(values), *(round(number, 3) for number in numbers)])
    return ["column", "period", "count", "mean", "p1", "p25", "median", "p75", "p99"], table


def _top_markers(rows: Rows, used: Counter) -> tuple[list[str], list[list[object]]]:
    """Percentage of abstracts with each word, for the words used most after the LLMs."""
    sizes = Counter(row["period"] for row in rows if row["en_n_words"])
    top = sorted({word for word, _ in used}, key=lambda word: (-used[(word, "post")], word))[:30]
    table = [
        [word, *(round(100 * used[(word, p)] / sizes[p], 2) if sizes[p] else 0 for p in PERIOD_ORDER[:3])]
        for word in top
    ]
    return ["word", *(f"{period} %" for period in PERIOD_ORDER[:3])], table


def run(rows: Rows, context: dict) -> tuple[Rows, StepReport]:
    """Add the text features, in place. Missing and placeholder abstracts get none.

    Args:
        rows: Deduplicated theses.
        context: Unused.
    """
    tokens = []
    for row in rows:
        text = None if row["flag_placeholder_abstract_en"] else row["abstract_en"]
        features = text_features(text)
        row.update({f"en_{name}": value for name, value in features.items()})
        tokens.append([word.casefold() for word in words(text)] if text else [])

    baseline = (
        found
        for row, found in zip(rows, tokens, strict=True)
        if row["period"] == "before" and found and is_analyzed(row)
    )
    markers = marker_words(baseline)
    used: Counter = Counter()
    for row, found in zip(rows, tokens, strict=True):
        matches = [word for word in found if word in markers]
        used.update((word, row["period"]) for word in set(matches))
        row["en_marker_count"] = len(matches) if found else None
        row["en_has_marker"] = bool(matches) if found else None
        row["en_marker_per_100w"] = 100 * len(matches) / len(found) if found else None
        row["en_marker_words"] = sorted(set(matches))

    without_words = sum(row["en_n_words"] is None for row in rows)
    too_short = sum(row["en_n_words"] is not None and row["en_mattr50"] is None for row in rows)
    report = StepReport(
        metrics={
            "theses without features (no usable abstract)": without_words,
            f"abstracts shorter than {MATTR_WINDOW} words, so without MATTR": too_short,
            f"marker words (style words in at most {MAX_BASELINE_SHARE:.0%} of analyzed baseline texts)": len(markers),
        },
        tables={"Distribution per period": _distribution(rows), "Most frequent marker words": _top_markers(rows, used)},
    )
    return rows, report
