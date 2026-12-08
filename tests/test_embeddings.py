import numpy as np

from llm_abstract_homogenization.embeddings import lsa_vectors


def test_texts_on_the_same_topic_are_closer():
    texts = [
        "bridge concrete steel load",
        "concrete bridge load beam",
        "neural network training data",
        "network data model",
    ]
    vectors, facts = lsa_vectors(texts * 3, dimensions=2, min_theses=1)
    assert vectors.shape == (12, 2)
    np.testing.assert_allclose(np.linalg.norm(vectors, axis=1), 1, rtol=1e-5)
    assert vectors[0] @ vectors[1] > vectors[0] @ vectors[2]
    assert facts["terms"] > 0
