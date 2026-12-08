"""PDF item 5: standardization of faculty, keywords, names and study programmes."""

from collections import Counter

from llm_abstract_homogenization.preprocess.reporting import Rows, StepReport
from llm_abstract_homogenization.preprocess.standardize import (
    DEPARTMENT_RENAMES,
    ENGLISH_PROGRAMMES,
    clean_name,
    name_key,
    programme_group,
    programme_key,
    split_keywords,
    unify_names,
    unify_programmes,
)

TITLE = "PDF item 5: standardization"
# ChatGPT was released on 30 November 2022, so December 2022 is the first month after it.
RELEASE = (2022, 11)
PERIODS = {"before": range(2019, 2022), "transition": range(2022, 2024), "post": range(2024, 2027)}


def period_of(year: int) -> str | None:
    """Return the study period of a year of issue.

    Args:
        year: Year of issue.
    """
    return next((name for name, years in PERIODS.items() if year in years), None)


def time_columns(date_issued: str) -> dict[str, int]:
    """Return the variables of the time series.

    ``time`` counts months from January 2019, ``time_since`` months from the release of ChatGPT.

    Args:
        date_issued: Date such as ``2023-06-15``; a missing month counts as January.
    """
    year, month = int(date_issued[:4]), int(date_issued[5:7] or 1)
    since = (year - RELEASE[0]) * 12 + month - RELEASE[1]
    return {"month": month, "time": (year - 2019) * 12 + month - 1, "post": int(since > 0), "time_since": max(since, 0)}


def _spelling_details(pairs: Counter, display: dict[str, str]) -> list[dict[str, object]]:
    """List the keys that were written in more than one way."""
    spellings: dict[str, list[tuple[str, int]]] = {}
    for (key, spelling), count in pairs.items():
        spellings.setdefault(key, []).append((spelling, count))
    return [
        {"unified": display[key], "spelling": spelling, "occurrences": count}
        for key, values in sorted(spellings.items())
        if len(values) > 1
        for spelling, count in sorted(values, key=lambda item: -item[1])
    ]


def run(rows: Rows, context: dict) -> tuple[Rows, StepReport]:
    """Split keywords, unify spellings and add the period, in place.

    Args:
        rows: Normalized theses.
        context: Unused.
    """
    keyword_splits = 0
    for row in rows:
        before = len(row["keywords_en"])
        row["keywords_en"] = split_keywords(row["keywords_en"])
        keyword_splits += len(row["keywords_en"]) > before
        row["language"] = row["language"].lower() if row["language"] else None
        row["period"] = period_of(row["year"])
        row.update(time_columns(row["date_issued"]))

    name_pairs: Counter = Counter()
    raw_names: set[str] = set()
    placeholders = 0
    for column in ("supervisor", "reviewer"):
        for row in rows:
            for raw in row[column]:
                raw_names.add(raw)
                cleaned = clean_name(raw)
                if name_key(cleaned):
                    name_pairs[(name_key(cleaned), raw)] += 1
                else:
                    placeholders += 1
    # Supervisors and reviewers are unified together, so that a person has one spelling and key.
    names, keys = unify_names([row["supervisor"] for row in rows] + [row["reviewer"] for row in rows])
    display: dict[str, str] = {}
    for index, row in enumerate(rows):
        for offset, column in ((0, "supervisor"), (len(rows), "reviewer")):
            row[column], row[f"{column}_key"] = names[offset + index], keys[offset + index]
            display.update(zip(row[f"{column}_key"], row[column], strict=True))

    raw_programmes = [row["programme"] for row in rows]
    unified = unify_programmes(raw_programmes)
    programme_pairs: Counter = Counter()
    programme_display: dict[str, str] = {}
    for row, raw, value in zip(rows, raw_programmes, unified, strict=True):
        row["programme"] = value
        if raw:
            # Keyed by the result, so that merged curriculum versions are listed together.
            programme_pairs[(programme_key(value), raw)] += 1
            programme_display[programme_key(value)] = value

    for row in rows:
        # The FIT department of applied mathematics has the same name as the one renamed at the transport faculty.
        renamed = row["department"] != "ústav aplikované matematiky" or row["faculty"] == "Fakulta dopravní"
        department = row["department"]
        row["department_group"] = DEPARTMENT_RENAMES.get(department, department) if renamed else department
        row["programme_group"] = programme_group(row["programme"])
        row["programme_in_english"] = row["programme"] in ENGLISH_PROGRAMMES

    faculties = Counter(row["faculty"] or "(unknown)" for row in rows)
    report = StepReport(
        metrics={
            "person name spellings before": len(raw_names),
            "persons after unification": len(display),
            "name values that are not a person": placeholders,
            "programme spellings before": len({raw for raw in raw_programmes if raw}),
            "programmes after unification": len({value for value in unified if value}),
            "keyword lists that had joined keywords": keyword_splits,
        },
        tables={
            "Theses per faculty": (["faculty", "theses"], [list(item) for item in faculties.most_common()]),
            "Language of the thesis": (
                ["code", "theses"],
                [list(item) for item in Counter(row["language"] or "(missing)" for row in rows).most_common()],
            ),
        },
        details={
            "name_spellings": _spelling_details(name_pairs, display),
            "programme_spellings": _spelling_details(programme_pairs, programme_display),
        },
    )
    return rows, report
