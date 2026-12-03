"""Order of the preprocessing steps: raw pages in, one table and a report out."""

import json
import logging
from pathlib import Path

import pandas as pd

from llm_abstract_homogenization.preprocess.duplicates import duplicate_groups, later_duplicates
from llm_abstract_homogenization.preprocess.language import detect_languages
from llm_abstract_homogenization.preprocess.parse import date_issued, iter_records, thesis_type, to_row
from llm_abstract_homogenization.preprocess.quality import quality_flags
from llm_abstract_homogenization.preprocess.report import write_report
from llm_abstract_homogenization.preprocess.standardize import split_keywords, unify_names, unify_programmes
from llm_abstract_homogenization.preprocess.text import normalize_text

logger = logging.getLogger(__name__)

PERIODS = {"before": range(2019, 2022), "transition": range(2022, 2024), "post": range(2024, 2027)}
LANGUAGES = ("cs", "en")
TEXT_COLUMNS = ("department", "programme", "title_cs", "title_en", "abstract_cs", "abstract_en")
COLUMNS = (
    ["handle", "date_issued", "year", "period", "thesis_type", "faculty", "department", "programme", "language"]
    + ["supervisor", "reviewer", "supervisor_key", "reviewer_key"]
    + ["title_cs", "title_en", "abstract_cs", "abstract_en", "keywords_cs", "keywords_en"]
    + ["detected_lang_cs", "detected_lang_en", "duplicate_group_cs", "duplicate_group_en"]
)


LIST_COLUMNS = ("supervisor", "reviewer", "supervisor_key", "reviewer_key", "keywords_cs", "keywords_en")
# Names contain commas and keywords never contain a semicolon.
LIST_SEPARATOR = "; "


class PipelineError(RuntimeError):
    """The raw data cannot be processed."""


def period_of(year: int) -> str | None:
    """Return the study period of a year of issue.

    Args:
        year: Year of issue.
    """
    return next((name for name, years in PERIODS.items() if year in years), None)


def _load_json(path: Path) -> object:
    if not path.exists():
        raise PipelineError(f"{path} is missing; run 'theses collect' first")
    return json.loads(path.read_text("utf-8"))


def load_rows(raw_dir: Path, years: range) -> tuple[list[dict[str, object]], dict[str, int]]:
    """Read the theses of the wanted years.

    A record harvested twice is kept once, in its newest version.

    Args:
        raw_dir: Directory written by ``theses collect``.
        years: Wanted years of issue.

    Returns:
        Raw rows sorted by handle and the number of records left out per reason.
    """
    set_names = _load_json(raw_dir / "sets.json")
    faculty_sets = set(_load_json(raw_dir / "faculties.json"))
    latest = {}
    skipped = dict.fromkeys(["deleted", "repeated handle", "not a thesis", "no year of issue", "other year"], 0)
    for record in iter_records(raw_dir / "pages"):
        previous = latest.get(record.handle)
        if previous:
            skipped["repeated handle"] += 1
            if previous.datestamp > record.datestamp:
                continue
        latest[record.handle] = record

    rows = []
    for handle in sorted(latest):
        record = latest[handle]
        issued = date_issued(record)
        if record.deleted:
            skipped["deleted"] += 1
        elif not thesis_type(record):
            skipped["not a thesis"] += 1
        elif not issued:
            skipped["no year of issue"] += 1
        elif issued[1] not in years:
            skipped["other year"] += 1
        else:
            rows.append(to_row(record, faculty_sets, set_names))
    return rows, skipped


def clean_rows(rows: list[dict[str, object]]) -> None:
    """Normalize texts, unify spellings and add the per-thesis flags, in place.

    Args:
        rows: Raw rows.
    """
    for row in rows:
        for column in TEXT_COLUMNS:
            row[column] = normalize_text(row[column])
        for lang in LANGUAGES:
            keywords = filter(None, map(normalize_text, row[f"keywords_{lang}"]))
            row[f"keywords_{lang}"] = split_keywords(keywords)
        row["language"] = row["language"].lower() if row["language"] else None
        row["period"] = period_of(row["year"])

    for column in ("supervisor", "reviewer"):
        names, keys = unify_names([row[column] for row in rows])
        for row, row_names, row_keys in zip(rows, names, keys, strict=True):
            row[column], row[f"{column}_key"] = row_names, row_keys
    for row, programme in zip(rows, unify_programmes([row["programme"] for row in rows]), strict=True):
        row["programme"] = programme
    for row in rows:
        row.update(quality_flags(row))


def add_language_columns(rows: list[dict[str, object]]) -> None:
    """Add detected languages and the related flags, in place.

    Args:
        rows: Cleaned rows.
    """
    for lang in LANGUAGES:
        usable = [None if row[f"flag_placeholder_abstract_{lang}"] else row[f"abstract_{lang}"] for row in rows]
        for row, detected in zip(rows, detect_languages(usable), strict=True):
            row[f"detected_lang_{lang}"] = detected
            row[f"flag_wrong_language_{lang}"] = detected is not None and detected != lang
    for row in rows:
        czech, english = row["abstract_cs"], row["abstract_en"]
        row["flag_same_text_cs_en"] = bool(czech and english and czech.casefold() == english.casefold())


def add_duplicate_columns(rows: list[dict[str, object]]) -> None:
    """Add duplicate groups and flags, in place.

    Args:
        rows: Cleaned rows.
    """
    order = [(row["date_issued"], row["handle"]) for row in rows]
    for lang in LANGUAGES:
        # Placeholders are all alike and would form meaningless groups.
        groups = duplicate_groups(
            [None if row[f"flag_placeholder_abstract_{lang}"] else row[f"abstract_{lang}"] for row in rows]
        )
        for row, group, later in zip(rows, groups, later_duplicates(groups, order), strict=True):
            row[f"duplicate_group_{lang}"] = group
            row[f"flag_duplicate_abstract_{lang}"] = later


def write_csv(table: pd.DataFrame, path: Path) -> None:
    """Write the table for tools that cannot read Parquet; lists become joined strings.

    Args:
        table: Final table of theses.
        path: Target file.
    """
    joined = {column: table[column].map(LIST_SEPARATOR.join) for column in LIST_COLUMNS}
    table.assign(**joined).to_csv(path, index=False)


def preprocess(data_dir: Path, years: range) -> Path:
    """Build ``processed/theses.parquet``, its CSV copy and the quality report from the raw download.

    Args:
        data_dir: Directory with the ``raw`` download.
        years: Years of issue to include.

    Returns:
        Path of the written table.

    Raises:
        PipelineError: If the download is missing or unfinished, or no thesis matches.
    """
    raw_dir = data_dir / "raw"
    manifest = _load_json(raw_dir / "manifest.json")
    if not manifest.get("finished_at"):
        raise PipelineError("The download is not finished; run 'theses collect' again")

    logger.info("Reading raw records")
    rows, skipped = load_rows(raw_dir, years)
    if not rows:
        raise PipelineError(f"No theses issued in {years.start}-{years.stop - 1}")
    logger.info("Cleaning %d theses", len(rows))
    clean_rows(rows)
    logger.info("Detecting languages")
    add_language_columns(rows)
    logger.info("Searching duplicates")
    add_duplicate_columns(rows)

    flags = sorted(column for column in rows[0] if column.startswith("flag_"))
    table = pd.DataFrame(rows, columns=COLUMNS + flags)
    table = table.astype({"duplicate_group_cs": "Int64", "duplicate_group_en": "Int64"})

    output_dir = data_dir / "processed"
    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / "theses.parquet"
    table.to_parquet(output, index=False)
    write_csv(table, output.with_suffix(".csv"))
    write_report(table, manifest, skipped, years, output_dir)
    logger.info("Wrote %s and %s", output, output_dir / "report.md")
    return output
