"""Features of writing style that depend little on the topic, and the similarity of styles.

Dashes, quotes, apostrophes and line breaks are not used: the repository damages them differently in different years.
"""

import re
from collections import Counter
from collections.abc import Iterator

import numpy as np

FUNCTION_WORDS = (
    *("a", "an", "the", "this", "that", "these", "those", "its", "their", "his", "her", "our", "my"),
    *("it", "they", "we", "i", "which", "who", "what", "where", "there"),
    *("of", "in", "to", "for", "on", "with", "by", "from", "at", "as", "into", "about", "through", "between"),
    *("within", "without", "during", "under", "over", "after", "before", "using", "based"),
    *("and", "or", "but", "nor", "so", "if", "while", "because", "although", "whether", "than"),
    *("is", "are", "was", "were", "be", "been", "being", "has", "have", "had", "will", "would", "can"),
    *("could", "may", "should", "must", "do", "does"),
    *("not", "no", "also", "only", "such", "both", "each", "all", "some", "other", "more", "most", "very"),
    *("well", "then", "how", "when", "first", "one"),
)
TRANSITION_WORDS = frozenset(
    [
        *("however", "moreover", "furthermore", "additionally", "therefore", "thus", "consequently", "nevertheless"),
        *("hence", "finally", "firstly", "secondly", "lastly", "subsequently", "ultimately", "notably", "meanwhile"),
        *("conversely", "accordingly", "besides"),
    ]
)
FIRST_PERSON = frozenset(["i", "we", "my", "our", "me", "us"])
POS_TAGS = (*("ADJ", "ADP", "ADV", "AUX", "CCONJ", "DET", "NOUN", "NUM", "PART", "PRON", "PROPN", "SCONJ", "VERB"),)
# The window of the length-controlled similarity.
WINDOW_WORDS = 75
_WORD = re.compile(r"[A-Za-z]+(?:[-'’][A-Za-z]+)*")


def style_vector(tokens: list[tuple[str, str, str]], sentences: int) -> dict[str, float]:
    """Compute the style features of one text.

    Args:
        tokens: Lower-case word, part of speech and dependency label of every word.
        sentences: Number of sentences.
    """
    total = len(tokens)
    words = Counter(word for word, _, _ in tokens)
    tags = Counter(tag for _, tag, _ in tokens)
    features = {f"fw_{word}": 100 * words[word] / total for word in FUNCTION_WORDS}
    features |= {f"pos_{tag}": 100 * tags[tag] / total for tag in POS_TAGS}
    # One passive subject or auxiliary per passive clause; "auxpass" marks the auxiliary.
    features["passive_per_sentence"] = sum(label == "auxpass" for _, _, label in tokens) / max(sentences, 1)
    features["transitions_per_100w"] = 100 * sum(words[word] for word in TRANSITION_WORDS) / total
    features["first_person_per_100w"] = 100 * sum(words[word] for word in FIRST_PERSON) / total
    return features


def parse_texts(texts: list[str]) -> Iterator[tuple[list[tuple[str, str, str]], list[int]]]:
    """Tag the words of every text with spaCy.

    Args:
        texts: Normalized abstracts.

    Yields:
        The words with their tags, and for every word the number of its sentence.
    """
    import spacy

    nlp = spacy.load("en_core_web_sm", disable=["ner", "lemmatizer"])
    for doc in nlp.pipe(texts, batch_size=64):
        tokens, sentence_of = [], []
        for number, sentence in enumerate(doc.sents):
            for token in sentence:
                if _WORD.fullmatch(token.text) or token.text in ("'s", "’s", "n't"):
                    tokens.append((token.lower_, token.pos_, token.dep_))
                    sentence_of.append(number)
        yield tokens, sentence_of


def similarity_to_group(vectors: np.ndarray, groups: list[object], reference: np.ndarray) -> np.ndarray:
    """Mean cosine similarity of every text to all other texts of its group.

    Features are standardized with the mean and deviation of the reference rows, so that every period is measured on
    the same scale and rare features weigh as much as frequent ones.

    Args:
        vectors: One row of features per text.
        groups: Group of every row.
        reference: Boolean mask of the baseline rows.

    Returns:
        Similarity per row, ``nan`` when the group has no other text.
    """
    mean = vectors[reference].mean(axis=0)
    deviation = vectors[reference].std(axis=0)
    scaled = (vectors - mean) / np.where(deviation > 0, deviation, 1)
    length = np.linalg.norm(scaled, axis=1, keepdims=True)
    unit = scaled / np.where(length > 0, length, 1)
    members: dict[object, list[int]] = {}
    for index, group in enumerate(groups):
        members.setdefault(group, []).append(index)
    result = np.full(len(vectors), np.nan)
    for rows in members.values():
        if len(rows) > 1:
            total = unit[rows].sum(axis=0)
            result[rows] = (unit[rows] @ total - np.sum(unit[rows] ** 2, axis=1)) / (len(rows) - 1)
    return result
