"""PDF item 1: duplicate records and identical or near-identical abstracts."""

from llm_abstract_homogenization.preprocess.duplicates import (
    NEAR_DUPLICATE_JACCARD,
    SHINGLE_WORDS,
    canonical_text,
    duplicate_groups,
    later_duplicates,
)
from llm_abstract_homogenization.preprocess.reporting import Rows, StepReport, count_by_period

TITLE = "PDF item 1: duplicates"


def _record_keys(rows: Rows) -> list[str | None]:
    """Describe a thesis by author, type and title; the same description means the same record."""
    keys = []
    for row in rows:
        title = canonical_text(row["title_en"] or "")
        known = row["author_key"] and title
        keys.append("|".join([row["author_key"], row["thesis_type"], title]) if known else None)
    return keys


def run(rows: Rows, context: dict) -> tuple[Rows, StepReport]:
    """Group duplicates and flag every member except the earliest one, in place.

    Args:
        rows: Language-checked theses.
        context: Unused.
    """
    order = [(row["date_issued"], row["handle"]) for row in rows]
    details = []

    keys = _record_keys(rows)
    first_group: dict[str, int] = {}
    members: dict[str, int] = {}
    for key in filter(None, keys):
        members[key] = members.get(key, 0) + 1
    record_groups = [first_group.setdefault(key, len(first_group)) if key and members[key] > 1 else None for key in keys]
    for row, group, later in zip(rows, record_groups, later_duplicates(record_groups, order), strict=True):
        row["flag_duplicate_record"] = later
        if group is not None:
            details.append(_detail(row, "record", group, "same author, type and title", row["title_en"] or ""))

    summary = [["record", len(first_group), sum(g is not None for g in record_groups), "-", "-"]]
    # Placeholders are all alike and would form meaningless groups.
    texts = [None if row["flag_placeholder_abstract_en"] else row["abstract_en"] for row in rows]
    groups = duplicate_groups(texts)
    variants: dict[int, set[str]] = {}
    for text, group in zip(texts, groups, strict=True):
        if group is not None:
            variants.setdefault(group, set()).add(canonical_text(text))
    for row, group, later in zip(rows, groups, later_duplicates(groups, order), strict=True):
        row["duplicate_group_en"] = group
        row["flag_duplicate_abstract_en"] = later
        if group is not None:
            kind = "identical" if len(variants[group]) == 1 else "near-identical"
            details.append(_detail(row, "abstract_en", group, kind, row["abstract_en"]))
    identical = sum(len(different) == 1 for different in variants.values())
    grouped = sum(group is not None for group in groups)
    summary.append(["abstract_en", len(variants), grouped, identical, len(variants) - identical])

    flags = ["flag_duplicate_record", "flag_duplicate_abstract_en"]
    report = StepReport(
        metrics={"near-identical means Jaccard of": f"{NEAR_DUPLICATE_JACCARD} on {SHINGLE_WORDS}-word shingles"},
        tables={
            "Groups of duplicates": (
                ["compared", "groups", "theses in groups", "identical groups", "near-identical groups"],
                summary,
            ),
            "Flagged theses per period (the earliest of a group is not flagged)": count_by_period(rows, flags),
        },
        details={"duplicates": details},
    )
    return rows, report


def _detail(row: dict, compared: str, group: int, kind: str, text: str) -> dict[str, object]:
    return {
        "compared": compared,
        "group": group,
        "kind": kind,
        "handle": row["handle"],
        "date_issued": row["date_issued"],
        "faculty": row["faculty"],
        "start": text[:120],
    }
