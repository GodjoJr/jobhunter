import uuid

from fastapi import APIRouter, HTTPException
from sqlalchemy import func, select

from jobhunter.connectors.ats import make_client
from jobhunter.core.deps import SessionDep
from jobhunter.models import AtsCompany, JobOfferSource
from jobhunter.pipeline.discovery import probe
from jobhunter.schemas.offers import AtsCompanyIn, AtsCompanyOut, AtsCompanyPatch

router = APIRouter(prefix="/api/ats-companies", tags=["entreprises"])


def _out(session, companies: list[AtsCompany]) -> list[AtsCompanyOut]:
    key = (
        func.split_part(JobOfferSource.source_offer_id, ":", 1) + "|" + JobOfferSource.source_id
    ).label("k")
    counts = dict(
        session.execute(
            select(key, func.count()).where(JobOfferSource.source_id.like("ats_%")).group_by(key)
        ).all()
    )
    out = []
    for c in companies:
        item = AtsCompanyOut.model_validate(c)
        item.offers = counts.get(f"{c.board_slug}|ats_{c.ats}", 0)
        out.append(item)
    return out


@router.get("", response_model=list[AtsCompanyOut])
def list_companies(session: SessionDep) -> list[AtsCompanyOut]:
    rows = session.scalars(
        select(AtsCompany).order_by(
            func.lower(func.coalesce(AtsCompany.company_name, AtsCompany.company_normalized))
        )
    ).all()
    return _out(session, rows)


@router.patch("/{company_id}", response_model=AtsCompanyOut)
def patch_company(
    company_id: uuid.UUID, data: AtsCompanyPatch, session: SessionDep
) -> AtsCompanyOut:
    company = session.get(AtsCompany, company_id)
    if not company:
        raise HTTPException(404, "Entreprise introuvable")
    company.enabled = data.enabled
    session.commit()
    return _out(session, [company])[0]


@router.post("", response_model=list[AtsCompanyOut], status_code=201)
def add_company(data: AtsCompanyIn, session: SessionDep) -> list[AtsCompanyOut]:
    with make_client() as client:
        found = probe(session, client, data.name, origin="manuel", pause=0.1, force=True)
    if not found:
        raise HTTPException(
            404, f"Aucun job board Greenhouse, Lever ou Ashby trouvé pour « {data.name} »"
        )
    return _out(session, found)
