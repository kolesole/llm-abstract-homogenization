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

    latest = {}
    skipped = dict.fromkeys(["repeated handle", "deleted", "not a thesis", "no year of issue", "other year"], 0)
    records_read = 0
    for record in iter_records(raw_dir / "pages"):
        records_read += 1
        previous = latest.get(record.handle)
        if previous:
            skipped["repeated handle"] += 1
            if previous.datestamp > record.datestamp:
                continue
        latest[record.handle] = record

    extracted: Rows = []
    found: Counter = Counter()
    without_year = []
    for handle in sorted(latest):
        record = latest[handle]
        kind = None if record.deleted else thesis_type(record)
        issued = date_issued(record)
        if record.deleted:
            skipped["deleted"] += 1
            continue
        if not kind:
            skipped["not a thesis"] += 1
            continue
        found[(issued[1] if issued else None, kind)] += 1
        if not issued:
            skipped["no year of issue"] += 1
            without_year.append({"handle": handle, "thesis_type": kind})
        elif issued[1] not in years:
            skipped["other year"] += 1
        else:
            row = to_row(record, faculty_sets, set_names)
            # Only used to find the same thesis uploaded twice; the author is not part of the dataset.
            row["author_key"] = name_key(clean_name(record.first("dc.contributor.author") or ""))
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
