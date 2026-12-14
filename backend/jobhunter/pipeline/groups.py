"""Fusion / scission manuelles des groupes de doublons (réversibles)."""

import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from jobhunter.models import DedupGroup, JobOffer


def split(session: Session, group_id: uuid.UUID, offer_id: uuid.UUID) -> None:
    group = session.get(DedupGroup, group_id)
    offer = session.get(JobOffer, offer_id)
    if not group or not offer or offer.dedup_group_id != group_id:
        raise HTTPException(404, "Offre absente de ce groupe")
    offer.dedup_group_id = None
    session.flush()
    rest = session.scalars(
        select(JobOffer).where(JobOffer.dedup_group_id == group_id).order_by(JobOffer.collected_at)
    ).all()
    if len(rest) <= 1:
        for o in rest:
            o.dedup_group_id = None
        session.flush()
        session.delete(group)
    else:
        group.manual_override = True
        if group.master_offer_id == offer_id:
            group.master_offer_id = rest[0].id
    session.commit()


def merge(session: Session, offer_ids: list[uuid.UUID]) -> uuid.UUID:
    offers = session.scalars(select(JobOffer).where(JobOffer.id.in_(offer_ids))).all()
    if len(offers) != len(set(offer_ids)):
        raise HTTPException(404, "Offre introuvable")
    master = next(o for o in offers if o.id == offer_ids[0])
    old_groups = {o.dedup_group_id for o in offers if o.dedup_group_id}
    group = DedupGroup(master_offer_id=master.id, manual_override=True)
    session.add(group)
    session.flush()
    members = session.scalars(select(JobOffer).where(JobOffer.dedup_group_id.in_(old_groups))).all()
    for o in {*offers, *members}:
        o.dedup_group_id = group.id
    session.flush()
    for gid in old_groups:
        session.delete(session.get(DedupGroup, gid))
    session.commit()
    return group.id
