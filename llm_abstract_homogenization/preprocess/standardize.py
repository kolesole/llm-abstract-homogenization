"""Unification of names, study programmes and keywords."""

import re
import unicodedata
from collections import Counter
from collections.abc import Iterable

_TITLES = re.compile(
    r"(?<!\w)(?:Ing\.\s*arch\.|Ing\.|doc\.|prof\.|Mgr\.\s*A\.|Mgr\.|Bc\.|RNDr\.|PhDr\.|JUDr\.|MUDr\.|PaedDr\.|akad\."
    r"|arch\.|Ph\.\s?D\.|CSc\.?|DrSc\.?|Dr\.|M\.\s?Sc\.|MSc\.?|MBA|MPA|LL\.M\.|DiS\.|et al\.)(?!\w)",
    re.IGNORECASE,
)
# Some records carry a role instead of a person, such as "MAE supervisor".
_NOT_A_PERSON = re.compile(r"\b(?:supervisor|opponent|reviewer|referee)\b", re.IGNORECASE)
# A comma followed by a space separates keywords; "1,3-butadiene" stays whole.
_KEYWORD_SEPARATOR = re.compile(r";|,\s")
# Versions of one curriculum, such as "Informatika 2009" or "Informatics, valid until 2024".
_PROGRAMME_VERSION = re.compile(
    r"(?:,?\s+(?:platnost do|valid until))?\s+(?:19|20)\d\d(?:\s*\((?:bakalářská|magisterská)\))?$"
)
_PROGRAMME_NOISE = re.compile(r"[\s\-‐-―]+")


# Renamed departments. Each pair is confirmed by supervisors who appear under both names.
DEPARTMENT_RENAMES = {
    "ústav interiéru a výstavnictví": "ústav interiéru",
    "ústav zahradní a krajinné architektury": "ústav krajinářské architektury",
    **{
        f"ústav {name}": f"katedra {name}"
        for name in (
            "aplikované informatiky v dopravě",
            "aplikované matematiky",
            "dopravní telematiky",
            "dopravních prostředků",
            "letecké dopravy",
            "mechaniky a materiálů",
        )
    },
    "ústav dopravních systémů": "katedra dopravního inženýrství",
    "katedra dopravního inženýrství a dopravního plánování": "katedra dopravního inženýrství",
    **{
        f"oddělení {name}": f"institut {name}"
        for name in (
            "ekonomických studií",
            "manažerských studií",
            "pedagogických a psychologických studií",
            "veřejné správy a regionálních studií",
        )
    },
    "katedra ekonomiky a řízení stavebnictví": "katedra ekonomiky a řízení ve stavebnictví",
    "katedra zdravotního a ekologického inženýrství": "katedra vodního hospodářství obcí",
    "katedra hydromeliorací a krajinného inženýrství": "katedra vodního hospodářství krajiny",
}
# Programmes with an English name, and the Czech programme of the same field when there is one.
ENGLISH_PROGRAMMES = {
    "Informatics": "Informatika",
    "Informatics (in English)": "Informatika",
    "Open Informatics": "Otevřená informatika",
    "Cybernetics and Robotics": "Kybernetika a robotika",
    "Architecture and Urbanism": "Architektura a urbanismus",
    "Civil Engineering": "Stavební inženýrství",
    "Electrical Engineering, Power Engineering and Management": "Elektrotechnika, energetika a management",
    "Electronics and Communications": "Elektronika a komunikace",
    "Medical Electronics and Bioinformatics": "Lékařská elektronika a bioinformatika",
    "Economics and Management": "Ekonomika a management",
    "Innovation Project Management": "Projektové řízení inovací",
    "Landscape Architecture": "Krajinářská architektura",
    "Biomedical and Clinical Engineering": "Biomedicínská a klinická technika",
    "Biomedicínská a klinická technika (studium v angličtině)": "Biomedicínská a klinická technika",
    "Biomedical Technology": "Biomedicínská technika",
    "Nuclear and Particle Physics": "Jaderná a částicová fyzika",
    "Solid State Engineering": "Inženýrství pevných látek",
    "Physical Engineering": "Fyzikální inženýrství",
    "Professional Pilot": "Profesionální pilot",
    "Quantum Technologies": "Kvantové technologie",
    "Intelligent Transport Systems": "Inteligentní dopravní systémy",
    "Automation and Instrumentation Engineering": "Automatizační a přístrojová technika",
    "Aerospace Engineering": "Letectví a kosmonautika",
    "Master of Automotive Engineering": "Master of Automotive Engineering",
    "Master of Automotive Engineering (DD)": "Master of Automotive Engineering",
    "Master of Automotive Engineering (SD)": "Master of Automotive Engineering",
    "Bachelor of Mechanical Engineering": "Bachelor of Mechanical Engineering",
    "Electrical Engineering and Computer Science": "Electrical Engineering and Computer Science",
    "Water and Environmental Engineering": "Water and Environmental Engineering",
    "Smart Cities": "Smart Cities",
    "Structural Analysis of Monuments and Historical Constructions": "Structural Analysis of Monuments",
}
_CURRICULUM_NUMBER = re.compile(r"(?<=spojích) \d$")


def programme_group(programme: str | None) -> str | None:
    """Return one name for the Czech and English variants of a programme.

    Args:
        programme: Unified name of a study programme.
    """
    if not programme:
        return None
    return ENGLISH_PROGRAMMES.get(programme, _CURRICULUM_NUMBER.sub("", programme))


def _strip_diacritics(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c))


def clean_name(name: str) -> str:
    """Remove academic titles and surplus punctuation from a person's name.

    A placeholder naming only a role gives an empty string.

    Args:
        name: Name as stored in the repository.
    """
    if _NOT_A_PERSON.search(name):
        return ""
    name = " ".join(_TITLES.sub(" ", name).split())
    name = re.sub(r"\s+,", ",", name)
    return re.sub(r",{2,}", ",", name).strip(" ,;")


def name_key(name: str) -> str:
    """Return a key that ignores word order, diacritics, case and punctuation.

    Args:
        name: Cleaned name.
    """
    return " ".join(sorted(re.findall(r"\w+", _strip_diacritics(name).casefold())))


def programme_key(programme: str) -> str:
    """Return a key that ignores case, whitespace and dashes.

    Args:
        programme: Name of a study programme.
    """
    return _PROGRAMME_NOISE.sub("", programme.casefold())


def canonical_spellings(values: Iterable[tuple[str, str]]) -> dict[str, str]:
    """Pick the spelling to display for every key.

    The most frequent spelling wins; ties prefer the "Surname, Name" form and then the alphabet.

    Args:
        values: Pairs of key and spelling.
    """
    counts: dict[str, Counter[str]] = {}
    for key, spelling in values:
        counts.setdefault(key, Counter())[spelling] += 1
    return {key: min(spellings, key=lambda s: (-spellings[s], "," not in s, s)) for key, spellings in counts.items()}


def split_keywords(values: Iterable[str]) -> list[str]:
    """Split joined keyword strings and drop repetitions.

    Args:
        values: Keyword values of one language.
    """
    unique: dict[str, str] = {}
    for value in values:
        for part in _KEYWORD_SEPARATOR.split(value):
            if keyword := part.strip(" ,;"):
                unique.setdefault(keyword.casefold(), keyword)
    return list(unique.values())


def unify_names(columns: list[list[str]]) -> tuple[list[list[str]], list[list[str]]]:
    """Unify the spellings of persons across all theses.

    Args:
        columns: Raw names of every thesis.

    Returns:
        Display names and grouping keys, both aligned with ``columns``, without repeated persons.
    """
    cleaned = [[(name_key(name), name) for name in map(clean_name, names) if name_key(name)] for names in columns]
    canonical = canonical_spellings(pair for pairs in cleaned for pair in pairs)
    keys = [list(dict.fromkeys(key for key, _ in pairs)) for pairs in cleaned]
    return [[canonical[key] for key in row] for row in keys], keys


def unify_programmes(programmes: list[str | None]) -> list[str | None]:
    """Unify the spellings and curriculum versions of study programmes.

    Args:
        programmes: Raw programme of every thesis.
    """
    cleaned = [_PROGRAMME_VERSION.sub("", " ".join(p.split())) if p else None for p in programmes]
    canonical = canonical_spellings((programme_key(p), p) for p in cleaned if p)
    return [canonical[programme_key(p)] if p else None for p in cleaned]
