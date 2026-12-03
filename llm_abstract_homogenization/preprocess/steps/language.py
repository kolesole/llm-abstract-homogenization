"""PDF item 4: language verification."""

from collections import Counter

from llm_abstract_homogenization.preprocess.language import LANGUAGES as DETECTABLE
from llm_abstract_homogenization.preprocess.language import detect_languages
from llm_abstract_homogenization.preprocess.reporting import LANGUAGES, Rows, StepReport, count_by_period

TITLE = "PDF item 4: language verification"


def run(rows: Rows, context: dict) -> tuple[Rows, StepReport]:
    """Detect the language of both abstracts and flag mismatches, in place.

    Args:
        rows: Validated theses.
        context: Unused.
    """
    for lang in LANGUAGES:
        usable = [None if row[f"flag_placeholder_abstract_{lang}"] else row[f"abstract_{lang}"] for row in rows]
        for row, detected in zip(rows, detect_languages(usable), strict=True):
            row[f"detected_lang_{lang}"] = detected
            row[f"flag_wrong_language_{lang}"] = detected is not None and detected != lang

    wrong = []
    for row in rows:
        czech, english = row["abstract_cs"], row["abstract_en"]
        row["flag_same_text_cs_en"] = bool(czech and english and czech.casefold() == english.casefold())
        for lang in LANGUAGES:
            if row[f"flag_wrong_language_{lang}"]:
                wrong.append(
                    {
                        "handle": row["handle"],
                        "field": lang,
                        "detected": row[f"detected_lang_{lang}"],
                        "same text in both": row["flag_same_text_cs_en"],
                        "start": row[f"abstract_{lang}"][:100],
                    }
                )

    detected = {lang: Counter(row[f"detected_lang_{lang}"] or "(none)" for row in rows) for lang in LANGUAGES}
    codes = sorted(set(detected["cs"]) | set(detected["en"]), key=lambda c: -detected["cs"][c] - detected["en"][c])
    report = StepReport(
        metrics={
            "languages the detector can choose": ", ".join(sorted(x.iso_code_639_1.name.lower() for x in DETECTABLE))
        },
        tables={
            "Detected language of each field": (
                ["detected", "Czech field", "English field"],
                [[code, detected["cs"][code], detected["en"][code]] for code in codes],
            ),
            "Flagged theses per period": count_by_period(
                rows, ["flag_wrong_language_cs", "flag_wrong_language_en", "flag_same_text_cs_en"]
            ),
        },
        details={"wrong_language": wrong},
    )
    return rows, report
