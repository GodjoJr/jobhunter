from datetime import date

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import select, text

from jobhunter.core.config import settings
from jobhunter.core.db import SessionLocal, engine
from jobhunter.models import JobOffer
from jobhunter.pipeline import commute
from jobhunter.pipeline.ingest import OfferInput, ingest

DESC = "Développement d'une API en Python pour une équipe produit de dix personnes."


@pytest.fixture(autouse=True)
def key(monkeypatch):
    monkeypatch.setattr(settings, "prim_api_key", SecretStr("k"))


def prim(durations: dict, calls: list):
    """durations : {"lon;lat" de destination: secondes | None (pas d'itinéraire) | 429}"""

    def handler(request: httpx.Request):
        assert request.headers["apikey"] == "k"
        p = request.url.params
        calls.append(p["to"])
        value = durations.get(p["to"], 1800)
        if value == 429:
            return httpx.Response(429)
        if value is None:
            return httpx.Response(404, json={"error": {"id": "no_solution"}})
        return httpx.Response(
            200, json={"journeys": [{"duration": value + 300}, {"duration": value}]}
        )

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_departure_next_tuesday():
    assert commute.departure(date(2026, 12, 14)) == "20261215T083000"  # lundi → mardi
    assert commute.departure(date(2026, 12, 15)) == "20261222T083000"  # mardi → mardi suivant


def test_missing_key(monkeypatch):
    monkeypatch.setattr(settings, "prim_api_key", None)
    with pytest.raises(commute.CommuteError, match="PRIM_API_KEY"):
        commute.journey_minutes(httpx.Client(), (0, 0), (1, 1), "x")


def _add(s, sid, location, title="Développeur Python"):
    return ingest(
        s,
        "ats_lever",
        sid,
        OfferInput(
            title=title,
            description=f"{DESC} {sid}",
            company=f"Société {sid}",
            location=location,
            contract="cdi",
        ),
    )[1]


def test_update_caches_and_prefilters(client):
    with engine.begin() as c:
        c.execute(text("TRUNCATE commute_cache"))
    far = "{};{}".format(*commute.centres()["77186"])  # Fontainebleau
    calls: list = []
    with SessionLocal() as s:
        near = _add(s, "a", "Paris 75011")
        far_id = _add(s, "b", "Fontainebleau")
        _add(s, "c", "Paris 75011")  # même arrondissement → un seul appel
        none_id = _add(s, "d", "Massy")
        _add(s, "e", "Île-de-France")  # pas de commune → pas d'appel
        s.commit()
        massy = "{};{}".format(*commute.centres()["91377"])
        stats = commute.update(s, prim({far: 6000, massy: None}, calls))
        assert stats == {"computed": 2, "no_route": 1, "skipped": 0, "offers_updated": 3}
        assert len(calls) == 3
        o = {x.id: x for x in s.scalars(select(JobOffer))}
        assert o[near].commute_minutes == 30 and o[near].prefilter == "retenue"
        assert o[far_id].commute_minutes == 100 and o[far_id].prefilter == "rejetee"
        assert o[far_id].prefilter_reasons == ["trajet 1 h 40 (> 1 h 30)"]
        assert o[none_id].commute_minutes is None
        # second passage : tout est en cache
        calls.clear()
        assert commute.update(s, prim({}, calls))["computed"] == 0 and calls == []


def test_update_stops_on_quota_and_budget(client):
    with engine.begin() as c:
        c.execute(text("TRUNCATE commute_cache"))
    with SessionLocal() as s:
        _add(s, "a", "Paris 75011")
        _add(s, "b", "Nanterre")
        _add(s, "c", "Massy")
        s.commit()
        calls: list = []
        stats = commute.update(s, prim({}, calls), budget=1)
        assert stats["computed"] == 1 and stats["skipped"] == 2
        everything_429 = prim(
            {"{};{}".format(*commute.centres()[c]): 429 for c in commute.centres()}, []
        )
        stats = commute.update(s, everything_429)
        assert stats["computed"] == 0 and "Quota" in stats["error"]


def test_unknown_commune_note():
    from jobhunter.pipeline import ingest as ing
    from jobhunter.pipeline import prefilter

    offer = JobOffer(
        **ing.build_fields(
            ing.OfferInput(
                title="Développeur PHP",
                description="x" * 30,
                location="92 - Hauts-de-Seine",
                contract="cdi",
            )
        )
    )
    offer.sources = []
    assert prefilter.evaluate(offer, prefilter.DEFAULT_CRITERIA) == (
        "retenue",
        ["trajet inconnu (commune non précisée)"],
    )
