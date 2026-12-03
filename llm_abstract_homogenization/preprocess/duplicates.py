"""Detection of identical and near-identical abstracts."""

import re

from datasketch import MinHash, MinHashLSH

SHINGLE_WORDS = 5
NEAR_DUPLICATE_JACCARD = 0.9
# Candidates are searched with a lower threshold and then verified exactly.
CANDIDATE_JACCARD = 0.8
PERMUTATIONS = 128


def canonical_text(text: str) -> str:
    """Reduce a text to its lower-case words.

    Args:
        text: Normalized text.
    """
    return " ".join(re.findall(r"\w+", text.casefold()))


def _shingles(text: str) -> set[str]:
    words = text.split()
    return {" ".join(words[i : i + SHINGLE_WORDS]) for i in range(len(words) - SHINGLE_WORDS + 1)}


def _root(parents: list[int], item: int) -> int:
    while parents[item] != item:
        parents[item] = parents[parents[item]]
        item = parents[item]
    return item


def _near_duplicate_roots(texts: list[str]) -> list[int]:
    """Join distinct canonical texts whose shingle sets are almost equal."""
    parents = list(range(len(texts)))
    index = MinHashLSH(threshold=CANDIDATE_JACCARD, num_perm=PERMUTATIONS)
    shingle_sets = [_shingles(text) for text in texts]
    template = MinHash(num_perm=PERMUTATIONS)
    for position, shingles in enumerate(shingle_sets):
        if not shingles:
            continue
        signature = template.copy()
        signature.update_batch([shingle.encode() for shingle in shingles])
        for other in index.query(signature):
            common = len(shingles & shingle_sets[other])
            if common / len(shingles | shingle_sets[other]) >= NEAR_DUPLICATE_JACCARD:
                parents[_root(parents, position)] = _root(parents, other)
        index.insert(position, signature)
    return [_root(parents, position) for position in range(len(texts))]


def duplicate_groups(texts: list[str | None]) -> list[int | None]:
    """Group identical and near-identical texts.

    Args:
        texts: Texts to compare; ``None`` entries are never grouped.

    Returns:
        Group number per text, ``None`` for texts without a twin. Groups are numbered by first appearance.
    """
    canonical = [canonical_text(text) if text else "" for text in texts]
    distinct = list(dict.fromkeys(text for text in canonical if text))
    root_of = dict(zip(distinct, _near_duplicate_roots(distinct), strict=True))

    sizes: dict[int, int] = {}
    for text in canonical:
        if text:
            sizes[root_of[text]] = sizes.get(root_of[text], 0) + 1

    numbers: dict[int, int] = {}
    return [
        numbers.setdefault(root_of[text], len(numbers)) if text and sizes[root_of[text]] > 1 else None
        for text in canonical
    ]


def later_duplicates(groups: list[int | None], order: list[tuple[str, str]]) -> list[bool]:
    """Mark every member of a group except the earliest one.

    Args:
        groups: Result of :func:`duplicate_groups`.
        order: Sort key of every row, such as date of issue and handle.
    """
    earliest: dict[int, int] = {}
    for position, group in enumerate(groups):
        if group is not None and (group not in earliest or order[position] < order[earliest[group]]):
            earliest[group] = position
    return [group is not None and earliest[group] != position for position, group in enumerate(groups)]
