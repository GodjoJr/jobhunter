"""Normalisation des offres : fonctions pures, sans accès réseau ni base."""

import hashlib
import html
import re
import unicodedata
from dataclasses import dataclass
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


def fold(text: str) -> str:
    """Minuscules, sans accents, espaces compactés."""
    t = unicodedata.normalize("NFKD", text)
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    return re.sub(r"\s+", " ", t).strip()


def clean_description(text: str) -> str:
    """Retire le HTML, décode les entités, garde les sauts de paragraphe."""
    t = re.sub(r"(?i)<\s*(br|/p|/li|/h\d|/div)\s*/?>", "\n", text)
    t = re.sub(r"(?i)<\s*li[^>]*>", "\n- ", t)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t)).replace("\xa0", " ")
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r" *\n *", "\n", t)
    return re.sub(r"\n{3,}", "\n\n", t).strip()


_TITLE_NOISE = re.compile(r"\(?\b(h\s*/\s*f|f\s*/\s*h|m\s*/\s*f|f\s*/\s*m|h\s*/\s*f\s*/\s*x)\b\)?")


def normalize_title(title: str) -> str:
    t = _TITLE_NOISE.sub(" ", fold(title))
    t = re.sub(r"[^\w+#./ -]", " ", t)
    t = re.sub(r"(^|\s)-+(?=\s|$)", " ", t)
    return re.sub(r"\s+", " ", t).strip(" -")


_FAMILIES = [
    ("fullstack", r"full[\s-]?stack"),
    ("frontend", r"front[\s-]?end|\bfront\b|react|angular|vue"),
    ("backend", r"back[\s-]?end|\bback\b|\bapi\b|php|symfony|java\b|python|golang|\bgo\b|node"),
    ("devops", r"devops|sre\b|cloud|infra|platform"),
    ("data", r"\bdata\b|machine learning|\bml\b|\bia\b|\bai\b"),
    ("mobile", r"mobile|ios|android|flutter"),
    ("lead", r"\blead\b|tech lead|cto|engineering manager|architecte"),
]


def title_family(title_norm: str) -> str | None:
    for family, pattern in _FAMILIES:
        if re.search(pattern, title_norm):
            return family
    return None


_LEGAL = r"\b(sas|sasu|sa|sarl|eurl|sci|scop|gmbh|ltd|inc|llc|group|groupe)\b\.?"


def normalize_company(name: str | None) -> str | None:
    if not name or not name.strip():
        return None
    t = re.sub(_LEGAL, " ", fold(name))
    t = re.sub(r"[^\w& -]", " ", t)
    return re.sub(r"\s+", " ", t).strip() or None


@dataclass
class Location:
    city: str | None = None
    postcode: str | None = None
    department: str | None = None


def parse_location(raw: str | None) -> Location:
    """« Paris 11e (75011) », « 92 - Nanterre », « Lyon (69) », « Montreuil »."""
    if not raw or not raw.strip():
        return Location()
    s = raw.strip()
    loc = Location()
    if m := re.search(r"\b(\d{5})\b", s):
        loc.postcode = m.group(1)
        loc.department = dept_from_postcode(loc.postcode)
        s = s.replace(m.group(1), " ")
    elif m := re.search(r"(?:^|\(|\s)(2[AB]|\d{2,3})(?:\)|\s*-|$)", s, re.I):
        loc.department = m.group(1).upper()
        s = s[: m.start(1)] + " " + s[m.end(1) :]
    city = re.sub(r"[()\-,]", " ", s)
    city = re.sub(r"\b\d+\s*(e|er|eme|ème)\b|\barrondissement\b", " ", city, flags=re.I)
    city = re.sub(r"\s+", " ", city).strip()
    loc.city = city.title() if city else None
    return loc


def dept_from_postcode(cp: str) -> str:
    if cp.startswith("97"):
        return cp[:3]
    if cp.startswith("20"):
        return "2A" if int(cp) < 20200 else "2B"
    return cp[:2]


_CONTRACTS = [
    ("alternance", r"alternance|apprentissage|apprenti|contrat pro|apprentice|work[- ]study"),
    ("stage", r"\bstage\b|\bstagiaire\b|\bintern(ship)?\b"),
    ("freelance", r"freelance|free-lance|independant|portage|\btjm\b|\bcontractor\b"),
    ("interim", r"interim"),
    ("cdd", r"\bcdd\b|duree determinee|fixed[- ]term|temporary contract"),
    ("cdi", r"\bcdi\b|duree indeterminee|\bpermanent\b"),
]


def detect_contract(text: str) -> str:
    t = fold(text)
    for contract, pattern in _CONTRACTS:
        if re.search(pattern, t):
            return contract
    return "inconnu"


def detect_remote(text: str) -> str:
    t = fold(text)
    if re.search(
        r"full[\s-]?remote|fully remote|remote[- ]first|100\s*% (en )?(teletravail|remote)|teletravail (complet|total)",
        t,
    ):
        return "full_remote"
    if re.search(r"hybride|\bremote\b|teletravail|\d\s*jours? (de )?(teletravail|remote)", t):
        return "hybride"
    if re.search(r"sur site|presentiel|pas de teletravail", t):
        return "sur_site"
    return "inconnu"


@dataclass
class Salary:
    min: int | None = None
    max: int | None = None
    period: str | None = None


def parse_salary(raw: str | None) -> Salary:
    """« 45-55k€ », « 45 000 € - 55 000 € brut/an », « 3 500 €/mois », « TJM 500 € »."""
    if not raw:
        return Salary()
    t = fold(raw).replace(" ", " ")
    t = re.sub(r"sur \d+(?:[.,]\d+)? mois", " ", t)
    t = re.sub(r"(\d)[ .](\d{3})\b", r"\1\2", t)
    nums = [float(n.replace(",", ".")) for n in re.findall(r"\d+(?:[.,]\d+)?", t)]
    if re.search(r"\d\s*k", t):
        nums = [n * 1000 if n < 1000 else n for n in nums]
    if not nums:
        return Salary()
    if re.search(r"heure|/h\b|horaire", t):
        period = "horaire"
    elif re.search(r"jour|tjm|/j\b", t):
        period = "journalier"
    elif re.search(r"mois|mensuel", t):
        period = "mensuel"
    else:
        period = "annuel"
    lo, hi = int(min(nums[:2])), int(max(nums[:2]))
    return Salary(lo, hi, period)


_TRACKING = re.compile(r"^(utm_|gclid|fbclid|mc_|ref$|source$|trk)", re.I)


def canonical_url(url: str | None) -> str | None:
    if not url or not url.strip():
        return None
    p = urlsplit(url.strip())
    if p.scheme not in ("http", "https") or not p.netloc:
        return None
    query = urlencode(sorted((k, v) for k, v in parse_qsl(p.query) if not _TRACKING.match(k)))
    host = p.netloc.lower().removeprefix("www.")
    return urlunsplit(("https", host, p.path.rstrip("/") or "/", query, ""))


def content_hash(title: str, company: str | None, description: str) -> str:
    key = "\n".join([normalize_title(title), normalize_company(company) or "", fold(description)])
    return hashlib.sha256(key.encode()).hexdigest()


def shingles(text: str, k: int = 5) -> set[str]:
    words = re.findall(r"\w+", fold(text))
    if len(words) < k:
        return {" ".join(words)} if words else set()
    return {" ".join(words[i : i + k]) for i in range(len(words) - k + 1)}


def jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0
