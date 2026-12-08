"""A small description of the dataset files, so that everyone can check that they use the same version.

The manifest is committed to git, the data are not: an outdated copy of the data does not match it.
"""

import hashlib
import json
import logging
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

MANIFEST = Path("reports/preprocessing/dataset_manifest.json")
FILES = (
    "theses.parquet",
    "theses.csv",
    "theses_raw.parquet",
    "style_features.parquet",
    "emb_lsa.parquet",
    "emb_topic.parquet",
    "emb_specter2.parquet",
)


def sha256(path: Path) -> str:
    """Return the checksum of a file.

    Args:
        path: File to read.
    """
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def write_manifest(data_dir: Path, output: Path = MANIFEST) -> None:
    """Describe the processed files.

    Args:
        data_dir: Data directory with ``processed`` files, including the SPECTER2 embeddings.
        output: Where to write the manifest.
    """
    processed = data_dir / "processed"
    analyzed = pd.read_parquet(processed / "theses.parquet", columns=["in_analysis"]).in_analysis
    now = datetime.now(UTC)
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True)
    manifest = {
        "dataset_version": now.strftime("%Y-%m-%d"),
        "created_at": now.isoformat(timespec="seconds"),
        "source_snapshot": json.loads((data_dir / "raw" / "manifest.json").read_text("utf-8"))["finished_at"],
        "git_commit": commit.stdout.strip(),
        "n_records": len(analyzed),
        "n_analyzed": int(analyzed.sum()),
        "sha256": {name: sha256(processed / name) for name in FILES},
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(manifest, indent=2) + "\n", "utf-8")
    logger.info("Wrote %s", output)
