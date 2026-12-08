"""Words whose use rose sharply with LLMs, after Kobak et al., https://arxiv.org/abs/2406.07016.

The list in ``resources/excess_words.csv`` comes from https://github.com/berenslab/llm-excess-vocab (MIT license).
"""

import csv
from collections.abc import Iterable
from pathlib import Path

WORD_LIST = Path(__file__).parents[1] / "resources" / "excess_words.csv"
# A word that was already common before the LLMs says little, so only rarer ones are markers.
MAX_BASELINE_SHARE = 0.02


def style_words() -> frozenset[str]:
    """Return the words that the authors marked as style only, not content."""
    with WORD_LIST.open(encoding="utf-8", newline="") as file:
        return frozenset(row["word"] for row in csv.DictReader(file) if row["type"] == "style")


def marker_words(baseline: Iterable[list[str]]) -> frozenset[str]:
    """Return the style words that were rare in the baseline abstracts.

    Args:
        baseline: Lower-case words of every abstract issued before the LLMs.
    """
    candidates = style_words()
    documents = 0
    containing = dict.fromkeys(candidates, 0)
    for words in baseline:
        documents += 1
        for word in candidates.intersection(words):
            containing[word] += 1
    return frozenset(word for word, count in containing.items() if count <= MAX_BASELINE_SHARE * documents)
