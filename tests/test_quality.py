import pytest

from llm_abstract_homogenization.preprocess.duplicates import duplicate_groups, later_duplicates
from llm_abstract_homogenization.preprocess.language import detect_languages, looks_english
from llm_abstract_homogenization.preprocess.quality import abstract_flags, is_placeholder

LONG = " ".join(f"word{i}" for i in range(40)) + "."


@pytest.mark.parametrize(
    "text", ["Abstract.", "-", "xxx", "N/A", "není k dispozici", "Viz příloha.", "See the thesis.", "TODO"]
)
def test_placeholders(text):
    assert is_placeholder(text)


def test_real_text_is_not_a_placeholder():
    assert not is_placeholder("This thesis presents a test of bridges.")


def test_abstract_flags():
    assert [name for name, value in abstract_flags(None).items() if value] == ["missing"]
    assert [name for name, value in abstract_flags("-").items() if value] == ["placeholder"]
    assert abstract_flags("Sed ut perspiciatis unde omnis iste natus.")["placeholder"]
    assert abstract_flags("Too short.")["short"]
    # A missing final period alone is not a cut.
    assert not abstract_flags(LONG[:-1])["truncated"]
    assert abstract_flags(LONG + " The aim of the")["truncated"]
    assert abstract_flags(LONG + " We measured the density,")["truncated"]
    assert abstract_flags(LONG + " It will contribu")["truncated"]
    assert abstract_flags("A bridge. A bridge", "A Bridge")["title_only"]
    assert not abstract_flags(LONG, "A bridge")["title_only"]
    assert not any(abstract_flags(LONG).values())
    assert not abstract_flags(LONG + ")“")["truncated"]


def test_duplicate_groups_finds_identical_and_near_identical():
    base = " ".join(f"token{i}" for i in range(200))
    texts = ["Something else entirely.", base, base.upper() + "!", base + " extra", None, None, "x y", "x y"]
    assert duplicate_groups(texts) == [None, 0, 0, 0, None, None, 1, 1]


def test_duplicate_groups_keeps_different_texts_apart():
    first = " ".join(f"token{i}" for i in range(100))
    second = " ".join(f"token{i}" for i in range(50, 150))
    assert duplicate_groups([first, second]) == [None, None]


def test_earliest_member_is_not_flagged():
    order = [("2024-01-01", "b"), ("2020-01-01", "c"), ("2020-01-01", "a"), ("2019-01-01", "d")]
    assert later_duplicates([0, 0, 0, None], order) == [True, True, False, False]


def test_detect_languages():
    texts = [
        "This thesis deals with the design of a bridge over the river.",
        "Tato práce se zabývá návrhem mostu přes řeku a jeho statickým posouzením.",
        None,
    ]
    assert detect_languages(texts) == ["en", "cs", None]


def test_english_with_czech_names_looks_english():
    assert looks_english("Kindergarten in the Prague 7 district of Holešovice")
    assert not looks_english("Tato práce se zabývá návrhem mostu přes řeku.")
