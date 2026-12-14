"""Création d'une offre saisie à la main."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from jobhunter.models import JobOffer, JobOfferSource
from jobhunter.pipeline import normalize as n
from jobhunter.schemas.offers import OfferManualIn


class DuplicateOffer(Exception):
    def __init__(self, offer_id):
        self.offer_id = offer_id


def create_manual_offer(session: Session, data: OfferManualIn) -> JobOffer:
    description = n.clean_description(data.description)
    digest = n.content_hash(data.title, data.company, description)
    url = str(data.url) if data.url else None
    canonical = n.canonical_url(url)

    existing = session.scalar(
        select(JobOffer.id).where(
            (JobOffer.content_hash == digest)
            | (
                (JobOffer.apply_url_canonical == canonical)
                & (JobOffer.apply_url_canonical.isnot(None))
            )
        )
    )
    if existing:
        raise DuplicateOffer(existing)

    title_norm = n.normalize_title(data.title)
    loc = n.parse_location(data.location)
    salary = n.parse_salary(data.salary)
    full_text = f"{data.title}\n{description}"
    offer = JobOffer(
        title_raw=data.title.strip(),
        title_normalized=title_norm,
        title_family=n.title_family(title_norm),
        company_raw=data.company.strip() if data.company else None,
        company_normalized=n.normalize_company(data.company),
        description=description,
        location_raw=data.location,
        city=loc.city,
        postcode=loc.postcode,
        department=loc.department,
        remote=data.remote or n.detect_remote(full_text),
        contract=data.contract or n.detect_contract(full_text),
        salary_min=salary.min,
        salary_max=salary.max,
        salary_period=salary.period,
        published_at=data.published_at,
        original_url=url,
        apply_url=url,
        apply_url_canonical=canonical,
        content_hash=digest,
    )
    session.add(offer)
    session.flush()
    session.add(
        JobOfferSource(
            offer_id=offer.id, source_id="manuel", source_offer_id=digest, source_url=url
        )
    )
    session.commit()
    session.refresh(offer)
    return offer
