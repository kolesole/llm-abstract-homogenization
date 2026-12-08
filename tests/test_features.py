import math

import pytest

from llm_abstract_homogenization.preprocess.features import (
    mattr,
    mtld,
    shannon_entropy,
    split_sentences,
    text_features,
    words,
)
from llm_abstract_homogenization.preprocess.markers import marker_words
from llm_abstract_homogenization.preprocess.steps.standardize import time_columns


def test_words_skip_numbers_formulas_and_addresses():
    text = r"State-of-the-art GPT-4 reaches 95 % on $x_i + y$, see https://a.b/c or 1,000 e.g. don't."
    assert words(text) == ["State-of-the-art", "GPT-4", "reaches", "on", "see", "or", "e.g.", "don't"]


def test_split_sentences_ignores_abbreviations_initials_and_decimals():
    text = (
        "We use e.g. Python, i.e. a language. It works! Does it? "
        "See Fig. 2 by J. Smith et al. In 2020 version 3.5 was fine (see below.) Last one without period"
    )
    assert split_sentences(text) == [
        "We use e.g. Python, i.e. a language.",
        "It works!",
        "Does it?",
        "See Fig. 2 by J. Smith et al. In 2020 version 3.5 was fine (see below.)",
        "Last one without period",
    ]


def test_mattr_averages_the_type_token_ratio_of_every_window():
    tokens = [f"w{i}" for i in range(50)] + ["w49"]
    assert mattr(tokens) == pytest.approx((50 / 50 + 49 / 50) / 2)
    assert mattr(["a"] * 60) == pytest.approx(1 / 50)


def test_mattr_is_undefined_for_texts_shorter_than_the_window():
    assert mattr(["a"] * 49) is None


def test_shannon_entropy():
    assert shannon_entropy(["a", "a", "b", "b"]) == pytest.approx(math.log(2))
    assert shannon_entropy(["a"] * 5) == 0


def test_text_features():
    features = text_features("The cat sat, the cat ran. A dog, of 1,000 dogs, slept.")
    assert features["n_words"] == 11
    assert features["n_sentences"] == 2
    assert features["sentence_len"] == pytest.approx(5.5)
    assert features["word_len"] == pytest.approx(33 / 11)
    assert features["commas_per_100w"] == pytest.approx(100 * 3 / 11)
    assert features["mattr50"] is None
    # "the" and "cat" occur twice, case is ignored.
    assert features["entropy"] == pytest.approx(-(2 * (2 / 11) * math.log(2 / 11) + 7 * (1 / 11) * math.log(1 / 11)))


@pytest.mark.parametrize("text", [None, "", "123 456."])
def test_text_without_words_has_no_features(text):
    assert set(text_features(text).values()) == {None}


def test_new_features():
    features = text_features("One two three four. Five six.")
    assert features["n_characters"] == 29
    assert features["sentence_len_std"] == pytest.approx(math.sqrt(2))
    assert text_features("One sentence only.")["sentence_len_std"] is None


def test_mtld():
    # No repetition, so the ratio never falls.
    assert mtld([f"w{i}" for i in range(30)]) is None
    # The ratio of "a a" is 0.5, so every second word completes a factor.
    assert mtld(["a"] * 20) == pytest.approx(2)


def test_markers_are_style_words_rare_in_the_baseline():
    baseline = [["this", "bridge"]] * 99 + [["we", "delve"]]
    markers = marker_words(baseline)
    assert "delve" in markers
    assert "this" not in markers
    assert "bridge" not in markers


def test_time_columns():
    assert time_columns("2019-01-15") == {"month": 1, "time": 0, "post": 0, "time_since": 0}
    assert time_columns("2022-11-30")["post"] == 0
    assert time_columns("2023-01-01") == {"month": 1, "time": 48, "post": 1, "time_since": 2}
