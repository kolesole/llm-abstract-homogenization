"""Embeddings by latent semantic analysis (TF-IDF and SVD), and the input of the SPECTER2 notebook.

Both describe mainly the topic of a thesis, not the style of its writing.
"""

import logging
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.preprocessing import normalize

logger = logging.getLogger(__name__)

DIMENSIONS = 100
# Words in fewer theses are mostly names and typos.
MIN_THESES = 5
# Words in more theses, such as "thesis", say nothing about the topic.
MAX_SHARE = 0.5
SEED = 0
# Words of the genre "thesis abstract", which are not a topic.
GENRE_WORDS = frozenset(["thesis", "bachelor", "bachelors", "master", "masters", "diploma", "work", "deals", "aim"])


def lsa_vectors(texts: list[str], dimensions: int = DIMENSIONS, min_theses: int = MIN_THESES) -> tuple[np.ndarray, dict]:
    """Turn texts into short vectors of unit length.

    The TF-IDF matrix of words and word pairs is reduced by a truncated singular value decomposition.

    Args:
        texts: One text per thesis.
        dimensions: Length of the vectors.
        min_theses: Rarer words are ignored.

    Returns:
        Matrix with one row per text, and facts about the decomposition for the documentation.
    """
    vectorizer = TfidfVectorizer(
        stop_words=sorted(ENGLISH_STOP_WORDS | GENRE_WORDS),
        ngram_range=(1, 2),
        min_df=min_theses,
        max_df=MAX_SHARE,
        sublinear_tf=True,
    )
    matrix = vectorizer.fit_transform(texts)
    decomposition = TruncatedSVD(min(dimensions, matrix.shape[1] - 1), random_state=SEED)
    vectors = normalize(decomposition.fit_transform(matrix))
    terms = vectorizer.get_feature_names_out()
    facts = {
        "terms": len(terms),
        "explained variance": round(float(decomposition.explained_variance_ratio_.sum()), 3),
        "top terms": [", ".join(terms[np.argsort(-np.abs(row))[:8]]) for row in decomposition.components_[:10]],
    }
    return vectors.astype(np.float32), facts


def _save(path: Path, handles: pd.Series, vectors: np.ndarray) -> None:
    table = pd.DataFrame(vectors, columns=[f"d{i}" for i in range(vectors.shape[1])])
    table.insert(0, "handle", handles.to_numpy())
    table.to_parquet(path, index=False)


def embed(data_dir: Path) -> None:
    """Write ``emb_lsa``, ``emb_topic`` and ``specter2_input`` for the analyzed theses.

    The vocabulary and the decomposition are fitted on all analyzed theses of all years, so that new topics are
    represented as well as old ones. No outcome of the study is used.

    Args:
        data_dir: Data directory with ``processed/theses.parquet``.
    """
    processed = data_dir / "processed"
    table = pd.read_parquet(processed / "theses.parquet")
    table = table[table["in_analysis"]].reset_index(drop=True)
    title = table["title_en"].fillna("")
    keywords = table["keywords_en"].map(lambda words: "; ".join(words))
    for name, texts in (("emb_lsa", title + ". " + table["abstract_en"]), ("emb_topic", title + ". " + keywords)):
        vectors, facts = lsa_vectors(texts.tolist())
        _save(processed / f"{name}.parquet", table["handle"], vectors)
        logger.info(
            "%s: %d x %d, %s terms, explained variance %s",
            name,
            *vectors.shape,
            facts["terms"],
            facts["explained variance"],
        )
        for number, terms in enumerate(facts["top terms"], 1):
            logger.info("  component %d: %s", number, terms)
    inputs = table[["handle", "year", "title_en", "abstract_en"]]
    inputs.to_parquet(processed / "specter2_input.parquet", index=False)
    logger.info("Wrote the input for Colab: %d theses", len(inputs))
