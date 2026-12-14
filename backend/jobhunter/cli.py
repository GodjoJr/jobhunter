"""CLI hôte `jobhunter` : `jobhunter collect france-travail [--full]`."""

import argparse
import logging
import sys

from jobhunter.core.db import SessionLocal

SOURCES = {"france-travail": "france_travail"}


def _connector_factory(source_id: str):
    if source_id == "france_travail":
        from jobhunter.connectors.france_travail import FranceTravailConnector

        return lambda config: FranceTravailConnector(config=config)
    raise ValueError(source_id)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="jobhunter")
    sub = parser.add_subparsers(dest="command", required=True)
    c = sub.add_parser("collect", help="Collecter les offres d'une source")
    c.add_argument("source", choices=sorted(SOURCES))
    c.add_argument(
        "--full", action="store_true", help="Ignorer la date de dernière collecte (31 j)"
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s : %(message)s")

    from jobhunter.pipeline.collect import collect

    source_id = SOURCES[args.source]
    with SessionLocal() as session:
        run = collect(session, _connector_factory(source_id), source_id, full=args.full)
        s = run.stats
        print(f"Collecte {args.source} : {run.state}")
        print(
            f"  reçues {s.get('fetched', 0)} · nouvelles {s.get('created', 0)} · "
            f"regroupées {s.get('grouped', 0)} · doublons exacts {s.get('merged', 0)} · "
            f"mises à jour {s.get('updated', 0)} · inchangées {s.get('unchanged', 0)} · "
            f"erreurs {s.get('errors', 0)}"
        )
        if run.error:
            print(f"  erreur : {run.error}", file=sys.stderr)
        return 0 if run.state in ("success", "partial") else 1


if __name__ == "__main__":
    sys.exit(main())
