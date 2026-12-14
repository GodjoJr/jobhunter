"""Temps de trajet en transports en commun depuis l'origine (Levallois-Perret), API PRIM / Navitia.

Un calcul par commune (ou arrondissement de Paris), mis en cache dans `commute_cache` : quelques
centaines d'appels au total, une seule fois. Départ un mardi à 8 h 30 (heure de pointe).
"""

import math
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from jobhunter.core.config import settings
from jobhunter.models import JobOffer
from jobhunter.pipeline import prefilter
from jobhunter.pipeline.geo import centres

PARIS = ZoneInfo("Europe/Paris")


class CommuteError(Exception):
    pass


class QuotaReached(CommuteError):
    pass


def departure(today: date | None = None) -> str:
    today = today or datetime.now(PARIS).date()
    days = (1 - today.weekday()) % 7 or 7  # prochain mardi
    return (today + timedelta(days=days)).strftime("%Y%m%dT083000")


def journey_minutes(client: httpx.Client, origin: tuple, dest: tuple, when: str) -> int | None:
    key = settings.prim_api_key
    if not key:
        raise CommuteError("Clé PRIM absente : renseigner PRIM_API_KEY dans .env")
    r = client.get(
        settings.prim_journeys_url,
        params={
            "from": f"{origin[0]};{origin[1]}",
            "to": f"{dest[0]};{dest[1]}",
            "datetime": when,
            "datetime_represents": "departure",
            "count": 3,
        },
        headers={"apikey": key.get_secret_value()},
    )
    if r.status_code == 429:
        raise QuotaReached("Quota PRIM du jour atteint")
    if r.status_code in (401, 403):
        raise CommuteError(f"Clé PRIM refusée (HTTP {r.status_code})")
    if r.status_code == 404:  # Navitia : aucun itinéraire (no_solution)
        return None
    if r.status_code != 200:
        raise CommuteError(f"PRIM : HTTP {r.status_code}")
    durations = [
        j["duration"] for j in r.json().get("journeys", []) if j.get("duration") is not None
    ]
    return math.ceil(min(durations) / 60) if durations else None


def missing_codes(session: Session) -> list[str]:
    rows = session.execute(
        text("""
        SELECT DISTINCT o.insee_code FROM job_offer o
        LEFT JOIN commute_cache c ON c.insee_code = o.insee_code
        WHERE o.insee_code IS NOT NULL AND c.insee_code IS NULL AND o.status = 'active'
        ORDER BY 1
    """)
    ).scalars()
    return list(rows)


def update(session: Session, client: httpx.Client, budget: int | None = None) -> dict:
    """Calcule les trajets manquants, reporte les minutes sur les offres, refait le tri."""
    budget = settings.commute_daily_budget if budget is None else budget
    all_centres = centres()
    origin = all_centres[settings.commute_origin_insee]
    when = departure()
    stats = {"computed": 0, "no_route": 0, "skipped": 0}
    error = None
    for code in missing_codes(session):
        if stats["computed"] + stats["no_route"] >= budget:
            stats["skipped"] += 1
            continue
        dest = all_centres.get(code)
        if not dest:
            stats["skipped"] += 1
            continue
        try:
            minutes = (
                0
                if code == settings.commute_origin_insee
                else journey_minutes(client, origin, dest, when)
            )
        except CommuteError as exc:
            error = str(exc)
            break
        session.execute(
            text(
                "INSERT INTO commute_cache (insee_code, minutes, computed_at) VALUES (:c, :m, :t) "
                "ON CONFLICT (insee_code) DO UPDATE SET minutes = :m, computed_at = :t"
            ),
            {"c": code, "m": minutes, "t": datetime.now(UTC)},
        )
        stats["computed" if minutes is not None else "no_route"] += 1
        session.commit()

    changed = (
        session.execute(
            text("""
        UPDATE job_offer o SET commute_minutes = c.minutes
        FROM commute_cache c
        WHERE c.insee_code = o.insee_code AND o.commute_minutes IS DISTINCT FROM c.minutes
        RETURNING o.id
    """)
        )
        .scalars()
        .all()
    )
    criteria = prefilter.load_criteria(session)
    for offer in session.scalars(select(JobOffer).where(JobOffer.id.in_(changed))):
        prefilter.apply(offer, criteria)
    session.commit()
    stats["offers_updated"] = len(changed)
    if error:
        stats["error"] = error
    return stats
