"""Zoeken via SRU, zoals overheid.nl het aanbiedt."""

from collections.abc import Iterator
from xml.etree import ElementTree

from lexscope.http import SourceError, fetch
from lexscope.xmltools import find, parse_xml, texts


def check_diagnostics(root: ElementTree.Element) -> None:
    """Bij een onbruikbaar filter geeft de dienst alles terug, met alleen een melding erbij."""
    if any(True for _ in find(root, "diagnostic")):
        raise SourceError(f"diagnostische melding: {' '.join(texts(root, 'message'))}".strip())


def search(
    url: str, params: dict[str, str], query: str, *, page_size: int = 1000, get=fetch
) -> Iterator[ElementTree.Element]:
    """Geef alle records. Klopt het aantal niet met het totaal van de bron, dan volgt een fout."""
    received = 0
    while True:
        page = {
            "operation": "searchRetrieve",
            **params,
            "query": query,
            "startRecord": str(received + 1),
            "maximumRecords": str(page_size),
        }
        root = parse_xml(get(url, page))
        check_diagnostics(root)
        try:
            total = int(texts(root, "numberOfRecords")[0])
        except (IndexError, ValueError) as exc:
            raise SourceError("aantal resultaten ontbreekt") from exc
        records = list(find(root, "recordData"))
        yield from records
        received += len(records)
        if received >= total or not records:
            break
    if received != total:
        raise SourceError(f"{received} records ontvangen, {total} verwacht")
