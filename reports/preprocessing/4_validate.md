# PDF item 2: missing values and invalid abstracts

| fact | value |
| --- | --- |
| run at | 2026-12-03T22:40:55+00:00 |
| snapshot | 2026-12-03T21:59:18+00:00 |
| years | 2019-2026 |
| rows in | 31120 |
| rows out | 31120 |
| seconds | 2.5 |
| short means fewer words than | 30 |

## Flagged theses per period

|  | before | transition | post | all |
| --- | --- | --- | --- | --- |
| flag_missing_abstract_cs | 25 (0.2%) | 47 (0.6%) | 18 (0.2%) | 90 (0.3%) |
| flag_missing_abstract_en | 25 (0.2%) | 47 (0.6%) | 18 (0.2%) | 90 (0.3%) |
| flag_placeholder_abstract_cs | 3 (0.0%) | 0 (0.0%) | 0 (0.0%) | 3 (0.0%) |
| flag_placeholder_abstract_en | 3 (0.0%) | 0 (0.0%) | 0 (0.0%) | 3 (0.0%) |
| flag_short_abstract_cs | 367 (3.1%) | 155 (2.1%) | 148 (1.2%) | 670 (2.2%) |
| flag_short_abstract_en | 217 (1.9%) | 81 (1.1%) | 81 (0.7%) | 379 (1.2%) |
| flag_truncated_abstract_cs | 215 (1.8%) | 121 (1.6%) | 191 (1.6%) | 527 (1.7%) |
| flag_truncated_abstract_en | 233 (2.0%) | 147 (2.0%) | 205 (1.7%) | 585 (1.9%) |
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
| title_cs | 0 (0.0%) |
| title_en | 0 (0.0%) |
| keywords_cs | 90 (0.3%) |
| keywords_en | 90 (0.3%) |

## Abstract length in words

| abstract | period | count | min | p1 | median | p99 | max |
| --- | --- | --- | --- | --- | --- | --- | --- |
| cs | before | 11652 | 1 | 18.0 | 86.0 | 269.0 | 469 |
| cs | transition | 7457 | 6 | 23.0 | 96.0 | 288.0 | 517 |
| cs | post | 11921 | 5 | 28.0 | 111.0 | 313.0 | 492 |
| en | before | 11652 | 1 | 19.0 | 105.0 | 326.49 | 569 |
| en | transition | 7457 | 6 | 27.56 | 118.0 | 351.44 | 662 |
| en | post | 11921 | 6 | 35.0 | 134.0 | 364.0 | 611 |

Per-thesis details (2167 rows): `data/processed/details/invalid_abstracts.csv`
