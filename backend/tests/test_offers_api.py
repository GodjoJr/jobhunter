OFFER = {
    "title": "Développeur Back-End PHP (H/F)",
    "company": "Acme SAS",
    "description": "<p>Nous recrutons en CDI. 2 jours de télétravail par semaine.</p>",
    "location": "Paris 11e (75011)",
    "url": "https://jobs.example.com/offre/1?utm_source=linkedin",
    "salary": "45-55k€",
}


def add(client, **over):
    return client.post("/api/offers/manual", json={**OFFER, **over})


def test_create_normalizes(client):
    r = add(client)
    assert r.status_code == 201, r.text
    o = r.json()
    assert o["contract"] == "cdi" and o["remote"] == "hybride"
    assert (o["city"], o["postcode"], o["department"]) == ("Paris", "75011", "75")
    assert (o["salary_min"], o["salary_max"], o["salary_period"]) == (45000, 55000, "annuel")
    assert o["title_family"] == "backend" and o["sources"] == ["manuel"]
    assert "<p>" not in o["description"]


def test_explicit_values_override_detection(client):
    o = add(client, contract="freelance", remote="full_remote").json()
    assert (o["contract"], o["remote"]) == ("freelance", "full_remote")


def test_duplicate_rejected(client):
    first = add(client).json()
    same_content = add(client, url=None)
    assert same_content.status_code == 409
    assert same_content.json()["detail"]["offer_id"] == first["id"]
    same_url = add(client, title="Autre titre", url="https://jobs.example.com/offre/1")
    assert same_url.status_code == 409


def test_validation_errors(client):
    assert add(client, title="").status_code == 422
    assert add(client, description="court").status_code == 422
    assert add(client, url="pas-une-url").status_code == 422
    assert add(client, contract="esclavage").status_code == 422


def test_list_filters_and_pagination(client):
    add(client)
    add(
        client,
        title="Dev React",
        company="Beta",
        description="Mission freelance très longue",
        url=None,
        location="Lyon (69)",
        salary=None,
    )
    add(
        client,
        title="Data engineer",
        company="Gamma",
        description="Stage de six mois en data",
        url=None,
        location="Nanterre 92000",
    )

    page = client.get("/api/offers").json()
    assert page["total"] == 3 and len(page["items"]) == 3
    assert client.get("/api/offers?contract=freelance").json()["total"] == 1
    assert client.get("/api/offers?department=69").json()["total"] == 1
    assert client.get("/api/offers?q=développeur").json()["total"] == 1
    assert client.get("/api/offers?q=gamma").json()["total"] == 1
    p2 = client.get("/api/offers?page=2&page_size=2").json()
    assert p2["total"] == 3 and len(p2["items"]) == 1
    salary_first = client.get("/api/offers?sort=salary").json()["items"][0]
    assert salary_first["salary_max"] == 55000


def test_detail_and_404(client):
    o = add(client).json()
    assert client.get(f"/api/offers/{o['id']}").json()["original_url"].startswith("https://")
    assert client.get("/api/offers/00000000-0000-0000-0000-000000000000").status_code == 404
    assert client.get("/api/offers/pas-un-uuid").status_code == 422


def test_archive_hides_from_default_list_and_logs_history(client):
    from sqlalchemy import text

    from jobhunter.core.db import engine

    o = add(client).json()
    r = client.patch(f"/api/offers/{o['id']}", json={"status": "archivee"})
    assert r.status_code == 200 and r.json()["status"] == "archivee"
    assert client.get("/api/offers").json()["total"] == 0
    assert client.get("/api/offers?status=archivee").json()["total"] == 1
    with engine.connect() as conn:
        changes = conn.execute(text("SELECT changes FROM job_offer_history")).scalar_one()
    assert changes == {"status": ["active", "archivee"]}
    assert client.patch(f"/api/offers/{o['id']}", json={"status": "supprimee"}).status_code == 422
