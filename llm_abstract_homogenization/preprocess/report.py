"""Report on flagged theses and on the completeness of the download."""

from collections import Counter
from pathlib import Path

import pandas as pd

PERIOD_ORDER = ("before", "transition", "post", "outside")


def flag_counts(table: pd.DataFrame) -> pd.DataFrame:
    """Count flagged theses per flag, faculty and period.

    Args:
        table: Final table of theses.

    Returns:
        Columns ``flag``, ``faculty``, ``period``, ``flagged``, ``total`` and ``share``.
    """
    flags = [column for column in table.columns if column.startswith("flag_")]
    keyed = table.assign(
        faculty=table["faculty"].fillna("(unknown)"),
        period=table["period"].fillna("outside"),
    )
    grouped = keyed.groupby(["faculty", "period"])[flags]
    flagged = grouped.sum().melt(var_name="flag", value_name="flagged", ignore_index=False).reset_index()
    totals = grouped.size().rename("total").reset_index()
    counts = flagged.merge(totals, on=["faculty", "period"])
    counts["share"] = (counts["flagged"] / counts["total"]).round(4)
    return counts[["flag", "faculty", "period", "flagged", "total", "share"]]


def _markdown_table(header: list[str], rows: list[list[object]]) -> str:
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join("| " + " | ".join(str(cell) for cell in line) + " |" for line in lines)


def _share_table(counts: pd.DataFrame, group: str) -> str:
    summed = counts.groupby(["flag", group])[["flagged", "total"]].sum()
    present = set(counts[group])
    columns = [p for p in PERIOD_ORDER if p in present] if group == "period" else sorted(present)
    rows = []
    for flag in dict.fromkeys(counts["flag"]):
        cells = [flag]
        for column in columns:
            if (flag, column) in summed.index:
                flagged, total = summed.loc[(flag, column)]
                cells.append(f"{flagged} ({flagged / total:.1%})")
            else:
                cells.append("0")
        rows.append(cells)
    return _markdown_table(["flag", *columns], rows)


def _completeness_table(table: pd.DataFrame, expected: dict[str, dict[str, int]], years: range) -> str:
    found = Counter(zip(table["year"], table["thesis_type"], strict=True))
    rows = []
    for year in years:
        for kind, count in expected.get(str(year), {}).items():
            rows.append([year, kind, found[(year, kind)], count, found[(year, kind)] - count])
    return _markdown_table(["year", "type", "in table", "search API", "difference"], rows)


def write_report(
    table: pd.DataFrame,
    manifest: dict[str, object],
    skipped: dict[str, int],
    years: range,
    output_dir: Path,
) -> None:
    """Write ``report.md`` and ``flag_counts.csv``.

    Args:
        table: Final table of theses.
        manifest: Manifest of the download.
        skipped: Number of records left out, per reason.
        years: Years of issue included in the table.
        output_dir: Directory of the processed data.
    """
    counts = flag_counts(table)
    counts.to_csv(output_dir / "flag_counts.csv", index=False)
    sections = [
        "# Data quality report",
        f"Downloaded: {manifest['finished_at']}. Years: {years.start}-{years.stop - 1}. Theses: {len(table)}.",
        "## Records left out",
        _markdown_table(["reason", "records"], [[reason, count] for reason, count in skipped.items()]),
        "## Completeness",
        _completeness_table(table, manifest.get("expected_counts", {}), years),
        "## Flags by period",
        _share_table(counts, "period"),
        "## Flags by faculty",
        "\n\n".join(
            f"### {faculty}\n\n{_share_table(counts[counts['faculty'] == faculty], 'period')}"
            for faculty in sorted(set(counts["faculty"]))
        ),
    ]
    (output_dir / "report.md").write_text("\n\n".join(sections) + "\n", "utf-8")
