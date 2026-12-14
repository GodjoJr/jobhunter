import json
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select, text

from jobhunter.connectors import france_travail as ft
from jobhunter.connectors.base import ConnectorError, RawOffer
from jobhunter.core.db import SessionLocal, engine
from jobhunter.models import CollectionError, JobOffer, JobOfferHistory, Source
from jobhunter.pipeline.collect import collect
from jobhunter.pipeline.ingest import OfferInput, ingest

FIXTURE = json.loads((Path(__file__).parent / "fixtures/france_travail_search.json").read_text())
DESC = (
    "Nous recherchons un développeur PHP Symfony pour rejoindre notre équipe produit. "
    "Vous travaillerez sur notre API, nos outils internes et la qualité du code."
)
WHEN = datetime(2026, 12, 10, tzinfo=UTC)


def offer(**over):
    base = dict(
        title="Développeur PHP Symfony",
        description=DESC,
        company="Exemple Logiciel",
        location="Paris 75011",
        published_at=WHEN,
    )
    return OfferInput(**{**base, **over})


def test_ingest_outcomes(client):
    with SessionLocal() as s:
        assert ingest(s, "france_travail", "A", offer())[0] == "created"
        assert ingest(s, "france_travail", "A", offer())[0] == "unchanged"
        assert ingest(s, "france_travail", "A", offer(salary="50k€"))[0] == "updated"
        s.commit()  # sources vues dans des transactions distinctes (comme deux collectes)
        # même contenu depuis une autre source → rattaché à la même offre
        outcome, oid = ingest(s, "ats_lever", "L1", offer(salary="50k€"))
        assert outcome == "merged"
        # la source rattachée ne réécrit pas l'offre (pas d'aller-retour entre sources)
        assert (
            ingest(s, "ats_lever", "L1", offer(salary="50k€", location="Paris"))[0] == "unchanged"
        )
        # titre légèrement différent, description quasi identique → groupé
        outcome, gid = ingest(
            s,
            "ats_greenhouse",
            "G1",
            offer(title="Développeur PHP / Symfony (H/F)", description=DESC + " CDI."),
        )
        assert outcome == "grouped"
        # autre entreprise → nouvelle offre indépendante
        assert ingest(s, "ats_ashby", "X1", offer(company="Autre Société"))[0] == "created"
        # même entreprise mais description différente → pas de regroupement
        assert (
            ingest(
                s,
                "ats_ashby",
                "X2",
                offer(
                    description="Poste de développeur PHP pour un "
                    "projet de paiement en temps réel, équipe de six personnes."
                ),
            )[0]
            == "created"
        )
        s.commit()
        a = s.get(JobOffer, oid)
        g = s.get(JobOffer, gid)
        assert a.dedup_group_id and a.dedup_group_id == g.dedup_group_id
        assert {x.source_id for x in a.sources} == {"france_travail", "ats_lever"}
        hist = s.scalars(select(JobOfferHistory)).one()
        assert hist.changes["salary_min"] == [None, 50000]


def test_list_shows_master_with_duplicate_count_and_split_merge(client):
    with SessionLocal() as s:
        _, master = ingest(s, "france_travail", "A", offer())
        _, dup = ingest(
            s,
            "ats_greenhouse",
            "G1",
            offer(title="Développeur PHP/Symfony H/F", description=DESC + " Ok."),
        )
        s.commit()
    items = client.get("/api/offers").json()["items"]
    assert [i["id"] for i in items] == [str(master)] and items[0]["duplicate_count"] == 1
    detail = client.get(f"/api/offers/{master}").json()
    assert [d["id"] for d in detail["duplicates"]] == [str(dup)]
    group = detail["dedup_group_id"]

    assert (
        client.post(f"/api/dedup-groups/{group}/split", json={"offer_id": str(dup)}).status_code
        == 204
    )
    assert client.get("/api/offers").json()["total"] == 2
    assert client.get(f"/api/offers/{master}").json()["dedup_group_id"] is None

    r = client.post("/api/dedup-groups/merge", json={"offer_ids": [str(dup), str(master)]})
    assert r.status_code == 200
    items = client.get("/api/offers").json()["items"]
    assert [i["id"] for i in items] == [str(dup)] and items[0]["duplicate_count"] == 1
    bad = client.post(
        "/api/dedup-groups/merge",
        json={"offer_ids": [str(dup), "00000000-0000-0000-0000-000000000000"]},
    )
    assert bad.status_code == 404


class FakeConnector:
    id = "france_travail"

    def __init__(self, payloads, fail=False):
        self.payloads, self.fail, self.truncated, self.since = payloads, fail, [], "unset"

    def fetch(self, since):
        self.since = since
        if self.fail:
            raise ConnectorError("Authentification France Travail refusée (HTTP 401)")
        for p in self.payloads:
            yield RawOffer(p["id"], p, ft.to_offer_input(p))


def test_collect_run_history(client):
    with engine.begin() as c:
        c.execute(text("TRUNCATE pipeline_run CASCADE; UPDATE source SET last_success_at = NULL"))
    fake = FakeConnector(FIXTURE["resultats"])
    with SessionLocal() as s:
        run = collect(s, lambda cfg: fake, "france_travail")
        assert run.state == "success" and run.stats == {"fetched": 3, "created": 3}
        assert fake.since is None
        run2 = collect(s, lambda cfg: fake, "france_travail")
        assert run2.stats == {"fetched": 3, "unchanged": 3}
        assert fake.since is not None  # collecte incrémentale
        failed = collect(s, lambda cfg: FakeConnector([], fail=True), "france_travail")
        assert failed.state == "failed" and "401" in failed.error
        assert s.scalars(select(CollectionError)).one().run_id == failed.id
        assert s.get(Source, "france_travail").last_success_at is not None

    runs = client.get("/api/runs").json()
    assert [r["state"] for r in runs] == ["failed", "success", "success"]
    assert runs[0]["errors"] == ["Authentification France Travail refusée (HTTP 401)"]


def test_collect_bad_offer_does_not_stop_run(client):
    bad = {**FIXTURE["resultats"][0], "id": "BAD", "intitule": None}
    with SessionLocal() as s:
        run = collect(
            s, lambda cfg: FakeConnector([bad, FIXTURE["resultats"][1]]), "france_travail"
        )
    assert run.state == "partial" and run.stats["created"] == 1 and run.stats["errors"] == 1


def test_cli_without_credentials(client, monkeypatch, capsys):
    from jobhunter import cli
    from jobhunter.core.config import settings

    monkeypatch.setattr(settings, "france_travail_client_id", None)
    assert cli.main(["collect", "france-travail"]) == 1
    assert "FRANCE_TRAVAIL_CLIENT_ID" in capsys.readouterr().err
