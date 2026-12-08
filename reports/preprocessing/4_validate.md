# PDF item 2: missing values and invalid abstracts

| fact | value |
| --- | --- |
| run at | 2026-12-08T19:09:01+00:00 |
| snapshot | 2026-12-03T21:59:18+00:00 |
| years | 2019-2026 |
| rows in | 31120 |
| rows out | 31120 |
| seconds | 23.9 |
| short means fewer words than | 30 |

## Flagged theses per period

|  | before | transition | post | all |
| --- | --- | --- | --- | --- |
| flag_missing_abstract_en | 25 (0.2%) | 47 (0.6%) | 18 (0.2%) | 90 (0.3%) |
| flag_placeholder_abstract_en | 3 (0.0%) | 0 (0.0%) | 2 (0.0%) | 5 (0.0%) |
| flag_short_abstract_en | 216 (1.8%) | 82 (1.1%) | 81 (0.7%) | 379 (1.2%) |
| flag_truncated_abstract_en | 18 (0.2%) | 8 (0.1%) | 14 (0.1%) | 40 (0.1%) |
| flag_title_only_abstract_en | 39 (0.3%) | 7 (0.1%) | 9 (0.1%) | 55 (0.2%) |
| flag_missing_metadata | 43 (0.4%) | 13 (0.2%) | 15 (0.1%) | 71 (0.2%) |

## Missing values per field

| field | missing |
| --- | --- |
| faculty | 0 (0.0%) |
| department | 0 (0.0%) |
| programme | 0 (0.0%) |
| supervisor | 57 (0.2%) |
| reviewer | 71 (0.2%) |
| language | 22684 (72.9%) |
| title_en | 0 (0.0%) |
| keywords_en | 90 (0.3%) |

## Abstract length in words

| period | count | min | p1 | median | p99 | max |
| --- | --- | --- | --- | --- | --- | --- |
| before | 11652 | 1 | 19.0 | 105.0 | 326.49 | 569 |
| transition | 7457 | 6 | 27.56 | 118.0 | 351.44 | 662 |
| post | 11921 | 6 | 35.0 | 134.0 | 364.0 | 611 |

Per-thesis details (479 rows): `data/processed/details/invalid_abstracts.csv`
