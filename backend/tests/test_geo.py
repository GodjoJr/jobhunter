import pytest

from jobhunter.pipeline.geo import resolve


@pytest.mark.parametrize(
    "text, scope, city, dept",
    [
        ("Paris, France", "idf", "Paris", "75"),
        ("Paris 11e (75011)", "idf", "Paris", "75"),
        ("Dublin, Ireland; Paris, France", "idf", "Paris", "75"),
        ("Paris or Remote from France", "idf", "Paris", "75"),
        ("Levallois-Perret", "idf", "Levallois-Perret", "92"),
        ("Boulogne Billancourt, Île-de-France", "idf", "Boulogne-Billancourt", "92"),
        ("La Défense", "idf", "Puteaux", "92"),
        ("92 - Nanterre", "idf", "Nanterre", "92"),
        ("Saint-Denis", "idf", "Saint-Denis", "93"),
        ("Île-de-France", "idf", None, None),
        ("Lyon (69)", "hors_idf", None, None),
        ("Lyon 69003", "hors_idf", None, "69"),
        ("London, United Kingdom", "hors_idf", None, None),
        ("Remote, US", "hors_idf", None, None),
        ("Remote - France", "remote", None, None),
        ("Full remote", "remote", None, None),
        ("France", "inconnu", None, None),
        ("", "inconnu", None, None),
        (None, "inconnu", None, None),
    ],
)
def test_resolve(text, scope, city, dept):
    g = resolve(text)
    assert (g.scope, g.city, g.department) == (scope, city, dept)


def test_insee_and_postcode():
    g = resolve("Montreuil 93100")
    assert (g.city, g.insee_code, g.postcode) == ("Montreuil", "93048", "93100")
