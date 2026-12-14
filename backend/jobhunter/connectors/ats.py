"""Connecteurs des job boards publics d'ATS : Greenhouse, Lever, Ashby (sans clé, lecture seule).

Une source par ATS ; chaque source parcourt les entreprises suivies (`ats_company`).
Les offres situées hors Île-de-France sont écartées dès la collecte (non stockées) pour ne pas
remplir la base des postes internationaux des grands groupes.
`source_offer_id` = `<slug>:<id>` : permet d'expirer les offres retirées d'un board.
"""

import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime

import httpx

from jobhunter.connectors.base import ConnectorError, RawOffer
from jobhunter.pipeline.geo import resolve
from jobhunter.pipeline.ingest import OfferInput

USER_AGENT = "JobHunter/0.4 (outil personnel de recherche d'emploi)"
WORKPLACE = {
    "remote": "full_remote",
    "hybrid": "hybride",
    "onsite": "sur_site",
    "on-site": "sur_site",
}


def _commitment(value: str | None) -> str | None:
    v = (value or "").lower()
    for contract, words in (
        ("stage", ("intern", "stage")),
        ("alternance", ("apprenti", "alternance", "work-study")),
        ("cdd", ("cdd", "fixed", "temporary")),
        ("freelance", ("freelance", "contract")),
        ("cdi", ("permanent", "cdi")),
    ):
        if any(w in v for w in words):
            return contract
    return None


def _ms(value) -> datetime | None:
    return datetime.fromtimestamp(value / 1000, UTC) if value else None


def _iso(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def map_greenhouse(job: dict, company: str) -> OfferInput:
    import html

    return OfferInput(
        title=job["title"],
        description=html.unescape(job.get("content") or ""),
        company=company,
        location=(job.get("location") or {}).get("name"),
        url=job.get("absolute_url"),
        published_at=_iso(job.get("first_published") or job.get("updated_at")),
    )


def map_lever(job: dict, company: str) -> OfferInput:
    cats = job.get("categories") or {}
    lists = "\n\n".join(
        f"{x.get('text', '')}\n{x.get('content', '')}" for x in job.get("lists") or []
    )
    description = "\n\n".join(
        filter(
            None,
            [
                job.get("descriptionPlain") or job.get("description"),
                lists,
                job.get("additionalPlain"),
            ],
        )
    )
    salary = job.get("salaryRange") or {}
    period = {
        "per-year-salary": "an",
        "per-month-salary": "mois",
        "per-day-wage": "jour",
        "per-hour-wage": "heure",
    }.get(salary.get("interval"), "an")
    locations = cats.get("allLocations") or [cats.get("location")]
    return OfferInput(
        title=job["text"],
        description=description,
        company=company,
        location="; ".join(filter(None, locations)),
        url=job.get("hostedUrl"),
        apply_url=job.get("applyUrl"),
        contract=_commitment(cats.get("commitment")),
        remote=WORKPLACE.get((job.get("workplaceType") or "").lower()),
        salary=f"{salary['min']} - {salary['max']} par {period}" if salary.get("min") else None,
        published_at=_ms(job.get("createdAt")),
    )


def map_ashby(job: dict, company: str) -> OfferInput:
    addr = (job.get("address") or {}).get("postalAddress") or {}
    secondary = [x.get("location") for x in job.get("secondaryLocations") or []]
    location = "; ".join(
        filter(
            None,
            [job.get("location"), *secondary, addr.get("postalCode"), addr.get("addressLocality")],
        )
    )
    etype = {"Intern": "stage", "Contract": "freelance", "Temporary": "cdd", "PartTime": "autre"}
    workplace = (job.get("workplaceType") or "").lower().replace("onsite", "onsite")
    comp = (job.get("compensation") or {}).get("compensationTierSummary")
    return OfferInput(
        title=job["title"],
        description=job.get("descriptionPlain") or job.get("descriptionHtml") or "",
        company=company,
        location=location,
        url=job.get("jobUrl"),
        apply_url=job.get("applyUrl"),
        contract=etype.get(job.get("employmentType")),
        remote=WORKPLACE.get(workplace) or ("full_remote" if job.get("isRemote") else None),
        salary=comp,
        published_at=_iso(job.get("publishedAt")),
    )


@dataclass
class Ats:
    id: str
    url: str
    jobs: callable
    map: callable
    params: dict = field(default_factory=dict)


ATS = {
    "greenhouse": Ats(
        "greenhouse",
        "https://boards-api.greenhouse.io/v1/boards/{slug}/jobs",
        lambda d: d.get("jobs", []),
        map_greenhouse,
        {"content": "true"},
    ),
    "lever": Ats(
        "lever", "https://api.lever.co/v0/postings/{slug}", lambda d: d, map_lever, {"mode": "json"}
    ),
    "ashby": Ats(
        "ashby",
        "https://api.ashbyhq.com/posting-api/job-board/{slug}",
        lambda d: [j for j in d.get("jobs", []) if j.get("isListed", True)],
        map_ashby,
        {"includeCompensation": "true"},
    ),
}


def make_client() -> httpx.Client:
    return httpx.Client(timeout=30, headers={"User-Agent": USER_AGENT}, follow_redirects=True)


def board_exists(client: httpx.Client, ats: str, slug: str) -> bool:
    spec = ATS[ats]
    r = client.get(
        spec.url.format(slug=slug), params={**spec.params, "limit": "1"} if ats == "lever" else {}
    )
    return r.status_code == 200


class AtsConnector:
    def __init__(
        self,
        ats: str,
        companies: list[tuple[str, str]],
        client: httpx.Client | None = None,
        pause: float = 0.5,
    ):
        self.spec = ATS[ats]
        self.id = f"ats_{ats}"
        self.companies = companies  # (slug, nom affiché)
        self.client = client or make_client()
        self.pause = pause
        self.boards_ok: list[str] = []
        self.board_errors: list[tuple[str, str]] = []
        self.out_of_zone = 0

    def _get(self, slug: str):
        for attempt in range(3):
            r = self.client.get(self.spec.url.format(slug=slug), params=self.spec.params)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep((2**attempt) if self.pause else 0)
                continue
            raise ConnectorError(f"{self.spec.id}/{slug} : HTTP {r.status_code}")
        raise ConnectorError(f"{self.spec.id}/{slug} : service indisponible")

    def fetch(self, since: datetime | None) -> Iterator[RawOffer]:
        for slug, company in self.companies:
            try:
                jobs = self.spec.jobs(self._get(slug))
            except (ConnectorError, httpx.HTTPError, ValueError) as exc:
                self.board_errors.append((slug, str(exc)))
                continue
            for job in jobs:
                offer = self.spec.map(job, company)
                if resolve(offer.location).scope == "hors_idf":
                    self.out_of_zone += 1
                    continue
                yield RawOffer(f"{slug}:{job['id']}", job, offer)
            self.boards_ok.append(slug)
            if self.pause:
                time.sleep(self.pause)
