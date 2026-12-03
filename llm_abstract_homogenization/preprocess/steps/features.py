"""PDF section 2.3: new columns computed from the English abstract."""

import statistics

from llm_abstract_homogenization.preprocess.features import FEATURES, MATTR_WINDOW, text_features
from llm_abstract_homogenization.preprocess.reporting import PERIOD_ORDER, Rows, StepReport

TITLE = "PDF section 2.3: text features of the English abstract"
COLUMNS = tuple(f"en_{name}" for name in FEATURES)
INTEGER_COLUMNS = ("en_n_words", "en_n_sentences")


def _distribution(rows: Rows) -> tuple[list[str], list[list[object]]]:
    table = []
    for column in COLUMNS:
        for period in (*PERIOD_ORDER, "all"):
            values = [
                row[column] for row in rows if period in ("all", row["period"] or "outside") and row[column] is not None
            ]
            if len(values) > 1:
                cuts = statistics.quantiles(values, n=100, method="inclusive")
                numbers = [statistics.fmean(values), cuts[0], cuts[24], cuts[49], cuts[74], cuts[98]]
                table.append([column, period, len(values), *(round(number, 3) for number in numbers)])
    return ["column", "period", "count", "mean", "p1", "p25", "median", "p75", "p99"], table


def run(rows: Rows, context: dict) -> tuple[Rows, StepReport]:
    """Add the text features, in place. Missing and placeholder abstracts get none.

    Args:
        rows: Deduplicated theses.
        context: Unused.
    """
    for row in rows:
        text = None if row["flag_placeholder_abstract_en"] else row["abstract_en"]
        features = text_features(text)
        row.update({f"en_{name}": value for name, value in features.items()})

    without_words = sum(row["en_n_words"] is None for row in rows)
    too_short = sum(row["en_n_words"] is not None and row["en_mattr50"] is None for row in rows)
    report = StepReport(
        metrics={
            "theses without features (no usable abstract)": without_words,
            f"abstracts shorter than {MATTR_WINDOW} words, so without MATTR": too_short,
        },
        tables={"Distribution per period": _distribution(rows)},
    )
    return rows, report
