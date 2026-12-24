"""Inwerkingtredingsdatums en dossiernummers uit het Basiswettenbestand (BWB).

Eén publicatie kan regelingen op verschillende datums wijzigen. Voor een volledig beeld
zijn dus de gegevens van alle geraakte regelingen nodig, niet alleen van de eerste.
"""

import io
import re
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from xml.etree import ElementTree

from lexscope.connectors.sru import search
from lexscope.http import SourceError, fetch
from lexscope.xmltools import find, local, refuse_dtd, texts

SEARCH_URL = "https://zoekservice.overheid.nl/sru/Search"
FILE_URL = "https://repository.officiele-overheidspublicaties.nl/bwb/{0}/{0}.WTI"
WORKERS = 4


def fetch_regulations(publication: str, *, page_size: int = 1000, get=fetch) -> list[str]:
    """Geef de regelingen die `publication` (zoals `stb-2026-27`) invoert of wijzigt.

    Verbeterbladen en losse bijlagen hebben een achtervoegsel, zoals `stb-2025-188-n1`.
    """
    if not re.fullmatch(r"stb-\d{4}-\d+(-[a-z]\d+)?", publication):
        raise ValueError(f"geen Staatsbladnummer: {publication}")
    query = f'overheidbwb.bekendmaking=="{publication}"'
    params = {"version": "1.2", "x-connection": "BWB"}
    found: set[str] = set()
    for record in search(SEARCH_URL, params, query, page_size=page_size, get=get):
        found.update(texts(record, "identifier"))
    return sorted(found)


def fetch_changes(regulation: str, *, get=fetch) -> list[dict]:
    """Geef per publicatie de wijzigingen van deze regeling.

    `date` is None als de ingangsdatum nog niet bekend is. `dossiers` bevat het Kamerstukdossier
    waaruit de publicatie voortkomt; het Staatsblad noemt soms ook andere dossiers.
    """
    if not re.fullmatch(r"BWB[A-Z]\d{7}", regulation):
        raise ValueError(f"geen BWB-nummer: {regulation}")
    body = get(FILE_URL.format(regulation), None)
    refuse_dtd(body)
    changes: set[tuple] = set()
    seen_root = False
    try:
        for _, element in ElementTree.iterparse(io.BytesIO(body)):
            if local(element) == "datum":
                changes.update(_read_date(element))
                element.clear()  # Bestanden lopen op tot 59 MB.
            seen_root = local(element) == "wetstechnische-informatie"
    except ElementTree.ParseError as exc:
        raise SourceError(f"ongeldige XML: {exc}") from exc
    if not seen_root:
        raise SourceError("geen wetstechnische informatie")
    return [
        {
            "publication": publication,
            "date": day or None,
            "change": change,
            "commencement": list(orders),
            "dossiers": list(dossiers),
        }
        for publication, day, change, orders, dossiers in sorted(changes)
    ]


def _read_date(element: ElementTree.Element) -> Iterable[tuple]:
    # Op één datum kunnen losse wijzigingen samenkomen, elk met een eigen besluit.
    for details in find(element, "details"):
        change = next(iter(texts(details, "betreft")), "")
        orders = tuple(sorted(_publications(details, "inwerkingtreding")))
        for publication, dossiers in _publications(details, "ontstaansbron").items():
            yield publication, element.get("waarde", ""), change, orders, dossiers


def _publications(element: ElementTree.Element, role: str) -> dict[str, tuple[str, ...]]:
    """Geef per publicatie in deze rol de bijbehorende dossiernummers."""
    found: dict[str, set[str]] = {}
    for part in find(element, role):
        for source in find(part, "bron"):
            for notice in find(source, "bekendmaking"):
                if identifier := notice.get("urlidentifier"):
                    dossiers = filter(None, texts(source, "dossiernummer"))
                    found.setdefault(identifier, set()).update(dossiers)
    return {identifier: tuple(sorted(dossiers)) for identifier, dossiers in found.items()}


def fetch_all(publications: Iterable[str], *, get=fetch) -> dict:
    """Zoek de regelingen bij alle publicaties en lees elke regeling één keer."""
    wanted = sorted(set(publications))
    with ThreadPoolExecutor(WORKERS) as pool:
        found = pool.map(lambda item: fetch_regulations(item, get=get), wanted)
        regulations = dict(zip(wanted, found, strict=True))
        unique = sorted({item for items in regulations.values() for item in items})
        changes = dict(
            zip(unique, pool.map(lambda x: fetch_changes(x, get=get), unique), strict=True)
        )
    relevant = set(wanted)
    return {
        "regulations": regulations,
        "changes": {
            regulation: kept
            for regulation, items in changes.items()
            if (kept := [c for c in items if c["publication"] in relevant])
        },
    }
