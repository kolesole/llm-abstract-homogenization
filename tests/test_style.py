import numpy as np
import pytest

from llm_abstract_homogenization.preprocess.style import parse_texts, similarity_to_group, style_vector


def test_style_vector():
    tokens, sentence_of = next(parse_texts(["However, the bridge was designed by us. We like the bridge."]))
    features = style_vector(tokens, len(set(sentence_of)))
    assert len(tokens) == 11
    assert features["fw_the"] == pytest.approx(100 * 2 / 11)
    assert features["passive_per_sentence"] == pytest.approx(0.5)
    assert features["transitions_per_100w"] == pytest.approx(100 / 11)
    assert features["first_person_per_100w"] == pytest.approx(100 * 2 / 11)


def test_similarity_to_group():
    vectors = np.array([[1.0, 0.0], [1.0, 0.0], [-1.0, 0.0], [0.0, 1.0]])
    result = similarity_to_group(vectors, ["a", "a", "a", "b"], np.array([True, True, True, True]))
    # The deviations from the mean decide: the first two texts agree, the third is different.
    assert result[0] == pytest.approx(result[1])
    assert result[2] < result[0]
    assert np.isnan(result[3])
