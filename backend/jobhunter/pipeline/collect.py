"""Collecte d'une source : run historisé dans pipeline_run, erreurs dans collection_error."""

import logging
from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from jobhunter.connectors.base import Connector, ConnectorError
from jobhunter.models import CollectionError, PipelineRun, Source
from jobhunter.pipeline.ingest import ingest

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
        for raw in connector.fetch(since):
            stats["fetched"] += 1
            try:
                with session.begin_nested():
                    outcome, _ = ingest(
                        session, source_id, raw.source_offer_id, raw.offer, raw.payload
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
