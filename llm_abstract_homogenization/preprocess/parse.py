"""Reading of the saved ``xoai`` pages."""

import gzip
import re
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

from llm_abstract_homogenization.collect.harvest import OAI_NS, page_paths, parse_oai

XOAI_NS = "{http://www.lyncode.com/xoai}"
THESIS_TYPES = {
    "bachelor thesis": "bachelor",
    "bakalářská práce": "bachelor",
    "master thesis": "master",
    "diplomová práce": "master",
}
_DATE = re.compile(r"(\d{4})(-\d{2}(-\d{2})?)?")


@dataclass
class RawRecord:
    """One OAI record with its metadata fields grouped by name and language."""

    handle: str
    datestamp: str
    sets: list[str]
    deleted: bool = False
    fields: dict[str, list[tuple[str | None, str]]] = field(default_factory=dict)

    def values(self, name: str, language: str | None = None) -> list[str]:
        """Return the values of a field, optionally of a single language.

        Args:
            name: Dotted field name such as ``dc.title``.
            language: Two letter code; all languages when omitted.
        """
        return [value for lang, value in self.fields.get(name, []) if language is None or lang == language]

    def first(self, name: str, language: str | None = None) -> str | None:
        """Return the first value of a field or ``None``.

        Args:
            name: Dotted field name.
            language: Two letter code; any language when omitted.
        """
        return next(iter(self.values(name, language)), None)


def _walk(element: ET.Element, path: list[str], fields: dict[str, list[tuple[str | None, str]]]) -> None:
    """Collect ``value`` fields; the innermost element name is the language of the value."""
    for child in element:
        if child.tag == f"{XOAI_NS}element":
            _walk(child, [*path, child.get("name", "")], fields)
        elif child.get("name") == "value" and len(path) > 1 and child.text and child.text.strip():
            language = None if path[-1] == "none" else path[-1][:2].lower()
            fields.setdefault(".".join(path[:-1]), []).append((language, child.text.strip()))


def parse_record(record: ET.Element) -> RawRecord:
    """Convert one ``<record>`` element.

    Args:
        record: OAI-PMH record.
    """
    header = record.find(f"{OAI_NS}header")
    identifier = header.findtext(f"{OAI_NS}identifier", "")
    parsed = RawRecord(
        handle=identifier.rsplit(":", 1)[-1],
        datestamp=header.findtext(f"{OAI_NS}datestamp", ""),
        sets=[item.text for item in header.findall(f"{OAI_NS}setSpec")],
        deleted=header.get("status") == "deleted",
    )
    metadata = record.find(f"{OAI_NS}metadata/{XOAI_NS}metadata")
    if metadata is not None:
        _walk(metadata, [], parsed.fields)
    return parsed


def iter_records(pages_dir: Path) -> Iterator[RawRecord]:
    """Yield all records of all saved pages.

    Args:
        pages_dir: Directory with ``page-*.xml.gz`` files.
    """
    for path in page_paths(pages_dir):
        root = parse_oai(gzip.decompress(path.read_bytes()))
        for record in root.iter(f"{OAI_NS}record"):
            yield parse_record(record)


def thesis_type(record: RawRecord) -> str | None:
    """Return ``bachelor``, ``master`` or ``None`` for other kinds of documents.

    Args:
        record: Parsed record.
    """
    for value in record.values("dc.type"):
        if kind := THESIS_TYPES.get(value.lower()):
            return kind
    return None


def date_issued(record: RawRecord) -> tuple[str, int] | None:
    """Return the date of issue and its year, or ``None`` when there is none.

    Args:
        record: Parsed record.
    """
    value = record.first("dc.date.issued")
    match = _DATE.match(value) if value else None
    return (match.group(0), int(match.group(1))) if match else None


def to_row(record: RawRecord, faculty_sets: set[str], set_names: dict[str, str]) -> dict[str, object]:
    """Extract the raw, not yet cleaned columns of a thesis.

    Args:
        record: Parsed record of a thesis with a date of issue.
        faculty_sets: Set specs of faculties and institutes.
        set_names: Names of all sets.
    """
    issued, year = date_issued(record)
    faculty = next((set_names.get(spec) for spec in record.sets if spec in faculty_sets), None)
    row = {
        "handle": record.handle,
        "date_issued": issued,
        "year": year,
        "thesis_type": thesis_type(record),
        "faculty": faculty,
        "department": record.first("theses.degree.grantor", "cs") or record.first("theses.degree.grantor"),
        "programme": record.first("theses.degree.programme", "cs") or record.first("theses.degree.programme"),
        "language": record.first("dc.language.iso"),
        "supervisor": record.values("dc.contributor.advisor"),
        "reviewer": record.values("dc.contributor.referee"),
    }
    # Only the English texts are studied.
    row["title_en"] = record.first("dc.title", "en")
    row["abstract_en"] = max(record.values("dc.description.abstract", "en"), key=len, default=None)
    row["keywords_en"] = record.values("dc.subject", "en")
    # Kept unchanged, so that every repair can be checked.
    row["abstract_en_raw"] = row["abstract_en"]
    return row
