"""Resumable harvest of the repository over OAI-PMH."""

import gzip
import json
import logging
import shutil
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path

from llm_abstract_homogenization.collect.client import PoliteClient

logger = logging.getLogger(__name__)

OAI_URL = "https://dspace.cvut.cz/server/oai/request"
REST_URL = "https://dspace.cvut.cz/server/api"
CTU_ROOT_UUID = "694ca88f-2514-47ee-be0d-fe751e3023b9"
METADATA_PREFIX = "xoai"
OAI_NS = "{http://www.openarchives.org/OAI/2.0/}"
THESIS_TYPES = {"bachelor": "bachelor thesis", "master": "master thesis"}
FIRST_COUNTED_YEAR = 2006
PROGRESS_EVERY = 20


class HarvestError(RuntimeError):
    """The repository answered with something that cannot be harvested."""


def parse_oai(content: bytes) -> ET.Element:
    """Parse an OAI-PMH response.

    Args:
        content: Raw XML of the response.

    Raises:
        HarvestError: If the response is not XML or carries an OAI error.
    """
    try:
        root = ET.fromstring(content)
    except ET.ParseError as error:
        raise HarvestError(f"The response is not valid XML: {error}") from error
    failure = root.find(f"{OAI_NS}error")
    if failure is not None:
        raise HarvestError(f"OAI error {failure.get('code')}: {failure.text}")
    return root


def write_atomic(path: Path, content: bytes) -> None:
    """Write a file so that an interrupted run never leaves a partial one.

    Args:
        path: Target file.
        content: Bytes to write.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes(content)
    temporary.replace(path)


def write_json(path: Path, data: object) -> None:
    """Atomically write ``data`` as UTF-8 JSON.

    Args:
        path: Target file.
        data: JSON-serializable value.
    """
    write_atomic(path, json.dumps(data, ensure_ascii=False, indent=2).encode())


def page_paths(pages_dir: Path) -> list[Path]:
    """Return the saved pages in harvesting order.

    Args:
        pages_dir: Directory with ``page-*.xml.gz`` files.
    """
    return sorted(pages_dir.glob("page-*.xml.gz"))


def _summarize_page(content: bytes) -> tuple[int, str | None, str | None]:
    """Return the number of records, the next resumption token and the total size."""
    root = parse_oai(content)
    records = len(root.findall(f"{OAI_NS}ListRecords/{OAI_NS}record"))
    token = root.find(f"{OAI_NS}ListRecords/{OAI_NS}resumptionToken")
    if token is None:
        return records, None, None
    return records, token.text or None, token.get("completeListSize")


def harvest_pages(client: PoliteClient, pages_dir: Path) -> int:
    """Download all record pages, continuing after the last saved one.

    Args:
        client: HTTP access to the repository.
        pages_dir: Where to save the gzipped pages.

    Returns:
        Total number of records in all saved pages.
    """
    saved = page_paths(pages_dir)
    total_records = 0
    token = None
    for path in saved:
        records, token, _ = _summarize_page(gzip.decompress(path.read_bytes()))
        total_records += records
    if saved and token is None:
        return total_records

    index = len(saved)
    while True:
        params = {"verb": "ListRecords"}
        params |= {"resumptionToken": token} if token else {"metadataPrefix": METADATA_PREFIX}
        content = client.get(OAI_URL, params)
        records, token, size = _summarize_page(content)
        write_atomic(pages_dir / f"page-{index:05d}.xml.gz", gzip.compress(content))
        total_records += records
        index += 1
        if index % PROGRESS_EVERY == 0 or token is None:
            logger.info("Saved %d pages, %d of %s records", index, total_records, size or total_records)
        if token is None:
            return total_records


def fetch_set_names(client: PoliteClient) -> dict[str, str]:
    """Return the names of all OAI sets (communities and collections).

    Args:
        client: HTTP access to the repository.
    """
    names: dict[str, str] = {}
    params = {"verb": "ListSets"}
    while True:
        root = parse_oai(client.get(OAI_URL, params))
        for item in root.iter(f"{OAI_NS}set"):
            names[item.findtext(f"{OAI_NS}setSpec", "")] = item.findtext(f"{OAI_NS}setName", "")
        token = root.findtext(f"{OAI_NS}ListSets/{OAI_NS}resumptionToken")
        if not token:
            return names
        params = {"verb": "ListSets", "resumptionToken": token}


def fetch_faculty_sets(client: PoliteClient) -> list[str]:
    """Return the set specs of faculties and institutes directly under the CTU community.

    Args:
        client: HTTP access to the repository.
    """
    url = f"{REST_URL}/core/communities/{CTU_ROOT_UUID}/subcommunities"
    specs: list[str] = []
    page = 0
    while True:
        data = json.loads(client.get(url, {"size": 100, "page": page}))
        for community in data["_embedded"]["subcommunities"]:
            specs.append("com_" + community["handle"].replace("/", "_"))
        page += 1
        if page >= data["page"]["totalPages"]:
            return specs


def fetch_expected_counts(client: PoliteClient, last_year: int) -> dict[str, dict[str, int]]:
    """Count theses per year of issue with the search API, to check completeness later.

    Args:
        client: HTTP access to the repository.
        last_year: Last year of issue to count.
    """
    counts: dict[str, dict[str, int]] = {}
    for year in range(FIRST_COUNTED_YEAR, last_year + 1):
        counts[str(year)] = {}
        for short_name, thesis_type in THESIS_TYPES.items():
            params = {
                "dsoType": "item",
                "size": 1,
                "f.dateIssued": f"[{year} TO {year}],equals",
                "f.itemtype": f"{thesis_type},equals",
            }
            data = json.loads(client.get(f"{REST_URL}/discover/search/objects", params))
            counts[str(year)][short_name] = data["_embedded"]["searchResult"]["page"]["totalElements"]
    return counts


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def collect(client: PoliteClient, raw_dir: Path, fresh: bool = False) -> None:
    """Download everything the preprocessing needs into ``raw_dir``.

    A finished download is left untouched, an interrupted one is continued.

    Args:
        client: HTTP access to the repository.
        raw_dir: Target directory.
        fresh: Delete the previous download and start over.
    """
    manifest_path = raw_dir / "manifest.json"
    pages_dir = raw_dir / "pages"
    if fresh:
        manifest_path.unlink(missing_ok=True)
        shutil.rmtree(pages_dir, ignore_errors=True)

    manifest = json.loads(manifest_path.read_text("utf-8")) if manifest_path.exists() else {}
    if manifest.get("finished_at"):
        logger.info("Download finished at %s already; use --fresh to repeat it", manifest["finished_at"])
        return
    manifest.setdefault("started_at", _now())
    manifest["finished_at"] = None
    write_json(manifest_path, manifest)

    logger.info("Downloading collection names")
    write_json(raw_dir / "sets.json", fetch_set_names(client))
    write_json(raw_dir / "faculties.json", fetch_faculty_sets(client))
    logger.info("Downloading records")
    manifest["records"] = harvest_pages(client, pages_dir)
    logger.info("Counting theses with the search API")
    manifest["expected_counts"] = fetch_expected_counts(client, datetime.now(UTC).year)
    manifest["finished_at"] = _now()
    write_json(manifest_path, manifest)
    logger.info("Done: %d records in %s", manifest["records"], raw_dir)
