"""Collecte d'une source : run historisé dans pipeline_run, erreurs dans collection_error."""

import logging
from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from jobhunter.connectors.base import Connector, ConnectorError
from jobhunter.models import (
    AtsCompany,
    CollectionError,
    JobOffer,
    JobOfferHistory,
    JobOfferSource,
    PipelineRun,
    Source,
)
from jobhunter.pipeline.ingest import ingest
from jobhunter.pipeline.prefilter import load_criteria

log = logging.getLogger(__name__)
COMMIT_EVERY = 50


def collect(
    session: Session,
    make_connector: Callable[[dict], Connector],
    source_id: str,
    trigger: str = "manuel",
    full: bool = False,
) -> PipelineRun:
    source = session.get(Source, source_id)
    run = PipelineRun(trigger=trigger, steps=[f"collect:{source_id}"], state="running")
    session.add(run)
    session.commit()
    stats: Counter = Counter()

    def error(message: str, **context) -> None:
        stats["errors"] += 1
        session.add(
            CollectionError(
                run_id=run.id, source_id=source_id, message=message, context=context or None
            )
        )

    try:
        connector = make_connector(source.config or {})
        since = None if full else source.last_success_at
        criteria = load_criteria(session)
        for raw in connector.fetch(since):
            stats["fetched"] += 1
            try:
                with session.begin_nested():
                    outcome, _ = ingest(
                        session, source_id, raw.source_offer_id, raw.offer, raw.payload, criteria
                    )
                stats[outcome] += 1
            except Exception as exc:  # une offre invalide ne bloque pas la collecte
                log.exception("offre %s", raw.source_offer_id)
                error(f"Offre ignorée : {exc}", source_offer_id=raw.source_offer_id)
            if stats["fetched"] % COMMIT_EVERY == 0:
                session.commit()
        for depts in getattr(connector, "truncated", []):
            error(
                "Recherche tronquée (plus de 1150 résultats) : affiner les critères",
                departement=depts,
            )
        for slug, message in getattr(connector, "board_errors", []):
            error(message, board=slug)
        if boards := getattr(connector, "boards_ok", None):
            stats["expired"] = _expire(session, source_id, boards, run.started_at)
            ats = source_id.removeprefix("ats_")
            for company in session.scalars(
                select(AtsCompany).where(AtsCompany.ats == ats, AtsCompany.board_slug.in_(boards))
            ):
                company.last_checked_at = datetime.now(UTC)
        if out := getattr(connector, "out_of_zone", 0):
            stats["out_of_zone"] = out
        run.state = "partial" if stats["errors"] else "success"
        source.last_success_at = datetime.now(UTC)
    except ConnectorError as exc:
        error(str(exc))
        run.state = "failed"
        run.error = str(exc)
    except Exception as exc:
        log.exception("collecte %s", source_id)
        error(f"Erreur inattendue : {exc}")
        run.state = "failed"
        run.error = str(exc)
    run.stats = dict(stats)
    run.finished_at = datetime.now(UTC)
    session.commit()
    return run


def _expire(session: Session, source_id: str, boards: list[str], since: datetime) -> int:
    """Offres retirées d'un board lu avec succès pendant ce run → expirées (historisé)."""
    stale = session.scalars(
        select(JobOffer)
        .join(JobOfferSource, JobOfferSource.offer_id == JobOffer.id)
        .where(
            JobOfferSource.source_id == source_id,
            JobOfferSource.last_seen_at < since,
            JobOffer.status == "active",
        )
    ).all()
    count = 0
    for offer in stale:
        links = [s for s in offer.sources if s.source_id == source_id]
        if not any(s.source_offer_id.split(":", 1)[0] in boards for s in links):
            continue
        offer.status = "expiree"
        session.add(JobOfferHistory(offer_id=offer.id, changes={"status": ["active", "expiree"]}))
        count += 1
    return count
