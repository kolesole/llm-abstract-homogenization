# Extraction of theses (and duplicate records by identifier)

| fact | value |
| --- | --- |
| run at | 2026-12-03T22:51:48+00:00 |
| snapshot | 2026-12-03T21:59:18+00:00 |
| years | 2019-2026 |
| rows in | 0 |
| rows out | 31120 |
| seconds | 69.2 |
| records read | 69361 |
| theses of all years | 61913 |
| theses extracted | 31120 |

## Records left out

| reason | records |
| --- | --- |
| repeated handle | 0 |
| deleted | 19 |
| not a thesis | 7429 |
| no year of issue | 1180 |
| other year | 29613 |

## Theses in the repository by year of issue

| year | bachelor | master | total |
| --- | --- | --- | --- |
| 1999 | 0 | 1 | 1 |
| 2006 | 44 | 0 | 44 |
| 2007 | 41 | 0 | 41 |
| 2008 | 39 | 36 | 75 |
| 2009 | 81 | 58 | 139 |
| 2010 | 82 | 44 | 126 |
| 2011 | 1947 | 1994 | 3941 |
| 2012 | 2055 | 1995 | 4050 |
| 2013 | 2501 | 2076 | 4577 |
| 2014 | 2114 | 1799 | 3913 |
| 2015 | 972 | 651 | 1623 |
| 2016 | 1528 | 1094 | 2622 |
| 2017 | 2381 | 1953 | 4334 |
| 2018 | 2233 | 1893 | 4126 |
| 2019 | 1911 | 2004 | 3915 |
| 2020 | 2053 | 1941 | 3994 |
| 2021 | 2108 | 1660 | 3768 |
| 2022 | 2108 | 1636 | 3744 |
| 2023 | 2089 | 1671 | 3760 |
| 2024 | 2178 | 1684 | 3862 |
| 2025 | 2416 | 1733 | 4149 |
| 2026 | 2290 | 1638 | 3928 |
| 2027 | 1 | 0 | 1 |
| no year | 555 | 625 | 1180 |
| all | 33727 | 28186 | 61913 |

## Completeness against the search API

| year | type | extracted | search API | difference |
| --- | --- | --- | --- | --- |
| 2019 | bachelor | 1911 | 1911 | 0 |
| 2019 | master | 2004 | 2004 | 0 |
| 2020 | bachelor | 2053 | 2053 | 0 |
| 2020 | master | 1941 | 1941 | 0 |
| 2021 | bachelor | 2108 | 2108 | 0 |
| 2021 | master | 1660 | 1660 | 0 |
| 2022 | bachelor | 2108 | 2108 | 0 |
| 2022 | master | 1636 | 1636 | 0 |
| 2023 | bachelor | 2089 | 2089 | 0 |
| 2023 | master | 1671 | 1671 | 0 |
| 2024 | bachelor | 2178 | 2178 | 0 |
| 2024 | master | 1684 | 1684 | 0 |
| 2025 | bachelor | 2416 | 2416 | 0 |
| 2025 | master | 1733 | 1733 | 0 |
| 2026 | bachelor | 2290 | 2290 | 0 |
| 2026 | master | 1638 | 1638 | 0 |

Per-thesis details (1180 rows): `data/processed/details/theses_without_year.csv`
