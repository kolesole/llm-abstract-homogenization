"""Summary of all flags per faculty and period."""

from pathlib import Path

import pandas as pd

from llm_abstract_homogenization.preprocess.reporting import PERIOD_ORDER, markdown_table, share


def flag_counts(table: pd.DataFrame) -> pd.DataFrame:
    """Count flagged theses per flag, faculty and period.

    Args:
        table: Final table of theses.

    Returns:
        Columns ``flag``, ``faculty``, ``period``, ``flagged``, ``total`` and ``share``.
    """
    flags = [column for column in table.columns if column.startswith("flag_")]
    keyed = table.assign(faculty=table["faculty"].fillna("(unknown)"), period=table["period"].fillna("outside"))
    grouped = keyed.groupby(["faculty", "period"])[flags]
    flagged = grouped.sum().melt(var_name="flag", value_name="flagged", ignore_index=False).reset_index()
    totals = grouped.size().rename("total").reset_index()
    counts = flagged.merge(totals, on=["faculty", "period"])
    counts["share"] = (counts["flagged"] / counts["total"]).round(4)
    return counts[["flag", "faculty", "period", "flagged", "total", "share"]]


def _share_table(counts: pd.DataFrame) -> str:
    summed = counts.groupby(["flag", "period"])[["flagged", "total"]].sum()
    periods = [period for period in PERIOD_ORDER if period in set(counts["period"])]
    rows = []
    for flag in dict.fromkeys(counts["flag"]):
        cells = [flag]
        for period in periods:
            present = (flag, period) in summed.index
            cells.append(share(*summed.loc[(flag, period)]) if present else "-")
        rows.append(cells)
    return markdown_table(["flag", *periods], rows)


def write_summary(table: pd.DataFrame, context: dict[str, object], reports_dir: Path) -> None:
    """Write ``summary.md`` and ``flag_counts.csv``.

    Args:
        table: Final table of theses.
        context: Facts about the run.
        reports_dir: Directory of the aggregated reports.
    """
    reports_dir.mkdir(parents=True, exist_ok=True)
    counts = flag_counts(table)
    counts.to_csv(reports_dir / "flag_counts.csv", index=False)
    sections = [
        "# Flags of all preprocessing steps",
        markdown_table(["fact", "value"], [*context.items(), ("theses", len(table))]),
        "A rule that excludes far more theses of one period than of another can bias the comparison.",
        "## Flags by period",
        _share_table(counts),
        "## Flags by faculty",
        *(
            f"### {faculty}\n\n{_share_table(counts[counts['faculty'] == faculty])}"
            for faculty in sorted(set(counts["faculty"]))
        ),
    ]
    (reports_dir / "summary.md").write_text("\n\n".join(sections) + "\n", "utf-8")
