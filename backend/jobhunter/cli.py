"""CLI hôte `jobhunter`.

jobhunter collect [all|france-travail|greenhouse|lever|ashby] [--full]
jobhunter discover [--seed] [--name "Entreprise"]
jobhunter prefilter
"""

import argparse
import logging
import sys

from sqlalchemy import select

from jobhunter.core.db import SessionLocal
from jobhunter.models import AtsCompany, Source

SOURCES = {
    "france-travail": "france_travail",
    "greenhouse": "ats_greenhouse",
    "lever": "ats_lever",
    "ashby": "ats_ashby",
}
STAT_LABELS = [
    ("fetched", "reçues"),
    ("created", "nouvelles"),
    ("grouped", "regroupées"),
    ("merged", "doublons exacts"),
    ("updated", "mises à jour"),
    ("unchanged", "inchangées"),
    ("expired", "expirées"),
    ("out_of_zone", "hors Île-de-France ignorées"),
    ("errors", "erreurs"),
]


def connector_factory(session, source_id: str):
    if source_id == "france_travail":
        from jobhunter.connectors.france_travail import FranceTravailConnector

        return lambda config: FranceTravailConnector(config=config)
    from jobhunter.connectors.ats import AtsConnector

    ats = source_id.removeprefix("ats_")
    companies = [
        (c.board_slug, c.company_name or c.company_normalized)
        for c in session.scalars(
            select(AtsCompany)
            .where(AtsCompany.ats == ats, AtsCompany.enabled)
            .order_by(AtsCompany.board_slug)
        )
    ]
    return lambda config: AtsConnector(ats, companies)


def _print_run(name: str, run) -> None:
    s = run.stats
    print(f"Collecte {name} : {run.state}")
    print(
        "  " + " · ".join(f"{s.get(k, 0)} {label}" for k, label in STAT_LABELS if s.get(k))
        or "  rien"
    )
    if run.error:
        print(f"  erreur : {run.error}", file=sys.stderr)


def cmd_collect(args) -> int:
    from jobhunter.connectors.ats import make_client
    from jobhunter.pipeline.collect import collect
    from jobhunter.pipeline.discovery import companies_from_offers, discover

    names = list(SOURCES) if args.source == "all" else [args.source]
    ok = True
    with SessionLocal() as session:
        if args.source == "all":
            with make_client() as client:
                d = discover(session, client, companies_from_offers(session), "decouverte")
            if d["probed"]:
                print(
                    f"Découverte : {d['probed']} entreprise(s) testée(s), {d['boards']} board(s) trouvé(s)"
                )
        for name in names:
            source = session.get(Source, SOURCES[name])
            if args.source == "all" and not source.enabled:
                print(f"Collecte {name} : source désactivée, ignorée")
                continue
            run = collect(session, connector_factory(session, source.id), source.id, full=args.full)
            _print_run(name, run)
            ok &= run.state in ("success", "partial")
        if args.source == "all":
            ok &= run_commute(session)
    return 0 if ok else 1


def run_commute(session) -> bool:
    from datetime import UTC, datetime

    from jobhunter.connectors.ats import make_client
    from jobhunter.core.config import settings
    from jobhunter.models import CollectionError, PipelineRun
    from jobhunter.pipeline import commute

    if not settings.prim_api_key:
        print("Trajets : clé PRIM absente (PRIM_API_KEY), étape ignorée")
        return True
    run = PipelineRun(trigger="manuel", steps=["commute"], state="running")
    session.add(run)
    session.commit()
    with make_client() as client:
        stats = commute.update(session, client)
    error = stats.pop("error", None)
    run.stats, run.finished_at = stats, datetime.now(UTC)
    run.state = "success" if not error else ("quota_reached" if "Quota" in error else "partial")
    if error:
        run.error = error
        session.add(CollectionError(run_id=run.id, message=error))
    session.commit()
    print(
        f"Trajets : {stats['computed']} calculé(s), {stats['no_route']} sans itinéraire, "
        f"{stats['skipped']} reporté(s), {stats['offers_updated']} offre(s) mise(s) à jour"
        + (f" — {error}" if error else "")
    )
    return run.state != "partial"


def cmd_commute(args) -> int:
    with SessionLocal() as session:
        return 0 if run_commute(session) else 1


def cmd_discover(args) -> int:
    from jobhunter.connectors.ats import make_client
    from jobhunter.pipeline.discovery import discover, probe, seed_names

    with SessionLocal() as session, make_client() as client:
        if args.name:
            found = probe(session, client, args.name, origin="manuel", force=True)
            print(", ".join(f"{c.ats}/{c.board_slug}" for c in found) or "Aucun board trouvé")
            return 0
        stats = discover(session, client, seed_names(), "liste_depart")
        print(f"{stats['probed']} entreprise(s) testée(s), {stats['boards']} board(s) trouvé(s)")
    return 0


def cmd_prefilter(args) -> int:
    from jobhunter.pipeline.prefilter import apply_all

    with SessionLocal() as session:
        s = apply_all(session)
    print(f"Pré-filtrage : {s['retenue']} retenue(s), {s['rejetee']} rejetée(s)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="jobhunter")
    sub = parser.add_subparsers(dest="command", required=True)
    c = sub.add_parser("collect", help="Collecter les offres")
    c.add_argument("source", nargs="?", default="all", choices=["all", *SOURCES])
    c.add_argument("--full", action="store_true", help="Ignorer la date de dernière collecte")
    d = sub.add_parser("discover", help="Chercher les job boards ATS d'entreprises")
    d.add_argument("--seed", action="store_true", help="Tester la liste de départ (défaut)")
    d.add_argument("--name", help="Tester une entreprise précise")
    sub.add_parser("prefilter", help="Réappliquer le pré-filtrage à toutes les offres")
    sub.add_parser("commute", help="Calculer les temps de trajet manquants (PRIM)")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s : %(message)s")
    return {
        "collect": cmd_collect,
        "discover": cmd_discover,
        "prefilter": cmd_prefilter,
        "commute": cmd_commute,
    }[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
