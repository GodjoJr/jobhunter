"""Pré-filtrage déterministe (cahier §5 F05, §12.2) : aucune IA, règles configurables.

Critères stockés dans `search_criteria` (ligne unique) ; valeurs par défaut ci-dessous.
Une offre rejetée reste consultable avec ses motifs ; une offre retenue peut porter des
remarques (« contrat non précisé », « lieu non précisé »…).
"""

import re

from sqlalchemy.orm import Session

from jobhunter.models import JobOffer, SearchCriteria
from jobhunter.pipeline.geo import IDF_DEPARTMENTS, resolve
from jobhunter.pipeline.normalize import fold

TECH = (
    r"backend|back end|frontend|front end|fullstack|full stack|web|mobile|ios|android|php|python|"
    r"java|javascript|typescript|node|nodejs|react|vue|angular|golang|go|ruby|rails|symfony|"
    r"laravel|django|dotnet|net|c#|platform|plateforme|api|software|logiciel|application|"
    r"applicatif|product|produit|developpement|etudes et developpement|integration"
)
DEFAULT_CRITERIA = {
    "contracts": ["cdi"],
    "keep_unknown_contract": True,
    "departments": sorted(IDF_DEPARTMENTS),
    "keep_unknown_location": True,
    "max_commute_minutes": 90,
    "title_include": [
        r"\b(developpeur|developpeuse|developer|programmeur|tech lead|lead dev|software craftsman)\b",
        rf"\b({TECH})\b(\s+\S+){{0,2}}\s+(engineer|ingenieur|developer|developpeur|dev)\b",
        rf"\b(engineer|ingenieur)\s+(\S+\s+){{0,2}}({TECH})\b",
    ],
    "title_exclude": [
        r"\b(stage|stagiaire|intern|internship|alternance|alternant\w*|apprenti\w*|freelance)\b",
        r"\b(sales|commercial|account|marketing|recrut\w*|recruit\w*|talent|designer|support|"
        r"manager|consultant fonctionnel)\b",
    ],
}

CONTRACT_LABELS = {
    "cdd": "CDD",
    "freelance": "freelance",
    "alternance": "alternance",
    "stage": "stage",
    "interim": "intérim",
    "autre": "autre contrat",
}


def fmt_minutes(m: int) -> str:
    return f"{m // 60} h {m % 60:02d}" if m >= 60 else f"{m} min"


def load_criteria(session: Session) -> dict:
    row = session.get(SearchCriteria, 1)
    return {**DEFAULT_CRITERIA, **(row.data if row else {})}


def evaluate(offer: JobOffer, criteria: dict) -> tuple[str, list[str]]:
    if any(s.source_id == "manuel" for s in offer.sources):
        return "retenue", ["ajout manuel"]
    rejects, notes = [], []

    if offer.contract not in criteria["contracts"]:
        if offer.contract == "inconnu" and criteria["keep_unknown_contract"]:
            notes.append("contrat non précisé")
        else:
            rejects.append(f"contrat : {CONTRACT_LABELS.get(offer.contract, offer.contract)}")

    title = fold(offer.title_raw)
    if not any(re.search(p, title) for p in criteria["title_include"]):
        rejects.append("intitulé hors développement")
    elif m := next((m for p in criteria["title_exclude"] if (m := re.search(p, title))), None):
        rejects.append(f"intitulé exclu : « {m.group(0)} »")

    if offer.department:
        if offer.department not in criteria["departments"]:
            rejects.append(f"hors zone (département {offer.department})")
        elif (
            offer.commute_minutes is not None
            and offer.commute_minutes > criteria["max_commute_minutes"]
        ):
            rejects.append(
                f"trajet {fmt_minutes(offer.commute_minutes)} "
                f"(> {fmt_minutes(criteria['max_commute_minutes'])})"
            )
        elif offer.insee_code is None:
            notes.append("trajet inconnu (commune non précisée)")
    else:
        scope = resolve(offer.location_raw).scope
        if scope == "hors_idf":
            rejects.append("hors zone")
        elif scope == "remote":
            notes.append("télétravail, lieu non précisé")
        elif criteria["keep_unknown_location"]:
            notes.append("lieu non précisé")
        else:
            rejects.append("lieu non précisé")

    return ("rejetee", rejects) if rejects else ("retenue", notes)


def apply(offer: JobOffer, criteria: dict) -> None:
    offer.prefilter, offer.prefilter_reasons = evaluate(offer, criteria)


def apply_all(session: Session) -> dict:
    criteria = load_criteria(session)
    stats = {"retenue": 0, "rejetee": 0}
    for offer in session.query(JobOffer).yield_per(200):
        apply(offer, criteria)
        stats[offer.prefilter] += 1
    session.commit()
    return stats
