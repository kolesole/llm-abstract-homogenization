"""Runs the preprocessing steps and writes the final table.

Every step reads the output of the previous one and saves its own, so the run can be repeated from any step.
"""

import json
import logging
import time
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from llm_abstract_homogenization.preprocess.quality import is_analyzed
from llm_abstract_homogenization.preprocess.report import write_summary
from llm_abstract_homogenization.preprocess.reporting import Rows, write_step_report
from llm_abstract_homogenization.preprocess.steps import (
    duplicates,
    extract,
    features,
    language,
    normalize,
    standardize,
    style,
    validate,
)

logger = logging.getLogger(__name__)

# Execution order. Texts must be clean before they are validated, language-checked and compared.
STEPS = {
    "extract": extract,
    "normalize": normalize,
    "standardize": standardize,
    "validate": validate,
    "language": language,
    "duplicates": duplicates,
    "features": features,
    "style": style,
}
DEFAULT_REPORTS_DIR = Path("reports/preprocessing")
LIST_COLUMNS = ("supervisor", "reviewer", "supervisor_key", "reviewer_key", "keywords_en", "en_marker_words")
# Names contain commas and keywords never contain a semicolon.
LIST_SEPARATOR = "; "
COLUMNS = (
    [
        "handle",
        "date_issued",
        "year",
        "month",
        "time",
        "post",
        "time_since",
        "period",
        "thesis_type",
        "faculty",
        "department",
        "programme",
        "language",
    ]
    + ["supervisor", "reviewer", "supervisor_key", "reviewer_key"]
    + ["department_group", "programme_group", "programme_in_english"]
    + ["title_en", "abstract_en", "abstract_en_raw", "keywords_en", "detected_lang_en", "duplicate_group_en"]
    + list(features.COLUMNS)
    + [column for column, _ in style.SIMILARITIES]
)


class PipelineError(RuntimeError):
    """The data cannot be processed."""


def _load_json(path: Path, hint: str) -> dict:
    if not path.exists():
        raise PipelineError(f"{path} is missing; {hint}")
    return json.loads(path.read_text("utf-8"))


def step_path(data_dir: Path, name: str) -> Path:
    """Return where a step saves its output.

    Args:
        data_dir: Data directory.
        name: Name of the step.
    """
    return data_dir / "processed" / "steps" / f"{list(STEPS).index(name) + 1}_{name}.parquet"


def write_csv(table: pd.DataFrame, path: Path) -> None:
    """Write the table for tools that cannot read Parquet; lists become joined strings.

    Args:
        table: Final table of theses.
        path: Target file.
    """
    joined = {column: table[column].map(LIST_SEPARATOR.join) for column in LIST_COLUMNS}
    table.assign(**joined).to_csv(path, index=False)


def _finalize(rows: Rows, data_dir: Path, reports_dir: Path, context: dict[str, object]) -> Path:
    flags = sorted(column for column in rows[0] if column.startswith("flag_"))
    columns = COLUMNS + flags
    output = data_dir / "processed" / "theses.parquet"
    table = pd.DataFrame(rows, columns=columns)
    table["in_analysis"] = [is_analyzed(row) for row in rows]
    table = table.astype(dict.fromkeys(["duplicate_group_en", *features.INTEGER_COLUMNS], "Int64"))
    table.to_parquet(output, index=False)
    write_csv(table, output.with_suffix(".csv"))
    # The values as downloaded, to see what every step changed. The author is not part of the dataset.
    raw = pd.read_parquet(step_path(data_dir, "extract")).drop(columns="author_key")
    raw.to_parquet(output.with_name("theses_raw.parquet"), index=False)
    # The many style features are a file of their own, joined by the handle.
    style_columns = [column for column in rows[0] if column.startswith("style_") and column not in COLUMNS]
    pd.DataFrame(rows, columns=["handle", *style_columns]).to_parquet(output.with_name("style_features.parquet"))
    write_summary(table, context, reports_dir)
    logger.info("Wrote %s and %s", output, reports_dir / "summary.md")
    return output


def preprocess(
    data_dir: Path,
    years: range,
    reports_dir: Path = DEFAULT_REPORTS_DIR,
    from_step: str | None = None,
) -> Path:
    """Run all steps, or the given one and all after it on the saved output of its predecessor.

    The final table is removed first, so that a failed run cannot leave an outdated one behind.

    Args:
        data_dir: Directory with the ``raw`` download.
        years: Years of issue to include; a rerun from a later step keeps the years of the extraction.
        reports_dir: Where to write the aggregated reports.
        from_step: Name of the first step to run.

    Returns:
        Path of the final table.

    Raises:
        PipelineError: If the input of a step is missing, or no thesis matches.
    """
    raw_dir = data_dir / "raw"
    manifest = _load_json(raw_dir / "manifest.json", "run 'theses collect' first")
    if not manifest.get("finished_at"):
        raise PipelineError("The download is not finished; run 'theses collect' again")
    names = list(STEPS)
    selected = names[names.index(from_step) if from_step else 0 :]
    meta_path = data_dir / "processed" / "steps" / "meta.json"

    rows: Rows = []
    if selected[0] != names[0]:
        years = range(*_load_json(meta_path, "run the 'extract' step first")["years"])
        previous = step_path(data_dir, names[names.index(selected[0]) - 1])
        if not previous.exists():
            raise PipelineError(f"{previous} is missing; run the earlier steps first")
        rows = pq.read_table(previous).to_pylist()

    context = {"raw_dir": raw_dir, "years": years, "manifest": manifest}
    facts = {"snapshot": manifest["finished_at"], "years": f"{years.start}-{years.stop - 1}"}
    output = data_dir / "processed" / "theses.parquet"
    # Everything that is about to be rebuilt would no longer match.
    for path in [output, output.with_suffix(".csv"), *(step_path(data_dir, name) for name in selected)]:
        path.unlink(missing_ok=True)
    for name in selected:
        logger.info("Step %s", name)
        started = time.monotonic()
        rows_in = len(rows)
        rows, report = STEPS[name].run(rows, context)
        if not rows:
            raise PipelineError(f"No theses issued in {facts['years']}")
        step_output = step_path(data_dir, name)
        step_output.parent.mkdir(parents=True, exist_ok=True)
        pq.write_table(pa.Table.from_pylist(rows), step_output)
        if name == names[0]:
            meta_path.write_text(json.dumps({"years": [years.start, years.stop]}), "utf-8")
        write_step_report(
            reports_dir,
            data_dir / "processed" / "details",
            step_output.stem,
            STEPS[name].TITLE,
            report,
            {**facts, "rows in": rows_in, "rows out": len(rows), "seconds": round(time.monotonic() - started, 1)},
        )

    return _finalize(rows, data_dir, reports_dir, facts)
