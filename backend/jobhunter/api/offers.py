import uuid
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from jobhunter.core.deps import SessionDep
from jobhunter.models import JobOffer, JobOfferHistory
from jobhunter.pipeline.manual import DuplicateOffer, create_manual_offer
from jobhunter.pipeline.normalize import fold
from jobhunter.schemas.offers import (
    Contract,
    OfferDetail,
    OfferManualIn,
    OfferPage,
    OfferPatch,
    OfferSummary,
    Remote,
    Status,
)

router = APIRouter(prefix="/api/offers", tags=["offres"])

SORTS = {
    "recent": JobOffer.collected_at.desc(),
    "published": JobOffer.published_at.desc().nulls_last(),
    "salary": JobOffer.salary_max.desc().nulls_last(),
}


def _dump(offer: JobOffer, model: type[OfferSummary]) -> OfferSummary:
    fields = {f: getattr(offer, f) for f in model.model_fields if f != "sources"}
    return model(**fields, sources=sorted({s.source_id for s in offer.sources}))


def _get(session: Session, offer_id: uuid.UUID) -> JobOffer:
    offer = session.get(JobOffer, offer_id, options=[selectinload(JobOffer.sources)])
    if not offer:
        raise HTTPException(404, "Offre introuvable")
    return offer


@router.get("", response_model=OfferPage)
def list_offers(
    session: SessionDep,
    q: str | None = Query(None, max_length=100),
    status: Status | None = "active",
    contract: Contract | None = None,
    remote: Remote | None = None,
    department: str | None = Query(None, max_length=3),
    sort: Literal["recent", "published", "salary"] = "recent",
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
) -> OfferPage:
    stmt = select(JobOffer)
    if status:
        stmt = stmt.where(JobOffer.status == status)
    if contract:
        stmt = stmt.where(JobOffer.contract == contract)
    if remote:
        stmt = stmt.where(JobOffer.remote == remote)
    if department:
        stmt = stmt.where(JobOffer.department == department.upper())
    if q and q.strip():
        like = f"%{fold(q)}%"
        stmt = stmt.where(
            or_(JobOffer.title_normalized.ilike(like), JobOffer.company_normalized.ilike(like))
        )
    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = session.scalars(
        stmt.options(selectinload(JobOffer.sources))
        .order_by(SORTS[sort], JobOffer.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return OfferPage(
        items=[_dump(o, OfferSummary) for o in rows], total=total, page=page, page_size=page_size
    )


@router.get("/{offer_id}", response_model=OfferDetail)
def get_offer(offer_id: uuid.UUID, session: SessionDep) -> OfferDetail:
    return _dump(_get(session, offer_id), OfferDetail)


@router.post("/manual", response_model=OfferDetail, status_code=201)
def add_manual(data: OfferManualIn, session: SessionDep) -> OfferDetail:
    try:
        offer = create_manual_offer(session, data)
    except DuplicateOffer as dup:
        raise HTTPException(
            409, {"message": "Offre déjà enregistrée", "offer_id": str(dup.offer_id)}
        ) from None
    return _dump(_get(session, offer.id), OfferDetail)


@router.patch("/{offer_id}", response_model=OfferDetail)
def patch_offer(offer_id: uuid.UUID, data: OfferPatch, session: SessionDep) -> OfferDetail:
    offer = _get(session, offer_id)
    if offer.status != data.status:
        session.add(
            JobOfferHistory(offer_id=offer.id, changes={"status": [offer.status, data.status]})
        )
        offer.status = data.status
        session.commit()
    return _dump(_get(session, offer_id), OfferDetail)
