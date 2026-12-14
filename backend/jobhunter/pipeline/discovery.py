"""Découverte des job boards ATS d'une entreprise (cahier §12, Q-D).

Pour chaque entreprise (liste de départ, offres collectées, ajout manuel), on teste quelques
identifiants plausibles sur chaque ATS ; les boards qui répondent sont suivis. Les sondages sont
mémorisés (`ats_probe`) et ne sont refaits qu'après RETRY_DAYS.
"""

import re
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from jobhunter.connectors.ats import ATS, board_exists
from jobhunter.models import AtsCompany, AtsProbe, JobOffer
from jobhunter.pipeline.geo import IDF_DEPARTMENTS
from jobhunter.pipeline.normalize import fold, normalize_company

RETRY_DAYS = 90
SEED_FILE = Path(__file__).parent.parent / "data/ats_seed.txt"


def slug_candidates(name: str) -> list[str]:
    base = normalize_company(name) or fold(name)
    words = re.findall(r"[a-z0-9]+", base)
    if not words:
        return []
    out = ["".join(words), "-".join(words)]
    if len(words) > 1:
        out.append(words[0])
    return list(dict.fromkeys(s for s in out if len(s) >= 3))


def probe(
    session: Session,
    client: httpx.Client,
    name: str,
    origin: str = "decouverte",
    pause: float = 0.3,
    force: bool = False,
) -> list[AtsCompany]:
    key = normalize_company(name)
    if not key:
        return []
    known = session.get(AtsProbe, key)
    if known and not force and known.probed_at > datetime.now(UTC) - timedelta(days=RETRY_DAYS):
        return []
    found = []
    for ats in ATS:
        for slug in slug_candidates(name):
            exists = session.scalar(
                select(AtsCompany).where(AtsCompany.ats == ats, AtsCompany.board_slug == slug)
            )
            if exists:
                found.append(exists)
                break
            try:
                ok = board_exists(client, ats, slug)
            except httpx.HTTPError:
                ok = False
            if pause:
                time.sleep(pause)
            if ok:
                company = AtsCompany(
                    company_normalized=key,
                    company_name=name.strip(),
                    ats=ats,
                    board_slug=slug,
                    origin=origin,
                )
                session.add(company)
                found.append(company)
                break
    if known:
        known.probed_at, known.found = datetime.now(UTC), bool(found)
    else:
        session.add(AtsProbe(company_normalized=key, company_name=name.strip(), found=bool(found)))
    session.commit()
    return found


def seed_names() -> list[str]:
    lines = SEED_FILE.read_text(encoding="utf-8").splitlines()
    return [x.strip() for x in lines if x.strip() and not x.startswith("#")]


def companies_from_offers(session: Session) -> list[str]:
    rows = session.execute(
        select(JobOffer.company_raw)
        .where(JobOffer.company_raw.isnot(None), JobOffer.department.in_(IDF_DEPARTMENTS))
        .distinct()
    ).scalars()
    return list(rows)


def discover(
    session: Session, client: httpx.Client, names: list[str], origin: str, pause: float = 0.3
) -> dict:
    stats = {"probed": 0, "boards": 0}
    for name in names:
        before = session.get(AtsProbe, normalize_company(name) or "")
        if before and before.probed_at > datetime.now(UTC) - timedelta(days=RETRY_DAYS):
            continue
        stats["probed"] += 1
        stats["boards"] += len(probe(session, client, name, origin, pause))
    return stats
