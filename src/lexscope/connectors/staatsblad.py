"""Staatsbladpublicaties uit de officiële publicaties van overheid.nl."""

from datetime import date
from functools import partial
from xml.etree import ElementTree

from lexscope.connectors.sru import search
from lexscope.http import SourceError, fetch
from lexscope.xmltools import texts

URL = "https://repository.overheid.nl/sru"

# Naam in LexScope -> element in de bron.
REQUIRED = {
    "id": "identifier",
    "title": "title",
    "type": "type",
    "creator": "creator",
    "published": "issued",
    "modified": "modified",
    "url": "preferredUrl",
}
OPTIONAL = {"signed": "datumOndertekening", "alternative_title": "alternative"}
REPEATED = {
    "subjects": "subject",
    "dossiers": "behandeldDossier",
    "legal_basis": "source",
    "advice": "adviesRvs",
    "replaces": "replaces",
}

# Het gaat om weinig aanvragen, en de bron reageert soms een paar minuten niet.
fetch_patiently = partial(fetch, attempts=6)


def fetch_publications(
    since: date, *, modified_since: date | None = None, page_size: int = 1000, get=fetch_patiently
) -> list[dict]:
    """Haal publicaties sinds `since` op, eventueel alleen wat sinds `modified_since` wijzigde."""
    query = (
        "c.product-area==officielepublicaties AND w.publicatienaam==Staatsblad "
        f"AND dt.date>={since.isoformat()}"
    )
    if modified_since:
        query += f" AND dt.modified>={modified_since.isoformat()}"
    records = [
        _read(record)
        for record in search(URL, {"version": "2.0"}, query, page_size=page_size, get=get)
    ]
    if len({record["id"] for record in records}) != len(records):
        raise SourceError("dubbele publicaties ontvangen")
    return sorted(records, key=lambda record: record["id"])


def _read(record: ElementTree.Element) -> dict:
    result: dict = {}
    for name, element in REQUIRED.items():
        values = texts(record, element)
        if not values or not values[0]:
            raise SourceError(f"veld ontbreekt: {element}")
        result[name] = values[0]
    for name, element in OPTIONAL.items():
        result[name] = next(iter(texts(record, element)), None)
    for name, element in REPEATED.items():
        result[name] = texts(record, element)
    return result
