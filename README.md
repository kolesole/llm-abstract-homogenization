# llm-abstract-homogenization

Did the writing style and lexical diversity of CTU thesis abstracts change after LLMs appeared? Semester project in
statistical analysis. Data: 30,135 bachelor's and master's theses of 2019-2026 from the university repository
([DSpace](https://dspace.cvut.cz)), English texts only.

## Notebooks

### Dataset

| notebook | what is inside |
|---|---|
| [dataset_construction.ipynb](notebooks/dataset/dataset_construction.ipynb) | how the dataset was built: collection, repairs, filters, measures, embeddings and checks |
| [preprocessed_dataset.ipynb](notebooks/dataset/preprocessed_dataset.ipynb) | the columns which the analysis uses |
| [collect_emb_colab.ipynb](notebooks/dataset/collect_emb_colab.ipynb) | SPECTER2 embeddings, run on a GPU in Google Colab |

### Methods

| notebook | method |
|---|---|
| [dimensionality_reduction.ipynb](notebooks/methods/dimensionality_reduction.ipynb) | PCA and t-SNE |
| [clustering.ipynb](notebooks/methods/clustering.ipynb) | k-means and HDBSCAN |
| [linear_regression_mixed.ipynb](notebooks/methods/linear_regression_mixed.ipynb) | linear, weighted and mixed-effects regression |
| [glm.ipynb](notebooks/methods/glm.ipynb) | generalized linear models and interrupted time series of marker words |

## Project layout

```
llm_abstract_homogenization/   code which builds the dataset
notebooks/dataset/             dataset notebooks
notebooks/methods/             one notebook per method
reports/preprocessing/         report of every preprocessing step
tests/                         tests of the code
data/                          the data, not in git
```

## For developers

### Install

Install [uv](https://docs.astral.sh/uv/).

macOS and Linux:

```bash
wget -qO- https://astral.sh/uv/install.sh | sh
```

Windows:

```bash
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Then install the dependencies:

```bash
uv sync --all-extras
```

### Data

The data are **not in git**. You get two zip files from the team: `san_data.zip` and `san_embeddings.zip`. Unzip
**both** into the root folder of the repository (the folder with `pyproject.toml`). You should get:

```
data/
  raw/manifest.json
  processed/theses.parquet           main table, one row per thesis
  processed/theses.csv               the same table as CSV
  processed/theses_raw.parquet       values as downloaded, before cleaning
  processed/style_features.parquet   110 style features
  processed/emb_specter2.parquet     embeddings, analyzed theses only
  processed/emb_lsa.parquet
  processed/emb_topic.parquet
  processed/details/
```

Do not commit `data/` and do not change the files in it.

### Run

Open a notebook in VS Code, choose the `.venv` kernel and press **Run All**.

```bash
uv run pytest
```

### Load the data

```python
from pathlib import Path

import pandas as pd

DATA = Path("../../data/processed")  # from a notebook in notebooks/<folder>/

theses = pd.read_parquet(DATA / "theses.parquet")
theses = theses[theses.in_analysis].reset_index(drop=True)  # always filter first

style = pd.read_parquet(DATA / "style_features.parquet")
data = theses.merge(style, on="handle")

emb = pd.read_parquet(DATA / "emb_specter2.parquet")  # the same theses, in the same order
assert list(emb.handle) == list(theses.handle)
X = emb.drop(columns="handle").to_numpy()
```

### Build the dataset again

Only needed to check the processing itself. It takes about 15 minutes. Unzip `raw.zip` into `data/`, so that
`data/raw/pages/` exists, and run:

```bash
uv run theses preprocess
uv run theses embed
```

The SPECTER2 vectors are not built by these commands, because they need a GPU: run
[collect_emb_colab.ipynb](notebooks/dataset/collect_emb_colab.ipynb). The file is also part of `san_embeddings.zip`.

### Rules

- Read the data from `data/processed/` only. Every analysis starts from `in_analysis`.
- One branch per change, `fea/<name>` or `docs/<name>`, from an up-to-date `main`, with a pull request into `main`.
- Code used by more than one notebook goes to `llm_abstract_homogenization/`, with a test in `tests/`.
- Do not change the preprocessing without the team: it changes the data for everyone.
