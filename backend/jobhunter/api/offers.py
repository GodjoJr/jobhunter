import uuid
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from jobhunter.core.deps import SessionDep
from jobhunter.models import DedupGroup, JobOffer, JobOfferHistory
from jobhunter.pipeline import groups
from jobhunter.pipeline.manual import DuplicateOffer, create_manual_offer
from jobhunter.pipeline.normalize import fold
from jobhunter.schemas.offers import (
    Contract,
    DuplicateRef,
    MergeIn,
    OfferDetail,
    OfferManualIn,
    OfferPage,
    OfferPatch,
    OfferSummary,
    Remote,
    SplitIn,
    Status,
)

COMPUTED = {"sources", "duplicate_count", "duplicates"}
router = APIRouter(prefix="/api/offers", tags=["offres"])

SORTS = {
    "recent": JobOffer.collected_at.desc(),
    "published": JobOffer.published_at.desc().nulls_last(),
    "salary": JobOffer.salary_max.desc().nulls_last(),
    "commute": JobOffer.commute_minutes.asc().nulls_last(),
}


def _dump(offer: JobOffer, model: type[OfferSummary]) -> OfferSummary:
    fields = {f: getattr(offer, f) for f in model.model_fields if f not in COMPUTED}
    return model(**fields, sources=sorted({s.source_id for s in offer.sources}))


def _detail(session: Session, offer: JobOffer) -> OfferDetail:
    out = _dump(offer, OfferDetail)
    if offer.dedup_group_id:
        group = session.get(DedupGroup, offer.dedup_group_id)
        members = session.scalars(
            select(JobOffer)
            .options(selectinload(JobOffer.sources))
            .where(JobOffer.dedup_group_id == offer.dedup_group_id, JobOffer.id != offer.id)
            .order_by(JobOffer.collected_at)
        ).all()
        out.duplicates = [
            DuplicateRef(
                **{
                    "id": m.id,
                    "title_raw": m.title_raw,
                    "company_raw": m.company_raw,
                    "city": m.city,
                    "sources": sorted({s.source_id for s in m.sources}),
                    "is_master": m.id == group.master_offer_id,
                }
            )
            for m in members
        ]
    return out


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
    prefilter: Literal["retenue", "rejetee", "en_attente", ""] = "retenue",
    sort: Literal["recent", "published", "salary", "commute"] = "recent",
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
) -> OfferPage:
    # Une seule ligne par groupe de doublons : l'offre maîtresse.
    stmt = (
        select(JobOffer)
        .outerjoin(DedupGroup, JobOffer.dedup_group_id == DedupGroup.id)
        .where(or_(JobOffer.dedup_group_id.is_(None), DedupGroup.master_offer_id == JobOffer.id))
    )
    if status:
        stmt = stmt.where(JobOffer.status == status)
    if prefilter:
        stmt = stmt.where(JobOffer.prefilter == prefilter)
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
    sizes = dict(
        session.execute(
            select(JobOffer.dedup_group_id, func.count())
            .where(
                JobOffer.dedup_group_id.in_({o.dedup_group_id for o in rows if o.dedup_group_id})
            )
            .group_by(JobOffer.dedup_group_id)
        ).all()
    )
    items = []
    for o in rows:
        item = _dump(o, OfferSummary)
        item.duplicate_count = sizes.get(o.dedup_group_id, 1) - 1
        items.append(item)
    return OfferPage(items=items, total=total, page=page, page_size=page_size)


@router.get("/{offer_id}", response_model=OfferDetail)
def get_offer(offer_id: uuid.UUID, session: SessionDep) -> OfferDetail:
    return _detail(session, _get(session, offer_id))


@router.post("/manual", response_model=OfferDetail, status_code=201)
def add_manual(data: OfferManualIn, session: SessionDep) -> OfferDetail:
    try:
        offer = create_manual_offer(session, data)
    except DuplicateOffer as dup:
        raise HTTPException(
            409, {"message": "Offre déjà enregistrée", "offer_id": str(dup.offer_id)}
        ) from None
    return _detail(session, _get(session, offer.id))


@router.patch("/{offer_id}", response_model=OfferDetail)
def patch_offer(offer_id: uuid.UUID, data: OfferPatch, session: SessionDep) -> OfferDetail:
    offer = _get(session, offer_id)
    if offer.status != data.status:
        session.add(
            JobOfferHistory(offer_id=offer.id, changes={"status": [offer.status, data.status]})
        )
        offer.status = data.status
        session.commit()
    return _detail(session, _get(session, offer_id))


groups_router = APIRouter(prefix="/api/dedup-groups", tags=["doublons"])


@groups_router.post("/{group_id}/split", status_code=204)
def split_group(group_id: uuid.UUID, data: SplitIn, session: SessionDep) -> None:
    groups.split(session, group_id, data.offer_id)


@groups_router.post("/merge")
def merge_offers(data: MergeIn, session: SessionDep) -> dict:
    return {"group_id": groups.merge(session, data.offer_ids)}
