"""Staatsbladpublicaties, en adviezen van de Raad van State, uit de officiële publicaties."""

import re
from collections.abc import Iterable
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

BATCH = 50  # Dossiernummers per aanvraag
ADVICE = "advice_documents"
ADVICE_TYPE = "advies Raad van State"
# Een advies heeft geen `issued`. `available` is de dag waarop het in de Staatscourant verscheen.
ADVICE_FIELDS = {
    "id": "identifier",
    "title": "title",
    "published": "available",
    "url": "preferredUrl",
}

# Het gaat om weinig aanvragen, en de bron reageert soms een paar minuten niet.
fetch_patiently = partial(fetch, attempts=6)


def fetch_publications(
    since: date, *, modified_since: date | None = None, page_size: int = 1000, get=fetch_patiently
) -> list[dict]:
    """Haal publicaties sinds `since` op, eventueel alleen wat sinds `modified_since` wijzigde."""
    query = _query("Staatsblad", since)
    if modified_since:
        query += f" AND dt.modified>={modified_since.isoformat()}"
    records = [
        _read(record)
        for record in search(URL, {"version": "2.0"}, query, page_size=page_size, get=get)
    ]
    if len({record["id"] for record in records}) != len(records):
        raise SourceError("dubbele publicaties ontvangen")
    return sorted(records, key=lambda record: record["id"])


def fetch_earlier(numbers: Iterable[str], since: date, *, get=fetch_patiently) -> list[dict]:
    """Publicaties van vóór `since` die een van deze Kamerstukdossiers noemen.

    Een voorstel dat LexScope nog volgt, kan toen al een wet zijn geworden. Zonder die publicatie
    lijkt het nog te lopen. `earlier` zegt dat ze alleen bij een bekend voorstel meetelt.
    De bron vergelijkt letterlijk, en schrijft een nummer soms als `kst-36560-XVI` of `37035;XV`.
    """
    spellings = ((n, f"kst-{n}", n.replace("-", ";")) for n in numbers)
    wanted = sorted({number for group in spellings for number in group})
    found = {}
    for start in range(0, len(wanted), BATCH):
        named = " OR ".join(
            f'w.behandeldDossier=="{number}"' for number in wanted[start : start + BATCH]
        )
        query = f"{_scope('Staatsblad')} AND dt.date<{since.isoformat()} AND ({named})"
        for record in search(URL, {"version": "2.0"}, query, get=get):
            item = _read(record)
            found[item["id"]] = item | {"earlier": True}
    return [found[key] for key in sorted(found)]


def add_advice(publications: list[dict], previous: list[dict], since: date, *, get=fetch) -> None:
    """Zet bij elke publicatie de adviezen van de Raad van State met hetzelfde adviesnummer.

    Ze staan los in de Staatscourant, vaak pas na het Staatsblad. Lukt het ophalen niet, dan
    blijven de vorige adviezen staan. Een publicatie zonder het veld is nooit opgezocht.
    """
    try:
        found = _fetch_advice(since, get)
    except SourceError as exc:
        print(f"adviezen van de Raad van State: {exc}")
        known = {item["id"]: item[ADVICE] for item in previous if ADVICE in item}
        for item in publications:
            if item["id"] in known:
                item[ADVICE] = known[item["id"]]
        return
    for item in publications:
        item[ADVICE] = [
            {name: advice[name] for name in ("id", "title", "published", "url")}
            for advice in found
            if set(advice["numbers"]) & set(item["advice"]) and not _conflict(advice, item)
        ]


def _fetch_advice(since: date, get) -> list[dict]:
    query = _query("Staatscourant", since, f'dt.type=="{ADVICE_TYPE}"')
    found = []
    for record in search(URL, {"version": "2.0"}, query, get=get):
        item = {name: required(record, element) for name, element in ADVICE_FIELDS.items()}
        item |= {"numbers": texts(record, "adviesRvs")}
        found.append(item | {"dossiers": texts(record, "behandeldDossier")})
    if not found:
        raise SourceError("geen records ontvangen")
    return sorted(found, key=lambda item: (item["published"], item["id"]))


def _conflict(advice: dict, publication: dict) -> bool:
    """Een ministerie vult soms een verkeerd adviesnummer in.

    Dat blijkt als beide publicaties Kamerstukken noemen, maar geen enkel gezamenlijk dossier.
    """
    ours, theirs = (
        {re.split("[;-]", number)[0] for number in item["dossiers"]}
        for item in (publication, advice)
    )
    return bool(ours and theirs) and ours.isdisjoint(theirs)


def _query(name: str, since: date, *more: str) -> str:
    return " AND ".join((_scope(name), *more, f"dt.date>={since.isoformat()}"))


def _scope(name: str) -> str:
    return f"c.product-area==officielepublicaties AND w.publicatienaam=={name}"


def required(record: ElementTree.Element, element: str) -> str:
    values = texts(record, element)
    if not values or not values[0]:
        raise SourceError(f"veld ontbreekt: {element}")
    return values[0]


def _read(record: ElementTree.Element) -> dict:
    result: dict = {name: required(record, element) for name, element in REQUIRED.items()}
    for name, element in OPTIONAL.items():
        result[name] = next(iter(texts(record, element)), None)
    for name, element in REPEATED.items():
        result[name] = texts(record, element)
    return result
