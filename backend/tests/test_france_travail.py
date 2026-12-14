import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from pydantic import SecretStr

from jobhunter.connectors import france_travail as ft
from jobhunter.connectors.base import ConnectorError
from jobhunter.core.config import settings
from jobhunter.pipeline.ingest import build_fields

FIXTURE = json.loads((Path(__file__).parent / "fixtures/france_travail_search.json").read_text())


@pytest.fixture(autouse=True)
def creds(monkeypatch):
    monkeypatch.setattr(settings, "france_travail_client_id", SecretStr("id"), raising=False)
    monkeypatch.setattr(
        settings, "france_travail_client_secret", SecretStr("secret"), raising=False
    )


def make(handler, **config):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return ft.FranceTravailConnector(client=client, config=config, pause=0)


def token(request):
    return httpx.Response(200, json={"access_token": "tok", "expires_in": 1499})


def test_mapping():
    a, b, c = (ft.to_offer_input(p) for p in FIXTURE["resultats"])
    fa = build_fields(a)
    assert (fa["city"], fa["postcode"], fa["department"]) == ("Paris", "75011", "75")
    assert (fa["salary_min"], fa["salary_max"], fa["salary_period"]) == (45000, 55000, "annuel")
    assert (
        fa["contract"] == "cdi"
        and fa["remote"] == "hybride"
        and fa["skills_extracted"] == ["PHP", "Symfony"]
    )
    assert fa["published_at"] == datetime(2026, 12, 10, 9, 15, tzinfo=UTC)
    fb = build_fields(b)
    assert fb["apply_url_canonical"] == "https://jobs.exemple-partenaire.fr/offre/987"
    assert fb["original_url"].endswith("200TEST2")
    assert (fb["salary_min"], fb["salary_max"], fb["salary_period"]) == (3500, 3500, "mensuel")
    assert fb["company_normalized"] == "demo conseil" and fb["city"] == "Nanterre"
    assert build_fields(c)["contract"] == "alternance"


def test_published_since():
    now = datetime.now(UTC)
    assert ft.published_since_days(None) == 31
    assert ft.published_since_days(now - timedelta(hours=5)) == 1
    assert ft.published_since_days(now - timedelta(days=5)) == 7
    assert ft.published_since_days(now - timedelta(days=90)) == 31


def test_missing_credentials(monkeypatch):
    monkeypatch.setattr(settings, "france_travail_client_id", None)
    with pytest.raises(ConnectorError, match="FRANCE_TRAVAIL_CLIENT_ID"):
        ft.FranceTravailConnector()


def test_fetch_params_pagination_and_dedup():
    calls = []
    page = [{**FIXTURE["resultats"][0], "id": f"P{i}"} for i in range(150)]

    def handler(request: httpx.Request):
        if "access_token" in str(request.url):
            assert b"client_credentials" in request.content
            return token(request)
        assert request.headers["Authorization"] == "Bearer tok"
        q = dict(request.url.params)
        calls.append(q)
        if q["range"] == "0-149":
            return httpx.Response(
                206, json={"resultats": page}, headers={"Content-Range": "offres 0-149/151"}
            )
        return httpx.Response(
            206,
            json={"resultats": [FIXTURE["resultats"][1], page[0]]},
            headers={"Content-Range": "offres 150-151/151"},
        )

    offers = list(make(handler, departements=["75", "92"]).fetch(None))
    assert len(offers) == 151  # P0 vu deux fois → une seule fois
    assert calls[0]["typeContrat"] == "CDI" and calls[0]["codeROME"] == "M1805"
    assert calls[0]["departement"] == "75,92" and calls[0]["publieeDepuis"] == "31"
    assert [c["range"] for c in calls] == ["0-149", "150-299"]


def test_department_batches_and_no_content():
    seen = []

    def handler(request):
        if "access_token" in str(request.url):
            return token(request)
        seen.append(request.url.params["departement"])
        return httpx.Response(204)

    assert list(make(handler).fetch(None)) == []
    assert seen == ["75,77,78,91,92", "93,94,95"]


def test_retry_on_429_and_token_refresh_on_401():
    state = {"search": 0, "tokens": 0}

    def handler(request):
        if "access_token" in str(request.url):
            state["tokens"] += 1
            return token(request)
        state["search"] += 1
        if state["search"] == 1:
            return httpx.Response(401)
        if state["search"] == 2:
            return httpx.Response(429, headers={"Retry-After": "0"})
        return httpx.Response(200, json=FIXTURE)

    assert len(list(make(handler, departements=["75"]).fetch(None))) == 3
    assert state["tokens"] == 2


def test_auth_refused():
    def handler(request):
        return httpx.Response(401, json={"error": "invalid_client"})

    with pytest.raises(ConnectorError, match="Authentification"):
        list(make(handler).fetch(None))


def test_truncated_search_is_reported():
    page = [{**FIXTURE["resultats"][0], "id": f"T{i}"} for i in range(150)]
    counter = iter(range(10_000))

    def handler(request):
        if "access_token" in str(request.url):
            return token(request)
        return httpx.Response(
            206,
            json={"resultats": [{**p, "id": f"{p['id']}-{next(counter)}"} for p in page]},
            headers={"Content-Range": "offres 0-149/5000"},
        )

    conn = make(handler, departements=["75"])
    assert len(list(conn.fetch(None))) == 150 * 7
    assert conn.truncated == ["75"]
