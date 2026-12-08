import pytest

from llm_abstract_homogenization.preprocess.standardize import (
    clean_name,
    name_key,
    programme_group,
    split_keywords,
    unify_names,
    unify_programmes,
)


def test_clean_name_removes_titles_only():
    assert clean_name("doc. Ing. Čapek, Miloslav, Ph.D.") == "Čapek, Miloslav"
    assert clean_name("prof. RNDr. Dr. Novák Jan, DrSc.") == "Novák Jan"
    assert clean_name("Mgr. Drábek, Ingrid") == "Drábek, Ingrid"
    assert clean_name("Talhofer, CSc") == "Talhofer"


@pytest.mark.parametrize("name", ["MAE supervisor", "MAE opponent"])
def test_clean_name_drops_placeholders(name):
    assert clean_name(name) == ""


def test_name_key_ignores_order_diacritics_and_case():
    assert name_key("Štěpán, Miroslav") == name_key("miroslav Stepan")


def test_unify_names_merges_spellings_and_repetitions():
    names, keys = unify_names(
        [["Štěpán, Miroslav", "Štěpán Miroslav"], ["Ing. Štěpán Miroslav"], [], ["Štěpán, Miroslav"]]
    )
    assert names == [["Štěpán, Miroslav"], ["Štěpán, Miroslav"], [], ["Štěpán, Miroslav"]]
    assert keys[0] == keys[1] == ["miroslav stepan"]


def test_unify_programmes_uses_most_common_spelling():
    values = ["Otevřená informatika", "otevřená  informatika", "Otevřená informatika", None]
    assert unify_programmes(values) == ["Otevřená informatika"] * 3 + [None]


def test_unify_programmes_ignores_curriculum_versions():
    values = ["Informatika 2009", "Informatika, platnost do 2024", "Informatika 2018 (magisterská)", "Informatika"]
    assert unify_programmes(values) == ["Informatika"] * 4
    english = ["Informatics 2010", "Informatics, valid until 2024", "Informatics (in English)"]
    assert unify_programmes(english) == ["Informatics", "Informatics", "Informatics (in English)"]
    assert unify_programmes(["Průmysl 4.0"]) == ["Průmysl 4.0"]


def test_split_keywords():
    assert split_keywords(["alpha; beta, gamma", "Beta", "1,3-butadiene"]) == ["alpha", "beta", "gamma", "1,3-butadiene"]


def test_programme_variants_share_a_group():
    assert programme_group("Open Informatics") == "Otevřená informatika"
    assert (
        programme_group("Technika a technologie v dopravě a spojích 3") == "Technika a technologie v dopravě a spojích"
    )
    assert programme_group("Průmysl 4.0") == "Průmysl 4.0"
    assert programme_group(None) is None
