import pytest

from llm_abstract_homogenization.preprocess.repair import build_vocabulary, count_glued_words, repair_with_changes

VOCABULARY = build_vocabulary(["images navigation well-known well-known wellknown highest-scoring"])


def repaired(text, title=False):
    return repair_with_changes(text, VOCABULARY, title)[0]


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("from im-\nages", "from images"),
        ("from im- ages", "from images"),
        ("a well-\nknown fact", "a well-known fact"),
        ("the highest-\r\nscoring points", "the highest-scoring points"),
        ("an unseen-\nthing", "an unseen-thing"),
        ("the system- which works", "the system- which works"),
        ("pre- and post-processing", "pre- and post-processing"),
        ("appli­\ncation", "application"),
        ("processes.Other layers", "processes. Other layers"),
        ("written in Asp.Net and System.Text.Json.", "written in Asp.Net and System.Text.Json."),
        ("see www.DeepL.com/Translator", "see www.DeepL.com/Translator"),
        ("The end.\n\nTranslated with DeepL.com (free version)", "The end."),
        ("The end. Translated with www.DeepL.com/Translator (free version)", "The end."),
        ("ABSTRACT The thesis", "The thesis"),
        ("Abstract: The thesis", "The thesis"),
        ("Abstract interpretation is used.", "Abstract interpretation is used."),
        ("A long enough text about a bridge. Keywords: bridge, steel", "A long enough text about a bridge."),
        ("Keywords: are discussed in this long thesis about search engines.", None),
        ("1550\\,nm of aﬀect", "1550 nm of affect"),
    ],
)
def test_repairs(raw, expected):
    assert repaired(raw) == (raw if expected is None else expected)


def test_titles_keep_their_start():
    assert repaired("Abstract: The painting", title=True) == "Abstract: The painting"


def test_changes_are_named():
    assert repair_with_changes("im-\nages.Then", VOCABULARY)[1] == ["broken words", "missing space after period"]


@pytest.mark.parametrize(
    "word", ["datasetsthe", "scanare", "cooperationparticularly", "analyzestherequirementsfor", "trajectoryfollowing"]
)
def test_glued_words(word):
    assert count_glued_words(f"The {word} here.", build_vocabulary([word]))


@pytest.mark.parametrize("word", ["electrocardiographic", "multicamera", "pushbroom", "underprediction", "navigation"])
def test_correct_words_are_not_glued(word):
    assert not count_glued_words(f"The {word} here.", build_vocabulary([word]))


def test_library_header_is_removed_and_the_abstract_stays():
    text = "Author: A B Title of dissertation: T Key words: x, y Annotation: The work deals with models."
    result, changed = repair_with_changes(text, build_vocabulary([text]))
    assert result == "The work deals with models."
    assert changed == ["library header"]
