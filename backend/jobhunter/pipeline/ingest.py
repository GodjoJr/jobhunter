"""Normalisation + enregistrement + dédoublonnage d'une offre, quelle que soit la source.

Règles (cahier §6.2) :
- déjà vue (même source + id source) → mise à jour, historisée si le contenu change ;
- doublon exact (même empreinte de contenu ou même URL canonique) → la source est rattachée
  à l'offre existante ;
- doublon approché (même entreprise + même département + titres proches + publication à
  ±N jours, confirmé par la similarité des descriptions) → nouvelle offre placée dans le même
  groupe que l'existante (jamais supprimée, regroupement réversible).
"""

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Literal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from jobhunter.core.config import settings
from jobhunter.models import DedupGroup, JobOffer, JobOfferHistory, JobOfferSource
from jobhunter.pipeline import normalize as n

Outcome = Literal["created", "updated", "unchanged", "merged", "grouped"]

TRACKED = (
    "title_raw",
    "company_raw",
    "description",
    "location_raw",
    "contract",
    "remote",
    "salary_min",
    "salary_max",
    "expires_at",
    "apply_url",
)


@dataclass
class OfferInput:
    """Offre d'une source, avant normalisation."""

    title: str
    description: str
    company: str | None = None
    location: str | None = None
    postcode: str | None = None
    city: str | None = None
    insee_code: str | None = None
    url: str | None = None
    apply_url: str | None = None
    contract: str | None = None
    remote: str | None = None
    salary: str | None = None
    experience_min_years: int | None = None
    published_at: datetime | None = None
    expires_at: datetime | None = None
    skills: list[str] = field(default_factory=list)


def build_fields(data: OfferInput) -> dict:
    description = n.clean_description(data.description)
    title_norm = n.normalize_title(data.title)
    loc = n.parse_location(data.location)
    if data.postcode:
        loc.postcode = data.postcode
        loc.department = n.dept_from_postcode(data.postcode)
    if data.city:
        loc.city = n.parse_location(data.city).city
    salary = n.parse_salary(data.salary)
    text = f"{data.title}\n{description}"
    apply_url = data.apply_url or data.url
    return dict(
        title_raw=data.title.strip(),
        title_normalized=title_norm,
        title_family=n.title_family(title_norm),
        company_raw=data.company.strip() if data.company else None,
        company_normalized=n.normalize_company(data.company),
        description=description,
        skills_extracted=data.skills,
        location_raw=data.location,
        city=loc.city,
        postcode=loc.postcode,
        department=loc.department,
        insee_code=data.insee_code,
        remote=data.remote or n.detect_remote(text),
        contract=data.contract or n.detect_contract(text),
        salary_min=salary.min,
        salary_max=salary.max,
        salary_period=salary.period,
        experience_min_years=data.experience_min_years,
        published_at=data.published_at,
        expires_at=data.expires_at,
        original_url=data.url,
        apply_url=apply_url,
        apply_url_canonical=n.canonical_url(apply_url),
        content_hash=n.content_hash(data.title, data.company, description),
    )


def find_exact(session: Session, fields: dict) -> uuid.UUID | None:
    conds = [JobOffer.content_hash == fields["content_hash"]]
    if fields["apply_url_canonical"]:
        conds.append(JobOffer.apply_url_canonical == fields["apply_url_canonical"])
    return session.scalar(select(JobOffer.id).where(or_(*conds)).limit(1))


def find_similar(session: Session, fields: dict) -> JobOffer | None:
    if not fields["company_normalized"] or not fields["department"]:
        return None
    ref = fields["published_at"] or datetime.now(UTC)
    window = timedelta(days=settings.dedup_window_days)
    published = func.coalesce(JobOffer.published_at, JobOffer.collected_at)
    sim = func.similarity(JobOffer.title_normalized, fields["title_normalized"])
    candidates = session.scalars(
        select(JobOffer)
        .where(
            JobOffer.company_normalized == fields["company_normalized"],
            JobOffer.department == fields["department"],
            published.between(ref - window, ref + window),
            sim >= settings.dedup_title_similarity,
        )
        .order_by(sim.desc())
        .limit(5)
    ).all()
    mine = n.shingles(fields["description"])
    for cand in candidates:
        if n.jaccard(mine, n.shingles(cand.description)) >= settings.dedup_description_similarity:
            return cand
    return None


def _group_with(session: Session, existing: JobOffer, new: JobOffer) -> None:
    if existing.dedup_group_id is None:
        group = DedupGroup(master_offer_id=existing.id)
        session.add(group)
        session.flush()
        existing.dedup_group_id = group.id
    new.dedup_group_id = existing.dedup_group_id


def ingest(
    session: Session,
    source_id: str,
    source_offer_id: str,
    data: OfferInput,
    raw: dict | None = None,
) -> tuple[Outcome, uuid.UUID]:
    """Enregistre une offre ; ne commite pas (l'appelant gère la transaction)."""
    fields = build_fields(data)
    now = datetime.now(UTC)

    link = session.get(JobOfferSource, (source_id, source_offer_id))
    if link:
        link.last_seen_at = now
        link.raw_payload = raw
        offer = session.get(JobOffer, link.offer_id)
        changes = {
            k: [getattr(offer, k), fields[k]] for k in TRACKED if getattr(offer, k) != fields[k]
        }
        if not changes:
            return "unchanged", offer.id
        session.add(JobOfferHistory(offer_id=offer.id, changes=_jsonable(changes)))
        for k, v in fields.items():
            setattr(offer, k, v)
        return "updated", offer.id

    def attach(offer_id: uuid.UUID) -> None:
        session.add(
            JobOfferSource(
                offer_id=offer_id,
                source_id=source_id,
                source_offer_id=source_offer_id,
                source_url=data.url,
                raw_payload=raw,
            )
        )

    if existing_id := find_exact(session, fields):
        attach(existing_id)
        return "merged", existing_id

    similar = find_similar(session, fields)
    offer = JobOffer(**fields)
    session.add(offer)
    session.flush()
    attach(offer.id)
    if similar:
        _group_with(session, similar, offer)
        return "grouped", offer.id
    return "created", offer.id


def _jsonable(changes: dict) -> dict:
    return {
        k: [v.isoformat() if isinstance(v, datetime) else v for v in pair]
        for k, pair in changes.items()
    }
