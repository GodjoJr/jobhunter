"""Reconnaissance des lieux d'Île-de-France (référentiel geo.api.gouv.fr, région 11, Licence Ouverte).

`resolve("Dublin, Ireland; Paris, France")` → commune, département, code INSEE et portée :
- `idf` : commune ou département d'Île-de-France reconnu ;
- `hors_idf` : lieu identifié hors Île-de-France ;
- `remote` : télétravail sans pays étranger ;
- `inconnu` : rien d'exploitable (« France », vide…).
"""

import json
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Literal

from jobhunter.pipeline.normalize import dept_from_postcode, fold

IDF_DEPARTMENTS = frozenset({"75", "77", "78", "91", "92", "93", "94", "95"})
Scope = Literal["idf", "hors_idf", "remote", "inconnu"]

ALIASES = {
    "la defense": "Puteaux",
    "paris la defense": "Puteaux",
    "region parisienne": None,
    "ile de france": None,
    "idf": None,
    "greater paris": None,
    "paris area": "Paris",
    "paris region": None,
}
REMOTE = re.compile(r"\b(remote|teletravail|full[ -]?remote|anywhere|distanciel|work from home)\b")
NEUTRAL = re.compile(
    r"\b(france|fr|europe|emea|eu|hybrid|hybride|on[ -]?site|sur site|or|ou|from|in|en|de|depuis|area|office|hq)\b"
)


@dataclass
class Geo:
    scope: Scope = "inconnu"
    city: str | None = None
    department: str | None = None
    insee_code: str | None = None
    postcode: str | None = None


def _key(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", fold(name)).strip()


@cache
def _communes() -> tuple[dict[str, dict], re.Pattern]:
    data = json.loads((Path(__file__).parent.parent / "data/communes_idf.json").read_text())
    index = {_key(c["n"]): c for c in data}
    names = sorted(index, key=len, reverse=True)
    # Les noms très courts (« Us », « Bry ») ne comptent que s'ils sont seuls dans le segment.
    pattern = re.compile(r"\b(" + "|".join(re.escape(n) for n in names if len(n) > 3) + r")\b")
    return index, pattern


@cache
def _arrondissements() -> dict[str, dict]:
    data = json.loads(
        (Path(__file__).parent.parent / "data/paris_arrondissements.json").read_text()
    )
    return {cp: a for a in data for cp in a["cp"]}


@cache
def centres() -> dict[str, tuple[float, float]]:
    """Code INSEE (commune ou arrondissement de Paris) → (longitude, latitude)."""
    index, _ = _communes()
    out = {c["i"]: tuple(c["c"]) for c in index.values()}
    out.update({a["i"]: tuple(a["c"]) for a in _arrondissements().values()})
    return out


def _segment(seg: str) -> Geo | None:
    index, pattern = _communes()
    key = _key(seg)
    if not key:
        return None
    if m := re.search(r"\b(\d{5})\b", key):
        cp = m.group(1)
        dept = dept_from_postcode(cp)
        commune = next((c for c in index.values() if cp in c["cp"]), None)
        if dept in IDF_DEPARTMENTS:
            insee = commune["i"] if commune else None
            if arr := _arrondissements().get(cp):
                insee = arr["i"]  # trajet calculé à l'arrondissement près
            return Geo("idf", commune["n"] if commune else None, dept, insee, cp)
        return Geo("hors_idf", None, dept, None, cp)

    def alias(with_city: bool) -> Geo | None:
        for name, city in ALIASES.items():
            if bool(city) == with_city and re.search(rf"\b{name}\b", key):
                c = index.get(_key(city)) if city else None
                return Geo(
                    "idf", c["n"] if c else None, c["d"] if c else None, c["i"] if c else None
                )
        return None

    if g := alias(True):
        return g
    found = index.get(key) or (index[m.group(1)] if (m := pattern.search(key)) else None)
    if found:
        return Geo("idf", found["n"], found["d"], found["i"])
    if g := alias(False):
        return g
    if m := re.fullmatch(r"(?:.*\D)?(7[5789]|9[1-5])(?:\D.*)?", key):
        if re.search(r"(^|\s)(7[5789]|9[1-5])(\s|$)", key):
            return Geo("idf", None, m.group(1))
    rest = NEUTRAL.sub(" ", REMOTE.sub(" ", key)).strip()
    if REMOTE.search(key):
        return Geo("remote") if not rest else Geo("hors_idf")
    return Geo("hors_idf") if rest else Geo("inconnu")


def resolve(text: str | None) -> Geo:
    if not text or not text.strip():
        return Geo()
    results = [g for seg in re.split(r"[;|\n]|\s/\s|\bor\b|\bou\b", text) if (g := _segment(seg))]
    for scope in ("idf", "remote", "inconnu", "hors_idf"):
        if match := next((g for g in results if g.scope == scope), None):
            return match
    return Geo()
