# How to check the dataset

You get two zip files with the ready data. You do not need to download or process anything.

## 1. Get the code

```bash
git checkout main
git pull
uv sync --all-extras
```

No `uv` yet? See the main [README](../../README.md).

## 2. Put the data in

Unzip **both** files into the root folder of the repository (the folder with `pyproject.toml`).

- `san_data.zip`: the tables
- `san_embeddings.zip`: the embeddings

You should get:

```
data/
  raw/manifest.json
  processed/theses.parquet
  processed/theses.csv
  processed/theses_raw.parquet
  processed/style_features.parquet
  processed/emb_lsa.parquet
  processed/emb_topic.parquet
  processed/emb_specter2.parquet
  processed/details/normalization_examples.csv
```

`data/` is ignored by git. Do not commit it.

## 3. Run the checks

Open [preprocessed_dataset.ipynb](preprocessed_dataset.ipynb) in VS Code, choose the `.venv` kernel and press
**Run All**. It takes about a minute.

The check passed if **no cell stops with an error**. The first check (6.0) tells whether you have the same version
of the files as the team. Section 6 holds the checks, section 3 describes every column.

Tests of the code:

```bash
uv run pytest
```

## 4. Use the data

```python
import pandas as pd

theses = pd.read_parquet("data/processed/theses.parquet")
theses = theses[theses.in_analysis]  # always filter first

emb = pd.read_parquet("data/processed/emb_specter2.parquet")  # same theses, same order
style = pd.read_parquet("data/processed/style_features.parquet")
data = theses.merge(style, on="handle")
```

## Optional: build everything again from the downloaded records

Only if you want to check the processing itself. It takes about 15 minutes.

1. Unzip `raw.zip` into `data/`, so that `data/raw/pages/` exists.
2. Run:

```bash
uv run theses preprocess
uv run theses embed
```

After a rebuild, check 6.0 may fail because the new files differ in their bytes. That is expected. Only when the
team agrees on a new version, run `uv run theses manifest` and commit the manifest.

SPECTER2 is not built by these commands. It needs a GPU: run [collect_emb_colab.ipynb](collect_emb_colab.ipynb) in
Google Colab. You only need this if the set of analyzed theses or their texts changed.
