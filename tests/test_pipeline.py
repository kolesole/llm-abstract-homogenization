import gzip
import json
from xml.sax.saxutils import escape

import pandas as pd
import pytest

from llm_abstract_homogenization.main import main
from llm_abstract_homogenization.preprocess import quality
from llm_abstract_homogenization.preprocess.pipeline import PipelineError, preprocess
from llm_abstract_homogenization.preprocess.steps import duplicates

ENGLISH = "This thesis deals with the design of a new road bridge over the river and its structural assessment. " * 3
CZECH = "Tato práce se zabývá návrhem nového silničního mostu přes řeku a jeho statickým posouzením konstrukce. " * 3


def element(name, inner):
    return f'<element name="{name}">{inner}</element>'


def field(path, language, *values):
    xml = element(language, "".join(f'<field name="value">{escape(v)}</field>' for v in values))
    for name in reversed(path.split(".")):
        xml = element(name, xml)
    return xml


def record(handle, kind="bachelor thesis", issued="2020-05-01", datestamp="2020-06-01", abstract_en=ENGLISH, extra=""):
    metadata = "".join(
        [
            field("dc.type", "en", kind),
            field("dc.date.issued", "none", issued) if issued else "",
            field("dc.title", "en", "A bridge"),
            field("dc.description.abstract", "en", abstract_en),
            field("dc.description.abstract", "cs", CZECH),
            field("dc.subject", "en", "bridge; concrete"),
            field("dc.contributor.advisor", "none", "Novák, Jan", "Novák Jan"),
            field("dc.language.iso", "none", "CZE"),
            field("theses.degree.programme", "cs", "Informatika 2009" if handle == "10/1" else "Informatika"),
            extra,
        ]
    )
    return (
        f"<record><header><identifier>oai:dspace.cvut.cz:{handle}</identifier><datestamp>{datestamp}</datestamp>"
        "<setSpec>com_dep</setSpec><setSpec>com_fac</setSpec></header>"
        f'<metadata><metadata xmlns="http://www.lyncode.com/xoai">{metadata}</metadata></metadata></record>'
    )


def write_raw(data_dir, records, finished="2026-12-03T00:00:00+00:00"):
    raw = data_dir / "raw"
    (raw / "pages").mkdir(parents=True)
    page = (
        f'<OAI-PMH xmlns="http://www.openarchives.org/OAI/2.0/"><ListRecords>{"".join(records)}</ListRecords></OAI-PMH>'
    )
    (raw / "pages" / "page-00000.xml.gz").write_bytes(gzip.compress(page.encode()))
    (raw / "sets.json").write_text(json.dumps({"com_fac": "Fakulta stavební", "com_dep": "katedra"}))
    (raw / "faculties.json").write_text(json.dumps(["com_fac"]))
    manifest = {"finished_at": finished, "expected_counts": {"2020": {"bachelor": 2, "master": 1}}}
    (raw / "manifest.json").write_text(json.dumps(manifest))


def test_preprocess_builds_table_and_report(tmp_path):
    deleted = '<record><header status="deleted"><identifier>oai:x:10/9</identifier></header></record>'
    write_raw(
        tmp_path,
        [
            record("10/1", datestamp="2020-01-01", abstract_en="Old version."),
            record("10/1"),
            record("10/2", kind="master thesis", issued="2025"),
            record("10/3", kind="doctoral thesis"),
            record("10/4", issued=None),
            record("10/5", issued="2010-01-01"),
            deleted,
        ],
    )

    reports = tmp_path / "reports"
    table = pd.read_parquet(preprocess(tmp_path, range(2019, 2027), reports))

    assert list(table["handle"]) == ["10/1", "10/2"]
    first, second = table.iloc[0], table.iloc[1]
    assert (first["thesis_type"], first["period"], first["faculty"]) == ("bachelor", "before", "Fakulta stavební")
    assert (second["thesis_type"], second["period"], second["year"]) == ("master", "post", 2025)
    assert first["abstract_en"] == ENGLISH.strip()
    assert list(first["keywords_en"]) == ["bridge", "concrete"]
    assert list(first["supervisor"]) == ["Novák, Jan"]
    assert first["language"] == "cze"
    assert first["detected_lang_en"] == "en"
    assert not first["flag_wrong_language_en"]
    assert first["flag_missing_metadata"]
    assert first["duplicate_group_en"] == second["duplicate_group_en"] == 0
    assert (first["flag_duplicate_abstract_en"], second["flag_duplicate_abstract_en"]) == (False, True)

    extraction = (reports / "1_extract.md").read_text("utf-8")
    for line in [
        "| repeated handle | 1 |",
        "| deleted | 1 |",
        "| not a thesis | 1 |",
        "| 2020 | bachelor | 1 | 2 | -1 |",
    ]:
        assert line in extraction
    assert "| no year | 1 | 0 | 1 |" in extraction
    for name in ["2_normalize", "3_standardize", "4_validate", "5_language", "6_duplicates", "summary"]:
        assert (reports / f"{name}.md").exists()
    assert (reports / "flag_counts.csv").exists()
    assert len((reports / "run_log.jsonl").read_text("utf-8").splitlines()) == 7
    assert (tmp_path / "processed" / "details" / "duplicates.csv").exists()
    assert "author_key" not in table.columns
    assert table["duplicate_group_en"].dtype == "Int64"
    assert (first["en_n_words"], first["en_n_sentences"]) == (len(ENGLISH.split()), 3)
    assert table["en_n_words"].dtype == "Int64"
    assert 0 < first["en_mattr50"] < 1
    assert (reports / "7_features.md").exists()
    # Czech texts are in the raw record but not part of the dataset.
    assert not [column for column in table.columns if column.endswith(("_cs", "_cs_en"))]
    assert not first["flag_has_formula_en"]
    assert not first["flag_duplicate_record"]
    assert first["programme"] == second["programme"] == "Informatika"
    assert "Informatika 2009" in (tmp_path / "processed" / "details" / "programme_spellings.csv").read_text("utf-8")

    exported = pd.read_csv(tmp_path / "processed" / "theses.csv", dtype={"handle": str})
    assert list(exported["handle"]) == ["10/1", "10/2"]
    assert exported["keywords_en"][0] == "bridge; concrete"
    assert exported["supervisor"][0] == "Novák, Jan"


def test_thesis_without_english_abstract_is_kept_and_flagged(tmp_path):
    write_raw(tmp_path, [record("10/1", abstract_en="")])

    table = pd.read_parquet(preprocess(tmp_path, range(2019, 2027), tmp_path / "reports"))

    assert list(table["handle"]) == ["10/1"]
    assert table["flag_missing_abstract_en"][0]
    assert table[["en_n_words", "en_mattr50", "en_entropy"]].isna().all(axis=None)


def test_rerun_from_a_step_rebuilds_everything_after_it(tmp_path, monkeypatch):
    write_raw(tmp_path, [record("10/1"), record("10/2")])
    reports = tmp_path / "reports"
    with pytest.raises(PipelineError, match="extract"):
        preprocess(tmp_path, range(2019, 2027), reports, from_step="validate")
    output = preprocess(tmp_path, range(2019, 2027), reports)
    assert not pd.read_parquet(output)["flag_short_abstract_en"].any()

    monkeypatch.setattr(quality, "MIN_ABSTRACT_WORDS", 1000)
    # The years of the extraction are kept.
    assert preprocess(tmp_path, range(1990, 1991), reports, from_step="validate") == output
    assert pd.read_parquet(output)["flag_short_abstract_en"].all()
    assert pd.read_csv(output.with_suffix(".csv"))["flag_short_abstract_en"].all()


def test_failed_run_leaves_no_outdated_table(tmp_path, monkeypatch):
    write_raw(tmp_path, [record("10/1")])
    output = preprocess(tmp_path, range(2019, 2027), tmp_path / "reports")

    def fail(rows, context):
        raise RuntimeError("broken step")

    monkeypatch.setattr(duplicates, "run", fail)
    with pytest.raises(RuntimeError):
        preprocess(tmp_path, range(2019, 2027), tmp_path / "reports", from_step="language")
    assert not output.exists()
    assert not output.with_suffix(".csv").exists()


def test_preprocess_refuses_unfinished_download(tmp_path):
    write_raw(tmp_path, [record("10/1")], finished=None)
    with pytest.raises(PipelineError, match="not finished"):
        preprocess(tmp_path, range(2019, 2027), tmp_path / "reports")


def test_cli_reports_missing_download(tmp_path, capsys):
    assert main(["preprocess", "--data-dir", str(tmp_path)]) == 1
    assert "theses collect" in capsys.readouterr().err


@pytest.mark.parametrize("years", ["abc", "2026-2019", "-"])
def test_cli_rejects_bad_years(years):
    with pytest.raises(SystemExit):
        main(["preprocess", f"--years={years}"])
