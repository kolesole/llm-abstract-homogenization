"""PDF item 4: language verification."""

from collections import Counter

from llm_abstract_homogenization.preprocess.language import LANGUAGES as DETECTABLE
from llm_abstract_homogenization.preprocess.language import detect_languages, looks_english
from llm_abstract_homogenization.preprocess.reporting import Rows, StepReport, count_by_period

TITLE = "PDF item 4: language verification"


def run(rows: Rows, context: dict) -> tuple[Rows, StepReport]:
    """Detect the language of the English abstract and flag mismatches, in place.

    Args:
        rows: Validated theses.
        context: Unused.
    """
    usable = [None if row["flag_placeholder_abstract_en"] else row["abstract_en"] for row in rows]
    wrong = []
    for row, detected in zip(rows, detect_languages(usable), strict=True):
        row["detected_lang_en"] = detected
        row["flag_wrong_language_en"] = detected not in (None, "en") and not looks_english(row["abstract_en"])
        if row["flag_wrong_language_en"]:
            wrong.append({"handle": row["handle"], "detected": detected, "start": row["abstract_en"][:100]})

    detected = Counter(row["detected_lang_en"] or "(none)" for row in rows)
    report = StepReport(
        metrics={
            "languages the detector can choose": ", ".join(sorted(x.iso_code_639_1.name.lower() for x in DETECTABLE))
        },
        tables={
            "Detected language of the English abstract": (
                ["detected", "theses"],
                [list(item) for item in detected.most_common()],
            ),
            "Flagged theses per period": count_by_period(rows, ["flag_wrong_language_en"]),
        },
        details={"wrong_language": wrong},
    )
    return rows, report
