# llm-abstract-homogenization

Did the writing style and lexical diversity of CTU thesis abstracts change after LLMs appeared? Semester project in
statistical analysis. Data: bachelor and master theses of 2019-2026 from the university repository, English texts only.

## Development

### Install uv

macOS and Linux:

```bash
wget -qO- https://astral.sh/uv/install.sh | sh
```

Windows:

```bash
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

### Install Dependencies

```bash
uv sync --all-extras
```

## Data

The data are **not in git**. You get two zip files from the team: `san_data.zip` and `san_embeddings.zip`.

Unzip **both** into the root folder of the repository, the one with `pyproject.toml`. The zip files already contain the
folder `data/`, so you do not need to create anything. You should get:

```
llm-abstract-homogenization/
  data/
    raw/manifest.json
    processed/
      theses.parquet               main table, one row per thesis
      theses.csv                   the same table as CSV
      theses_raw.parquet           values as downloaded, before cleaning
      style_features.parquet       110 style features
      emb_specter2.parquet         embeddings, analyzed theses only
      emb_lsa.parquet
      emb_topic.parquet
      details/normalization_examples.csv
```

`data/` is ignored by git. Do not commit it and do not change the files in it.

To check that the files are complete and are the version of the team, run the notebook
[preprocessed_dataset.ipynb](notebooks/preprocessing/preprocessed_dataset.ipynb) (kernel `.venv`, Run All). It also
describes every column. More in [notebooks/preprocessing/README.md](notebooks/preprocessing/README.md).

### Load the data

```python
from pathlib import Path

import pandas as pd

DATA = Path("../../data/processed")  # from a notebook in notebooks/<folder>/

theses = pd.read_parquet(DATA / "theses.parquet")
theses = theses[theses.in_analysis].reset_index(drop=True)  # always filter first: 30,135 theses

style = pd.read_parquet(DATA / "style_features.parquet")
data = theses.merge(style, on="handle")

emb = pd.read_parquet(DATA / "emb_specter2.parquet")  # the same theses, in the same order
assert list(emb.handle) == list(theses.handle)
X = emb.drop(columns="handle").to_numpy()
```

Read sections 7 (limitations) and 8 (notes for the methods) of the report before you start.

## Where to work on the methods

Put the work into **`notebooks/methods/`**, one notebook per method. Planned notebooks:

| notebook | method |
|---|---|
| `notebooks/methods/linear_regression_mixed.ipynb` | linear regression (mixed) |
| `notebooks/methods/glm_marker_words.ipynb` | GLM (Poisson, negative binomial) with time |
| `notebooks/methods/clustering.ipynb` | k-means and e-means |
| `notebooks/methods/dimension_reduction.ipynb` | PCA and other dimension reduction |

The exploratory analysis (outliers, assumptions) goes to `notebooks/eda/`.

Rules:

- Read the data from `data/processed/` only. Never write there.
- Every analysis starts from `in_analysis`.
- One branch for one method, named `fea/<method>` (for example `fea/clustering`). Start it from an up-to-date `main`
  and open a pull request into `main`.
- Code used by more than one notebook goes to `llm_abstract_homogenization/`, with a test in `tests/`.
- Do not change the preprocessing (`llm_abstract_homogenization/preprocess/`) without the team: it changes the data
  for everyone. If you find a problem, open an issue.
