"""What every step records, and how it is written down."""

import csv
import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

Rows = list[dict[str, object]]
PERIOD_ORDER = ("before", "transition", "post", "outside")
LANGUAGES = ("cs", "en")


@dataclass
class StepReport:
    """Results of one step.

    Aggregated ``metrics`` and ``tables`` contain no personal data and may be committed; ``details``
    list single theses and stay next to the data.
    """

    metrics: dict[str, object] = field(default_factory=dict)
    tables: dict[str, tuple[list[str], list[list[object]]]] = field(default_factory=dict)
    details: dict[str, Rows] = field(default_factory=dict)


def markdown_table(header: Sequence[object], rows: Sequence[Sequence[object]]) -> str:
    """Format a Markdown table.

    Args:
        header: Column names.
        rows: Cells of every row.
    """
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join("| " + " | ".join(str(cell) for cell in line) + " |" for line in lines)


def share(count: int, total: int) -> str:
    """Format a count with its share of a total.

    Args:
        count: Part.
        total: Whole.
    """
    return f"{count} ({count / total:.1%})" if total else str(count)


def count_by_period(rows: Rows, columns: Sequence[str]) -> tuple[list[str], list[list[object]]]:
    """Count theses with a true value in boolean columns, per period.

    Args:
        rows: Theses.
        columns: Names of boolean columns.

    Returns:
        Header and rows of a table with counts and shares.
    """
    groups = {name: [row for row in rows if (row["period"] or "outside") == name] for name in PERIOD_ORDER}
    groups = {name: members for name, members in groups.items() if members}
    table = [
        [column]
        + [share(sum(bool(row[column]) for row in members), len(members)) for members in groups.values()]
        + [share(sum(bool(row[column]) for row in rows), len(rows))]
        for column in columns
    ]
    return ["", *groups, "all"], table


def write_details(path: Path, records: Rows) -> None:
    """Write single-thesis details as CSV.

    Args:
        path: Target file.
        records: Dictionaries with equal keys.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        if records:
            writer = csv.DictWriter(file, fieldnames=list(records[0]))
            writer.writeheader()
            writer.writerows(records)


def write_step_report(
    reports_dir: Path,
    details_dir: Path,
    file_stem: str,
    title: str,
    report: StepReport,
    context: dict[str, object],
) -> None:
    """Write the Markdown report and details of a step and append it to the run log.

    Args:
        reports_dir: Directory of the aggregated reports.
        details_dir: Directory of the per-thesis details.
        file_stem: Name of the step, used for the files.
        title: Heading of the report.
        report: Results of the step.
        context: Facts about the run, such as the snapshot date and the duration.
    """
    reports_dir.mkdir(parents=True, exist_ok=True)
    finished = datetime.now(UTC).isoformat(timespec="seconds")
    facts = {"run at": finished, **context, **report.metrics}
    sections = [f"# {title}", markdown_table(["fact", "value"], list(facts.items()))]
    sections += [f"## {name}\n\n{markdown_table(*table)}" for name, table in report.tables.items()]
    for name, records in report.details.items():
        write_details(details_dir / f"{name}.csv", records)
        sections.append(f"Per-thesis details ({len(records)} rows): `{(details_dir / f'{name}.csv').as_posix()}`")
    (reports_dir / f"{file_stem}.md").write_text("\n\n".join(sections) + "\n", "utf-8")
    with (reports_dir / "run_log.jsonl").open("a", encoding="utf-8") as log:
        log.write(json.dumps({"step": file_stem, **facts}, ensure_ascii=False) + "\n")
