"""Wetsvoorstellen en voorhangzaken uit het Gegevensmagazijn van de Tweede Kamer (OData v5)."""

import json
import re
from collections.abc import Iterable
from datetime import date
from uuid import UUID

from lexscope.http import SourceError, fetch

URL = "https://gegevensmagazijn.tweedekamer.nl/OData/v5/Zaak"
PAGE_SIZE = 100  # De bron staat maximaal 250 toe.
KNOWN_BATCH = 25
BUDGET = "Begroting"

# Namen van personen worden bewust niet opgevraagd.
FIELDS = {
    "Zaak": "Id,Nummer,Soort,Titel,Citeertitel,Datum,Vergaderjaar,Afgedaan,GewijzigdOp",
    "Kamerstukdossier": "Id,Nummer,Toevoeging,Titel",
    "Document": "Id,Soort,Nummer,Ondernummer,Titel,Onderwerp,Datum",
    "Besluit": "Id,Soort,Tekst,Status",
    "Agendapunt": "Id",
    "Activiteit": "Id,Soort,Nummer,Datum,Status",
    "ZaakActor": "Id,Rol,Functie,Afkorting",
    "Commissie": "Id,NaamNL",
}
EXPAND = (
    "Kamerstukdossier($select={Kamerstukdossier}),"
    "Document($select={Document};$filter=Verwijderd eq false),"
    "Besluit($select={Besluit};$filter=Verwijderd eq false;$expand=Agendapunt($select={Agendapunt};"
    "$expand=Activiteit($select={Activiteit}))),"
    "ZaakActor($select={ZaakActor};$filter=Verwijderd eq false;"
    "$expand=Commissie($select={Commissie}))"
).format(**FIELDS)


BILL_PARTS = ("Kamerstukdossier", "Document", "Besluit", "ZaakActor")
VOORHANG_FIELDS = "Id,Nummer,Onderwerp,Voorhang,Termijn"
TREATY_ACT = "Rijkswet goedkeuring en bekendmaking verdragen"
VOORHANG_EXPAND = "Document($select=Soort,Nummer,Datum;$filter=Verwijderd eq false)"


def bills_filter(since: date) -> str:
    """Nieuw sinds `since`, nog open, of met een document sinds `since`."""
    moment = f"{since.isoformat()}T00:00:00Z"
    return (
        f"(Soort eq 'Wetgeving' or Soort eq 'Initiatiefwetgeving' or Soort eq '{BUDGET}') "
        "and Verwijderd eq false and "
        f"(Datum ge {moment} or Afgedaan eq false or Document/any(d:d/Datum ge {moment}))"
    )


def fetch_bills(since: date, *, known: Iterable[str] = (), get=fetch) -> list[dict]:
    """Haal alle wetsvoorstellen en begrotingen op, met stukken, besluiten en vergaderdata.

    `known` zijn zaken die al gevolgd worden. Zonder die lijst zou een ouder voorstel uit beeld
    raken zodra het is afgedaan.
    """
    bills = _fetch(bills_filter(since), get)
    missing = sorted(set(known) - bills.keys())
    for start in range(0, len(missing), KNOWN_BATCH):
        choice = ",".join(str(UUID(item)) for item in missing[start : start + KNOWN_BATCH])
        bills |= _fetch(f"Id in ({choice}) and Verwijderd eq false", get)
    return [bills[key] for key in sorted(bills)]


def fetch_voorhang(since: date, *, get=fetch) -> list[dict]:
    """Haal de zaken sinds `since` op waarbij de bron een voorhang of nahang noemt.

    Verdragen vallen af op hun soort, of op de verdragenwet als de brief een andere soort heeft.
    """
    selection = (
        "Voorhang ne null and Soort ne 'Verdrag' and Verwijderd eq false "
        f"and not contains(Voorhang,'{TREATY_ACT}') "
        f"and Datum ge {since.isoformat()}T00:00:00Z"
    )
    cases = _fetch(selection, get, VOORHANG_FIELDS, VOORHANG_EXPAND, ["Document"])
    return [cases[key] for key in sorted(cases)]


def _fetch(
    selection: str, get, select: str = FIELDS["Zaak"], expand: str = EXPAND, parts=BILL_PARTS
) -> dict[str, dict]:
    expected = {*select.split(","), *parts}
    bills: dict[str, dict] = {}
    skip = 0
    while True:
        body = get(
            URL,
            {
                "$filter": selection,
                "$select": select,
                "$expand": expand,
                "$orderby": "Id",
                "$count": "true",
                "$top": str(PAGE_SIZE),
                "$skip": str(skip),
            },
        )
        rows, total = _read_page(body, expected)
        bills.update((row["Id"], row) for row in rows)
        skip += len(rows)
        if skip >= total or not rows:
            break
    if len(bills) != total:
        raise SourceError(f"{len(bills)} zaken ontvangen, {total} verwacht")
    return bills


def _read_page(body: bytes, expected: set[str]) -> tuple[list[dict], int]:
    try:
        # Een los surrogaat, zoals \ud800, is geen geldige tekst en is niet op te slaan.
        text = json.dumps(json.loads(body), ensure_ascii=False)
        page = json.loads(re.sub("[\ud800-\udfff]", "\ufffd", text))
        rows, total = page["value"], page["@odata.count"]
    except (ValueError, KeyError, TypeError) as exc:
        raise SourceError("geen OData-antwoord") from exc
    for row in rows:
        if missing := expected - row.keys():
            raise SourceError(f"velden ontbreken: {', '.join(sorted(missing))}")
    return rows, total
