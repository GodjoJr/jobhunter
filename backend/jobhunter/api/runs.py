from fastapi import APIRouter, Query
from sqlalchemy import select

from jobhunter.core.deps import SessionDep
from jobhunter.models import CollectionError, PipelineRun
from jobhunter.schemas.offers import RunOut

router = APIRouter(prefix="/api/runs", tags=["collectes"])


@router.get("", response_model=list[RunOut])
def list_runs(session: SessionDep, limit: int = Query(20, ge=1, le=100)) -> list[RunOut]:
    runs = session.scalars(
        select(PipelineRun).order_by(PipelineRun.started_at.desc()).limit(limit)
    ).all()
    errors: dict = {}
    for e in session.scalars(
        select(CollectionError)
        .where(CollectionError.run_id.in_([r.id for r in runs]))
        .order_by(CollectionError.id)
    ):
        errors.setdefault(e.run_id, []).append(e.message)
    out = []
    for r in runs:
        item = RunOut.model_validate(r)
        item.errors = errors.get(r.id, [])[:20]
        out.append(item)
    return out
