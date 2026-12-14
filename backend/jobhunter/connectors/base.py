from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from jobhunter.pipeline.ingest import OfferInput


@dataclass
class RawOffer:
    source_offer_id: str
    payload: dict
    offer: OfferInput


class ConnectorError(Exception):
    """Erreur de source : enregistrée dans collection_error, n'interrompt pas les autres sources."""


class Connector(Protocol):
    id: str

    def fetch(self, since: datetime | None) -> Iterator[RawOffer]: ...
