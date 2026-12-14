import pytest

from jobhunter.pipeline import normalize as n


def test_fold():
    assert n.fold("  Développeur   ÉLITE ") == "developpeur elite"


def test_clean_description():
    raw = "<p>Bonjour&nbsp;&amp; bienvenue</p><ul><li>PHP</li><li>SQL</li></ul><script>x</script>"
    out = n.clean_description(raw)
    assert "Bonjour & bienvenue" in out and "- PHP" in out and "<" not in out


@pytest.mark.parametrize(
    "title, expected",
    [
        ("Développeur Back-End PHP (H/F)", "developpeur back-end php"),
        ("Dev Fullstack F/H - CDI", "dev fullstack cdi"),
    ],
)
def test_normalize_title(title, expected):
    assert n.normalize_title(title) == expected


@pytest.mark.parametrize(
    "title, family",
    [
        ("developpeur fullstack react", "fullstack"),
        ("developpeur back-end php", "backend"),
        ("ingenieur devops", "devops"),
        ("comptable", None),
    ],
)
def test_title_family(title, family):
    assert n.title_family(title) == family


def test_normalize_company():
    assert n.normalize_company("Acme SAS") == "acme"
    assert n.normalize_company("  ") is None
    assert n.normalize_company(None) is None


@pytest.mark.parametrize(
    "raw, city, cp, dept",
    [
        ("Paris 11e (75011)", "Paris", "75011", "75"),
        ("92 - Nanterre", "Nanterre", None, "92"),
        ("Lyon (69)", "Lyon", None, "69"),
        ("Ajaccio 20000", "Ajaccio", "20000", "2A"),
        ("Saint-Denis 97400", "Saint Denis", "97400", "974"),
        ("Montreuil", "Montreuil", None, None),
        (None, None, None, None),
    ],
)
def test_parse_location(raw, city, cp, dept):
    loc = n.parse_location(raw)
    assert (loc.city, loc.postcode, loc.department) == (city, cp, dept)


@pytest.mark.parametrize(
    "text, contract",
    [
        ("Poste en CDI à Paris", "cdi"),
        ("Contrat à durée déterminée de 6 mois", "cdd"),
        ("Mission freelance, TJM 500", "freelance"),
        ("Alternance 2 ans", "alternance"),
        ("Rien de précis", "inconnu"),
    ],
)
def test_detect_contract(text, contract):
    assert n.detect_contract(text) == contract


@pytest.mark.parametrize(
    "text, remote",
    [
        ("Poste 100% télétravail", "full_remote"),
        ("Full remote possible", "full_remote"),
        ("2 jours de télétravail par semaine", "hybride"),
        ("Poste en présentiel", "sur_site"),
        ("Bureaux à Paris", "inconnu"),
    ],
)
def test_detect_remote(text, remote):
    assert n.detect_remote(text) == remote


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("45-55k€", (45000, 55000, "annuel")),
        ("45 000 € - 55 000 € brut/an", (45000, 55000, "annuel")),
        ("3 500 €/mois", (3500, 3500, "mensuel")),
        ("TJM 500 €", (500, 500, "journalier")),
        ("selon profil", (None, None, None)),
        (None, (None, None, None)),
    ],
)
def test_parse_salary(raw, expected):
    s = n.parse_salary(raw)
    assert (s.min, s.max, s.period) == expected


def test_canonical_url():
    a = n.canonical_url("http://www.Example.com/jobs/12/?utm_source=x&b=2&a=1#top")
    assert a == "https://example.com/jobs/12?a=1&b=2"
    assert n.canonical_url("javascript:alert(1)") is None
    assert n.canonical_url("") is None


def test_content_hash_stable():
    h1 = n.content_hash("Dev PHP (H/F)", "Acme SAS", "Texte  de l'offre")
    h2 = n.content_hash("dev php", "ACME", "texte de l'offre")
    assert h1 == h2 and len(h1) == 64
