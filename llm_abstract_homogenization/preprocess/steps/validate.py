"""PDF item 2: missing values and invalid abstracts."""

import statistics

from llm_abstract_homogenization.preprocess.quality import (
    METADATA_COLUMNS,
    MIN_ABSTRACT_WORDS,
    abstract_flags,
    quality_flags,
)
from llm_abstract_homogenization.preprocess.reporting import (
    LANGUAGES,
    PERIOD_ORDER,
    Rows,
    StepReport,
    count_by_period,
    share,
)

TITLE = "PDF item 2: missing values and invalid abstracts"
CHECKED_COLUMNS = (*METADATA_COLUMNS, "language", "title_cs", "title_en", "keywords_cs", "keywords_en")


def _length_table(rows: Rows) -> tuple[list[str], list[list[object]]]:
    table = []
    for lang in LANGUAGES:
        for period in PERIOD_ORDER:
            words = [
                len(row[f"abstract_{lang}"].split())
                for row in rows
                if (row["period"] or "outside") == period and row[f"abstract_{lang}"]
            ]
            if len(words) > 1:
                cuts = statistics.quantiles(words, n=100, method="inclusive")
                table.append([lang, period, len(words), min(words), cuts[0], cuts[49], cuts[98], max(words)])
    return ["abstract", "period", "count", "min", "p1", "median", "p99", "max"], table


def run(rows: Rows, context: dict) -> tuple[Rows, StepReport]:
    """Add the flags of missing metadata and invalid abstracts, in place.

    Args:
        rows: Standardized theses.
        context: Unused.
    """
    invalid = []
    for row in rows:
        row.update(quality_flags(row))
        for lang in LANGUAGES:
            text = row[f"abstract_{lang}"]
            for issue, present in abstract_flags(text).items():
                if present and issue != "missing":
                    invalid.append(
                        {
                            "handle": row["handle"],
                            "abstract": lang,
                            "issue": issue,
                            "words": len(text.split()),
                            "start": text[:100],
                            "end": text[-60:],
                        }
                    )

    flags = [f"flag_{issue}_abstract_{lang}" for issue in abstract_flags(None) for lang in LANGUAGES]
    report = StepReport(
        metrics={"short means fewer words than": MIN_ABSTRACT_WORDS},
        tables={
            "Flagged theses per period": count_by_period(rows, [*flags, "flag_missing_metadata"]),
            "Missing values per field": (
                ["field", "missing"],
                [[column, share(sum(not row[column] for row in rows), len(rows))] for column in CHECKED_COLUMNS],
            ),
            "Abstract length in words": _length_table(rows),
        },
        details={"invalid_abstracts": invalid},
    )
    return rows, report
