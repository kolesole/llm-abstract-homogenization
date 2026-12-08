"""Build one row per thesis from the raw JSON/XML records."""

import json
from collections import Counter
from pathlib import Path

from llm_abstract_homogenization.preprocess.parse import date_issued, iter_records, thesis_type, to_row
from llm_abstract_homogenization.preprocess.reporting import Rows, StepReport
from llm_abstract_homogenization.preprocess.standardize import clean_name, name_key

TITLE = "Extraction of theses (and duplicate records by identifier)"
TYPES = ("bachelor", "master")


def _distribution(found: Counter) -> tuple[list[str], list[list[object]]]:
    """Reproduce the table of theses per year of issue and type."""
    years = sorted({year for year, _ in found if year is not None}) + [None]
    rows = [
        [year or "no year", found[(year, "bachelor")], found[(year, "master")], sum(found[(year, k)] for k in TYPES)]
        for year in years
    ]
    totals = [sum(row[column] for row in rows) for column in (1, 2, 3)]
    return ["year", "bachelor", "master", "total"], [*rows, ["all", *totals]]


def _completeness(found: Counter, expected: dict[str, dict[str, int]], years: range) -> list[list[object]]:
    return [
        [year, kind, found[(year, kind)], count, found[(year, kind)] - count]
        for year in years
        for kind, count in expected.get(str(year), {}).items()
    ]


def run(rows: Rows, context: dict) -> tuple[Rows, StepReport]:
    """Read the theses of the wanted years from the raw download.

    A record harvested twice is kept once, in its newest version.

    Args:
        rows: Ignored, this is the first step.
        context: ``raw_dir``, ``years`` and ``manifest``.
    """
    raw_dir: Path = context["raw_dir"]
    years: range = context["years"]
    set_names = json.loads((raw_dir / "sets.json").read_text("utf-8"))
    faculty_sets = set(json.loads((raw_dir / "faculties.json").read_text("utf-8")))

    # Whole records need a lot of memory, so only what is used later is kept.
    latest: dict[str, tuple[str, bool, str | None, int | None, dict | None]] = {}
    skipped = dict.fromkeys(["repeated handle", "deleted", "not a thesis", "no year of issue", "other year"], 0)
    records_read = 0
    for record in iter_records(raw_dir / "pages"):
        records_read += 1
        previous = latest.get(record.handle)
        if previous:
            skipped["repeated handle"] += 1
            if previous[0] > record.datestamp:
                continue
        kind = None if record.deleted else thesis_type(record)
        issued = date_issued(record)
        year = issued[1] if issued else None
        row = None
        if kind and year in years:
            row = to_row(record, faculty_sets, set_names)
            # Only used to find the same thesis uploaded twice; the author is not part of the dataset.
            row["author_key"] = name_key(clean_name(record.first("dc.contributor.author") or ""))
        latest[record.handle] = (record.datestamp, record.deleted, kind, year, row)

    extracted: Rows = []
    found: Counter = Counter()
    without_year = []
    for handle in sorted(latest):
        _, deleted, kind, year, row = latest[handle]
        if deleted:
            skipped["deleted"] += 1
        elif not kind:
            skipped["not a thesis"] += 1
        else:
            found[(year, kind)] += 1
            if not year:
                skipped["no year of issue"] += 1
                without_year.append({"handle": handle, "thesis_type": kind})
            elif row is None:
                skipped["other year"] += 1
            else:
                extracted.append(row)

    report = StepReport(
        metrics={
            "records read": records_read,
            "theses of all years": sum(found.values()),
            "theses extracted": len(extracted),
        },
        tables={
            "Records left out": (["reason", "records"], [list(item) for item in skipped.items()]),
            "Theses in the repository by year of issue": _distribution(found),
            "Completeness against the search API": (
                ["year", "type", "extracted", "search API", "difference"],
                _completeness(found, context["manifest"].get("expected_counts", {}), years),
            ),
        },
        details={"theses_without_year": without_year},
    )
    return extracted, report
