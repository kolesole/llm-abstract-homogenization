# PDF item 3: text normalization

| fact | value |
| --- | --- |
| run at | 2026-12-08T19:08:29+00:00 |
| snapshot | 2026-12-03T21:59:18+00:00 |
| years | 2019-2026 |
| rows in | 31120 |
| rows out | 31120 |
| seconds | 40.5 |
| values changed by anything | 9045 |
| theses with unrecoverable characters (U+FFFD) | 0 |
| abstracts with LaTeX formulas, which are kept as written | 64 |
| abstracts with words written together | 297 |

## Titles and abstracts repaired, per period

| repair | before | transition | post | outside |
| --- | --- | --- | --- | --- |
| library header | 4 | 0 | 0 | 0 |
| translator footer | 0 | 2 | 6 | 0 |
| heading 'Abstract' | 48 | 10 | 15 | 0 |
| keyword list at the end | 7 | 3 | 2 | 0 |
| broken words | 46 | 55 | 202 | 0 |
| missing space after period | 140 | 47 | 60 | 0 |
| LaTeX punctuation | 52 | 32 | 39 | 0 |
| ligatures | 19 | 5 | 2 | 0 |
| lookalike letters | 3 | 0 | 2 | 0 |

## Values changed, per kind of change and column

| change | title_en | abstract_en | department | programme | keywords_en |
| --- | --- | --- | --- | --- | --- |
| HTML entities | 157 | 2087 | 0 | 0 | 144 |
| HTML markup | 0 | 1 | 0 | 0 | 0 |
| LaTeX markup | 0 | 259 | 0 | 0 | 30 |
| corrupted characters | 0 | 4 | 0 | 0 | 0 |
| control characters | 1 | 74 | 0 | 0 | 0 |
| Unicode composition (NFC) | 0 | 7 | 0 | 0 | 0 |
| line breaks | 0 | 3651 | 0 | 0 | 0 |
| redundant whitespace | 530 | 1647 | 0 | 0 | 453 |

## Values left empty after cleaning

| column | values |
| --- | --- |
| title_en | 0 |
| abstract_en | 0 |
| department | 0 |
| programme | 0 |
| keywords_en | 0 |

Per-thesis details (201 rows): `data/processed/details/normalization_examples.csv`
