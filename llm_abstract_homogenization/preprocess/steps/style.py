"""PDF section 2.3: style features and style similarity of the English abstract."""

import statistics

import numpy as np

from llm_abstract_homogenization.preprocess.quality import is_analyzed
from llm_abstract_homogenization.preprocess.reporting import PERIOD_ORDER, Rows, StepReport
from llm_abstract_homogenization.preprocess.style import (
    WINDOW_WORDS,
    parse_texts,
    similarity_to_group,
    style_vector,
)

TITLE = "PDF section 2.3: style features and style similarity"
# Name of the column, and whether only the first words are used.
SIMILARITIES = (("style_similarity", False), ("style_similarity_75w", True))


def run(rows: Rows, context: dict) -> tuple[Rows, StepReport]:
    """Add the style features and the similarity within faculty and year, in place.

    Only analyzed theses get them, so that excluded texts do not change the similarity of the others.

    Args:
        rows: Theses with text features.
        context: Unused.
    """
    analyzed = [row for row in rows if is_analyzed(row)]
    if not analyzed:
        return rows, StepReport(metrics={"theses with style features": 0})
    full, window, in_window = [], [], []
    for tokens, sentence_of in parse_texts([row["abstract_en"] for row in analyzed]):
        full.append(style_vector(tokens, len(set(sentence_of))))
        long_enough = len(tokens) >= WINDOW_WORDS
        in_window.append(long_enough)
        if long_enough:
            window.append(style_vector(tokens[:WINDOW_WORDS], len(set(sentence_of[:WINDOW_WORDS]))))

    names = list(full[0])
    for row in rows:
        row.update(dict.fromkeys([f"style_{name}" for name in names] + [column for column, _ in SIMILARITIES]))
    for row, features in zip(analyzed, full, strict=True):
        row.update({f"style_{name}": value for name, value in features.items()})

    for column, windowed in SIMILARITIES:
        members = [row for row, long_enough in zip(analyzed, in_window, strict=True) if long_enough or not windowed]
        vectors = np.array([[features[name] for name in names] for features in (window if windowed else full)])
        reference = np.array([row["period"] == "before" for row in members])
        # A reference is needed for the common scale.
        if not reference.any():
            continue
        groups = [(row["faculty"], row["year"]) for row in members]
        for row, value in zip(members, similarity_to_group(vectors, groups, reference), strict=True):
            row[column] = None if np.isnan(value) else float(value)

    table = []
    for column, _ in SIMILARITIES:
        for period in PERIOD_ORDER[:3]:
            values = [row[column] for row in rows if row["period"] == period and row[column] is not None]
            if values:
                table.append([column, period, len(values), round(statistics.fmean(values), 4)])
    report = StepReport(
        metrics={"theses with style features": len(analyzed), "style features": len(names)},
        tables={"Mean style similarity within faculty and year": (["column", "period", "count", "mean"], table)},
    )
    return rows, report
