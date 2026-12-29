# The Dynamics of Stylistic Homogeneity and Lexical Diversity in Graduation Thesis Abstracts in the Era of LLMs

Semester project for Statistical Analysis (SAN), Czech Technical University in Prague, 2026.

We studied 30135 English abstracts of bachelor's and master's theses issued at CTU between January 2019 and September 2026.
We asked whether abstracts from the same faculty and year became more similar in style, whether vocabulary within each abstract became less diverse, and how the frequency of selected marker words changed over time.

Later abstracts were more similar to their peers and had more varied vocabulary in the period comparison.
Both findings were sensitive to the assumed time trend.
Marker words became more frequent during 2023.
The repository records when a thesis was issued.
It does not tell us whether the author used an LLM.

## Read the analysis

The four methods notebooks contain saved figures and tables.
You can review them in report order without downloading the dataset or running any code.

| Report section | Notebook | What to look for |
|---|---|---|
| 3.1 | [Dimensionality reduction](notebooks/methods/dimensionality_reduction.ipynb) | Pooled and separate PCA, t-SNE across seeds and perplexities |
| 3.2 | [Clustering](notebooks/methods/clustering.ipynb) | K-means stability, cosine similarity, HDBSCAN and faculty composition |
| 3.3 | [Linear and mixed-effects regression](notebooks/methods/linear_regression_mixed.ipynb) | Peer similarity, lexical diversity, seasonality and time trends |
| 3.4 | [Interrupted time series](notebooks/methods/glm.ipynb) | Marker counts, comparison of count models and quarterly rate ratios |

[Dataset construction](notebooks/dataset/dataset_construction.ipynb) documents collection, cleaning, exclusions and
the figures in Section 2. The [data dictionary](notebooks/dataset/preprocessed_dataset.ipynb) describes the variables.
The [SPECTER2 notebook](notebooks/dataset/collect_emb_colab.ipynb) generates embeddings in Google Colab.
The [preprocessing reports](reports/preprocessing/) record the checks at each step.

## Data availability

We collected public metadata from [CTU DSpace](https://dspace.cvut.cz/).
To request the processed dataset and embeddings, contact [Oleksii Kolesnichenko](mailto:kolesole@fel.cvut.cz) or [Alisa Skulakova](mailto:skulaali@fel.cvut.cz).

## Project layout

```
notebooks/
  dataset/                how the dataset was built, its columns, SPECTER2 in Colab
  methods/                one notebook per method (report sections 3.1-3.4)
llm_abstract_homogenization/
  collect/                download of the metadata from CTU DSpace
  preprocess/             cleaning, exclusions, text measures, style features
  embeddings.py           LSA vectors and the input for SPECTER2
  manifest.py             checksums of the dataset files
  resources/              published list of style words
reports/preprocessing/    what each preprocessing step changed
tests/                    tests of the pipeline
data/                     not in git, see Data availability
```

## Development

### Install

Use Python 3.12 or later and [uv](https://docs.astral.sh/uv/). From the repository root, run

```bash
uv sync --all-extras
```

### Data

Extract both `san_data.zip` and `san_embeddings.zip` into the repository root, next to `pyproject.toml`.
The methods notebooks read the files from `data/processed/`.

### Rebuild the dataset

You do not need this step to run the notebooks, if you already have two archives containing the finished dataset.
On 29 December 2026 CTU DSpace was not responding, so the dataset could not be rebuilt from scratch:
the first command below downloads the data from it.

If you want to rebuild it, use a separate folder, so that the files from the archives are kept:

```bash
uv run theses collect --data-dir data/rebuild
uv run theses preprocess --data-dir data/rebuild --reports-dir data/rebuild/reports
uv run theses embed --data-dir data/rebuild
```

The first command downloads the current content of the repository, so the numbers can differ from those in the report.
SPECTER2 vectors are computed separately in the [Colab notebook](notebooks/dataset/collect_emb_colab.ipynb).
