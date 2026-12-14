"""Connecteur API France Travail « Offres d'emploi v2 » (OAuth2 client credentials).

Recherche par lots de départements, CDI uniquement (critères §12.2), métier ROME M1805
(Études et développement informatique) + mots-clés complémentaires. Pagination par `range`
(150 offres max par page, index de départ ≤ 1000 : au-delà, la recherche est tronquée et
signalée).
"""

import time
from collections.abc import Iterator
from datetime import UTC, datetime

import httpx

from jobhunter.connectors.base import ConnectorError, RawOffer
from jobhunter.core.config import settings
from jobhunter.pipeline.ingest import OfferInput

IDF_DEPARTMENTS = ["75", "77", "78", "91", "92", "93", "94", "95"]
DEFAULT_CONFIG = {
    "departements": IDF_DEPARTMENTS,
    "codeROME": ["M1805"],
    "typeContrat": "CDI",
}
PAGE = 150
MAX_START = 1000
PUBLISHED_SINCE = (1, 3, 7, 14, 31)  # valeurs acceptées par `publieeDepuis`
CONTRACTS = {"CDI": "cdi", "CDD": "cdd", "MIS": "interim", "SAI": "cdd", "LIB": "freelance"}
SCOPE = "api_offresdemploiv2 o2dsoffre"
USER_AGENT = "JobHunter/0.3 (outil personnel)"


def published_since_days(since: datetime | None) -> int:
    if since is None:
        return 31
    days = (datetime.now(UTC) - since).days + 1
    return next((d for d in PUBLISHED_SINCE if d >= days), 31)


def _date(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def to_offer_input(p: dict) -> OfferInput:
    lieu = p.get("lieuTravail") or {}
    libelle = lieu.get("libelle")
    city = libelle.split(" - ", 1)[1] if libelle and " - " in libelle else None
    origine = p.get("origineOffre") or {}
    partners = origine.get("partenaires") or []
    apply_url = partners[0].get("url") if partners else None
    contract = "alternance" if p.get("alternance") else CONTRACTS.get(p.get("typeContrat"), "autre")
    return OfferInput(
        title=p["intitule"],
        description=p.get("description") or "",
        company=(p.get("entreprise") or {}).get("nom"),
        location=libelle,
        postcode=lieu.get("codePostal"),
        city=city,
        insee_code=lieu.get("commune"),
        url=origine.get("urlOrigine"),
        apply_url=apply_url,
        contract=contract,
        salary=(p.get("salaire") or {}).get("libelle"),
        published_at=_date(p.get("dateCreation")),
        skills=[c["libelle"] for c in p.get("competences") or [] if c.get("libelle")],
    )


class FranceTravailConnector:
    id = "france_travail"

    def __init__(
        self, client: httpx.Client | None = None, config: dict | None = None, pause: float = 0.35
    ):
        cid, secret = settings.france_travail_client_id, settings.france_travail_client_secret
        if not cid or not secret:
            raise ConnectorError(
                "Identifiants France Travail absents : renseigner FRANCE_TRAVAIL_CLIENT_ID "
                "et FRANCE_TRAVAIL_CLIENT_SECRET dans .env"
            )
        self._cid, self._secret = cid.get_secret_value(), secret.get_secret_value()
        self.client = client or httpx.Client(timeout=30, headers={"User-Agent": USER_AGENT})
        self.config = {**DEFAULT_CONFIG, **(config or {})}
        self.pause = pause
        self._token: str | None = None
        self._token_exp = 0.0
        self.truncated: list[str] = []

    def _auth(self) -> str:
        if self._token and time.monotonic() < self._token_exp - 30:
            return self._token
        r = self.client.post(
            settings.france_travail_token_url,
            data={
                "grant_type": "client_credentials",
                "client_id": self._cid,
                "client_secret": self._secret,
                "scope": SCOPE,
            },
        )
        if r.status_code != 200:
            hint = ""
            if "invalid_client" in r.text:
                hint = (
                    " : identifiant ou clé secrète incorrects (à copier depuis francetravail.io >"
                    " Mon espace > application, l'identifiant commence en général par PAR_)"
                )
            elif "invalid_scope" in r.text:
                hint = " : application non abonnée à l'API « Offres d'emploi v2 »"
            raise ConnectorError(
                f"Authentification France Travail refusée (HTTP {r.status_code}){hint}"
            )
        body = r.json()
        self._token = body["access_token"]
        self._token_exp = time.monotonic() + float(body.get("expires_in", 1499))
        return self._token

    def _search(self, params: dict) -> tuple[list[dict], int | None]:
        url = f"{settings.france_travail_api_url}/offres/search"
        for attempt in range(4):
            r = self.client.get(
                url,
                params=params,
                headers={"Authorization": f"Bearer {self._auth()}", "Accept": "application/json"},
            )
            if r.status_code == 204:
                return [], 0
            if r.status_code in (200, 206):
                total = r.headers.get("Content-Range", "").rpartition("/")[2]
                return r.json().get("resultats", []), int(total) if total.isdigit() else None
            if r.status_code == 401 and attempt == 0:
                self._token = None
                continue
            if r.status_code in (429, 500, 502, 503, 504):
                wait = float(r.headers.get("Retry-After", 2**attempt))
                time.sleep(min(wait, 30) if self.pause else 0)
                continue
            raise ConnectorError(
                f"Recherche France Travail : HTTP {r.status_code} — {r.text[:200]}"
            )
        raise ConnectorError(
            "Recherche France Travail : trop d'échecs (quota ou service indisponible)"
        )

    def fetch(self, since: datetime | None) -> Iterator[RawOffer]:
        depts = self.config["departements"]
        base = {
            "typeContrat": self.config["typeContrat"],
            "sort": 1,
            "publieeDepuis": published_since_days(since),
        }
        queries = [{"codeROME": ",".join(self.config["codeROME"])}]
        queries += [{"motsCles": kw} for kw in self.config.get("motsCles", [])]
        seen: set[str] = set()
        for query in queries:
            for i in range(0, len(depts), 5):  # 5 départements max par requête
                params = {**base, **query, "departement": ",".join(depts[i : i + 5])}
                start = 0
                while start <= MAX_START:
                    results, total = self._search(
                        {**params, "range": f"{start}-{start + PAGE - 1}"}
                    )
                    for p in results:
                        if p["id"] not in seen:
                            seen.add(p["id"])
                            yield RawOffer(p["id"], p, to_offer_input(p))
                    start += PAGE
                    if len(results) < PAGE or (total is not None and start >= total):
                        break
                    if self.pause:
                        time.sleep(self.pause)
                else:
                    self.truncated.append(params["departement"])
