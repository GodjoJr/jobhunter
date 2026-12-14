"""Création d'une offre saisie à la main."""

from sqlalchemy.orm import Session

from jobhunter.models import JobOffer
from jobhunter.pipeline.ingest import OfferInput, build_fields, find_exact, ingest
from jobhunter.schemas.offers import OfferManualIn


class DuplicateOffer(Exception):
    def __init__(self, offer_id):
        self.offer_id = offer_id


def create_manual_offer(session: Session, data: OfferManualIn) -> JobOffer:
    url = str(data.url) if data.url else None
    offer_in = OfferInput(
        title=data.title,
        description=data.description,
        company=data.company,
        location=data.location,
        url=url,
        contract=data.contract,
        remote=data.remote,
        salary=data.salary,
        published_at=data.published_at,
    )
    fields = build_fields(offer_in)
    if existing := find_exact(session, fields):
        raise DuplicateOffer(existing)
    _, offer_id = ingest(session, "manuel", fields["content_hash"], offer_in)
    session.commit()
    return session.get(JobOffer, offer_id)
