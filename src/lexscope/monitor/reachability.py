"""Controleert of elke bron antwoordt met de structuur waarop LexScope rekent.

Gebruik: python -m lexscope.monitor.reachability
"""

import csv
import io
import json
import re
import sys
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from lexscope.connectors import tweede_kamer
from lexscope.connectors.sru import check_diagnostics
from lexscope.http import SourceError, fetch
from lexscope.xmltools import parse_xml, texts

ZAAK_FIELDS = set(tweede_kamer.FIELDS["Zaak"].split(","))


@dataclass(frozen=True)
class Source:
    id: str
    name: str
    url: str
    params: dict[str, str]
    check: Callable[[bytes], None]


@dataclass(frozen=True)
class Result:
    source: Source
    error: str | None
    seconds: float


def check_tweede_kamer(body: bytes) -> None:
    try:
        rows = json.loads(body)["value"]
    except (ValueError, KeyError, TypeError) as exc:
        raise SourceError("geen OData-antwoord") from exc
    if not rows:
        raise SourceError("geen zaken ontvangen")
    if missing := ZAAK_FIELDS - rows[0].keys():
        raise SourceError(f"velden ontbreken: {', '.join(sorted(missing))}")


def check_sru(body: bytes, identifier: str) -> None:
    root = parse_xml(body)
    check_diagnostics(root)
    if not any(re.fullmatch(identifier, value) for value in texts(root, "identifier")):
        raise SourceError("verwachte identificatie ontbreekt")


def check_staatsblad(body: bytes) -> None:
    check_sru(body, r"stb-\d{4}-\d+")


def check_bwb(body: bytes) -> None:
    check_sru(body, r"BWB[A-Z]\d{7}")


def check_cellar(body: bytes) -> None:
    rows = list(csv.DictReader(io.StringIO(body.decode("utf-8", "replace"))))
    if not rows or not re.fullmatch(r"3\d{4}[RL]\d{4}", rows[0].get("celex") or ""):
        raise SourceError("verwacht CELEX-nummer ontbreekt")


SOURCES = (
    Source(
        "tweede-kamer",
        "Tweede Kamer (OData v5)",
        tweede_kamer.URL,
        {"$filter": "Soort eq 'Wetgeving' and Verwijderd eq false", "$top": "1"},
        check_tweede_kamer,
    ),
    Source(
        "officiele-publicaties",
        "Officiële publicaties (SRU)",
        "https://repository.overheid.nl/sru",
        {
            "operation": "searchRetrieve",
            "version": "2.0",
            "query": "c.product-area==officielepublicaties AND w.publicatienaam==Staatsblad",
            "maximumRecords": "1",
        },
        check_staatsblad,
    ),
    Source(
        "eu-cellar",
        "EU Publications Office (SPARQL)",
        "https://publications.europa.eu/webapi/rdf/sparql",
        {
            "format": "text/csv",
            "query": (
                "PREFIX cdm: <http://publications.europa.eu/ontology/cdm#> "
                "PREFIX xsd: <http://www.w3.org/2001/XMLSchema#> "
                'SELECT ?celex WHERE { ?w cdm:resource_legal_id_celex "32024R1689"^^xsd:string ; '
                "cdm:resource_legal_id_celex ?celex } LIMIT 1"
            ),
        },
        check_cellar,
    ),
    Source(
        "bwb",
        "Basiswettenbestand (SRU)",
        "https://zoekservice.overheid.nl/sru/Search",
        {
            "operation": "searchRetrieve",
            "version": "1.2",
            "x-connection": "BWB",
            "query": 'overheidbwb.bekendmaking=="stb-2026-27"',
            "maximumRecords": "1",
        },
        check_bwb,
    ),
)


def probe(source: Source, get=fetch) -> Result:
    start = time.monotonic()
    try:
        source.check(get(source.url, source.params))
        error = None
    except SourceError as exc:
        error = str(exc)
    return Result(source, error, time.monotonic() - start)


def main() -> int:
    with ThreadPoolExecutor(len(SOURCES)) as pool:
        results = list(pool.map(probe, SOURCES))
    for result in results:
        print(f"{result.source.name}: {result.error or 'in orde'} ({result.seconds:.1f} s)")
    return int(any(result.error for result in results))


if __name__ == "__main__":
    sys.exit(main())
