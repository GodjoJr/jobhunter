import httpx
import pytest
from sqlalchemy import select, text

from jobhunter.connectors.ats import AtsConnector, map_ashby, map_greenhouse, map_lever
from jobhunter.core.db import SessionLocal, engine
from jobhunter.models import AtsCompany, AtsProbe, JobOffer
from jobhunter.pipeline import discovery
from jobhunter.pipeline.collect import collect
from jobhunter.pipeline.ingest import build_fields
from tests.fixtures.ats import ASHBY, GREENHOUSE, LEVER


def transport(boards: dict):
    """boards : {(host_fragment, slug): payload | status}"""

    def handler(request: httpx.Request):
        for (host, slug), payload in boards.items():
            if host in request.url.host and request.url.path.rstrip("/").endswith(
                f"/{slug}" if host != "greenhouse" else f"/{slug}/jobs"
            ):
                return (
                    httpx.Response(payload, json={})
                    if isinstance(payload, int)
                    else httpx.Response(200, json=payload)
                )
        return httpx.Response(404, json={"error": "not found"})

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_map_greenhouse():
    f = build_fields(map_greenhouse(GREENHOUSE["jobs"][0], "Exemple"))
    assert f["contract"] == "cdi" and (f["city"], f["department"]) == ("Paris", "75")
    assert "<" not in f["description"] and "- Django" in f["description"]
    assert f["company_raw"] == "Exemple"


def test_map_lever():
    f = build_fields(map_lever(LEVER[0], "Demo"))
    assert (f["contract"], f["remote"]) == ("cdi", "hybride")
    assert (f["city"], f["department"]) == ("Levallois-Perret", "92")
    assert (f["salary_min"], f["salary_max"], f["salary_period"]) == (50000, 60000, "annuel")
    assert "3 ans" in f["description"] and f["apply_url"].endswith("/apply")
    assert build_fields(map_lever(LEVER[1], "Demo"))["contract"] == "stage"


def test_map_ashby():
    f = build_fields(map_ashby(ASHBY["jobs"][0], "Demo"))
    assert (f["contract"], f["remote"], f["department"]) == ("cdi", "sur_site", "75")
    assert (f["salary_min"], f["salary_max"]) == (55000, 70000)
    g = build_fields(map_ashby(ASHBY["jobs"][1], "Demo"))
    assert (g["contract"], g["department"]) == ("freelance", None)


def test_connector_filters_zone_and_hidden_and_reports_errors():
    client = transport(
        {("greenhouse", "ex"): GREENHOUSE, ("ashby", "demo"): ASHBY, ("greenhouse", "down"): 503}
    )
    gh = AtsConnector(
        "greenhouse", [("ex", "Exemple"), ("down", "Down"), ("absent", "Absent")], client, pause=0
    )
    ids = [r.source_offer_id for r in gh.fetch(None)]
    assert ids == ["ex:101", "ex:103"] and gh.out_of_zone == 1
    assert gh.boards_ok == ["ex"] and {s for s, _ in gh.board_errors} == {"down", "absent"}
    ashby = AtsConnector("ashby", [("demo", "Demo")], client, pause=0)
    assert [r.source_offer_id for r in ashby.fetch(None)] == ["demo:u-1", "demo:u-2"]


def test_slug_candidates():
    assert discovery.slug_candidates("Back Market SAS") == ["backmarket", "back-market", "back"]
    assert discovery.slug_candidates("Qonto") == ["qonto"]
    assert discovery.slug_candidates("!!") == []


def test_probe_and_cache(client):
    with engine.begin() as c:
        c.execute(text("TRUNCATE ats_company, ats_probe"))
    http = transport({("lever", "demo-co"): LEVER})
    with SessionLocal() as s:
        found = discovery.probe(s, http, "Demo Co", origin="liste_depart", pause=0)
        assert [(c.ats, c.board_slug) for c in found] == [("lever", "demo-co")]
        assert discovery.probe(s, http, "Demo Co", pause=0) == []  # sondage mémorisé
        assert discovery.probe(s, http, "Inconnue", pause=0) == []
        assert s.get(AtsProbe, "inconnue").found is False
        stats = discovery.discover(s, http, ["Demo Co", "Inconnue", "Autre"], "decouverte", pause=0)
        assert stats == {"probed": 1, "boards": 0}


def test_collect_ats_prefilter_and_expire(client):
    with engine.begin() as c:
        c.execute(text("TRUNCATE ats_company, ats_probe"))
    payload = {"jobs": list(GREENHOUSE["jobs"])}
    http = transport({("greenhouse", "ex"): payload})
    make = lambda cfg: AtsConnector("greenhouse", [("ex", "Exemple")], http, pause=0)  # noqa: E731
    with SessionLocal() as s:
        run = collect(s, make, "ats_greenhouse")
        assert run.stats == {"fetched": 2, "created": 2, "out_of_zone": 1, "expired": 0}
        offers = {o.title_raw: o for o in s.scalars(select(JobOffer))}
        assert offers["Senior Backend Engineer (Python)"].prefilter == "retenue"
        assert offers["Software Engineer"].prefilter == "retenue"
        assert offers["Software Engineer"].prefilter_reasons == ["contrat non précisé"]

        payload["jobs"] = [GREENHOUSE["jobs"][0]]  # l'offre 103 est retirée du board
        run = collect(s, make, "ats_greenhouse")
        assert run.stats["expired"] == 1
        s.expire_all()
        assert (
            s.scalar(select(JobOffer.status).where(JobOffer.title_raw == "Software Engineer"))
            == "expiree"
        )


@pytest.mark.parametrize(
    "title, contract, location, state, reason",
    [
        ("Développeur PHP Symfony", "cdi", "Paris 75011", "retenue", []),
        ("Software Engineer", "inconnu", "Paris", "retenue", ["contrat non précisé"]),
        ("Ingénieur logiciel embarqué", "cdi", "Massy", "retenue", []),
        (
            "Backend Engineer",
            "cdi",
            "Remote - France",
            "retenue",
            ["télétravail, lieu non précisé"],
        ),
        ("Développeur web", "cdd", "Paris", "rejetee", ["contrat : CDD"]),
        ("Data Analyst", "cdi", "Paris", "rejetee", ["intitulé hors développement"]),
        ("Engineering Manager", "cdi", "Paris", "rejetee", ["intitulé hors développement"]),
        ("Sales Engineer", "cdi", "Paris", "rejetee", ["intitulé hors développement"]),
        (
            "Développeur React - Stage",
            "stage",
            "Paris",
            "rejetee",
            ["contrat : stage", "intitulé exclu : « stage »"],
        ),
        ("Développeur Java", "cdi", "Lyon 69003", "rejetee", ["hors zone (département 69)"]),
    ],
)
def test_prefilter_rules(title, contract, location, state, reason):
    from jobhunter.pipeline import ingest as ing
    from jobhunter.pipeline import prefilter

    offer = JobOffer(
        **ing.build_fields(
            ing.OfferInput(
                title=title,
                description="Description du poste.",
                location=location,
                contract=contract,
            )
        )
    )
    offer.sources = []
    assert prefilter.evaluate(offer, prefilter.DEFAULT_CRITERIA) == (state, reason)


def test_companies_api(client, monkeypatch):
    with engine.begin() as c:
        c.execute(text("TRUNCATE ats_company, ats_probe"))
    from jobhunter.api import companies

    monkeypatch.setattr(companies, "make_client", lambda: transport({("ashby", "demo"): ASHBY}))
    r = client.post("/api/ats-companies", json={"name": "Demo"})
    assert r.status_code == 201 and r.json()[0]["board_slug"] == "demo"
    assert client.post("/api/ats-companies", json={"name": "Introuvable"}).status_code == 404
    cid = client.get("/api/ats-companies").json()[0]["id"]
    assert (
        client.patch(f"/api/ats-companies/{cid}", json={"enabled": False}).json()["enabled"]
        is False
    )
    with SessionLocal() as s:
        assert s.scalar(select(AtsCompany.origin)) == "manuel"
