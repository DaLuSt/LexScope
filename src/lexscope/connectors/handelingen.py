"""De uitkomst uit de Handelingen van de Eerste Kamer, voor als haar brief niet te lezen is.

Elk stuk noemt in een link het dossier waarover het gaat, en de uitkomst in een vaste zin. In
alle andere gevallen is er geen uitkomst.
"""

import re
from xml.etree import ElementTree

from lexscope.connectors.sru import search
from lexscope.connectors.staatsblad import URL, required
from lexscope.connectors.tweede_kamer import BUDGET
from lexscope.http import SourceError, fetch
from lexscope.xmltools import find, parse_xml, texts

FILTER = (
    "c.product-area==officielepublicaties AND w.publicatienaam==Handelingen"
    ' AND dt.creator=="Eerste Kamer der Staten-Generaal"'
    " AND (w.subrubriek==Stemmingen OR w.subrubriek==Hamerstukken)"
)
ONE = re.compile(
    r"(?:Ik constateer dat (?:"
    r"dit wetsvoorstel met (?:algemene stemmen|\d+ stemmen voor en \d+ stemmen tegen) is"
    r"|de leden van de fracties? van [^.]+ voor dit wetsvoorstel hebben gestemd"
    r"(?: en de leden van de fracties? van [^.]+ ertegen)?, zodat het is"
    r")|Dit wetsvoorstel wordt zonder beraadslaging en zonder stemming) (aanvaard|verworpen)\."
)
SEVERAL = re.compile(
    r"Deze wetsvoorstellen worden zonder beraadslaging en zonder stemming (aanvaard)\."
)
MAX_FAILURES = 3
OUTCOMES = {"aanvaard": "aangenomen", "verworpen": "verworpen"}


def add_votes(bills: list[dict], previous: list[dict], *, get=fetch) -> None:
    """Zet bij voorstellen met alleen onleesbare brieven de `Handelingen` over het besluit.

    Een stuk dat al is gelezen, wordt niet opnieuw opgehaald. Lukt het ophalen niet, dan blijft
    staan wat al bekend was en probeert de volgende run het weer. Begrotingen doen niet mee: hun
    nummer is zonder toevoeging niet van één voorstel.
    """
    known = {bill["Id"]: bill["Handelingen"] for bill in previous if "Handelingen" in bill}
    pending: dict[str, dict] = {}
    for bill in bills:
        if bill["Id"] in known:
            bill["Handelingen"] = list(known[bill["Id"]])
        read = [item["Uitkomst"] for item in bill.get("Document", []) if "Uitkomst" in item]
        read += [item["Uitkomst"] for item in bill.get("Handelingen", [])]
        if read and not any(read) and bill.get("Soort") != BUDGET:
            pending |= dict.fromkeys(_numbers(bill), bill)
    if not pending:
        return
    wanted = " OR ".join(f'w.behandeldDossier=="{number}"' for number in pending)
    try:
        records = list(search(URL, {"version": "2.0"}, f"{FILTER} AND ({wanted})", get=get))
    except SourceError as exc:
        print(f"Handelingen van de Eerste Kamer: {exc}")
        return
    failures = 0
    for record in records:
        try:
            _read(record, pending, get)
        except SourceError as exc:
            print(f"Handelingen van de Eerste Kamer: {exc}")
            failures += 1
            if failures == MAX_FAILURES:
                break


def _numbers(bill: dict) -> list[str]:
    """Bij een Rijkswet noemt de bron het nummer met of zonder achtervoegsel."""
    chamber = bill["Kamerstukdossier"][0]
    number, suffix = str(chamber["Nummer"]), chamber["Toevoeging"]
    return [number, f"{number}-{suffix}"] if suffix else [number]


def _read(record: ElementTree.Element, pending: dict[str, dict], get) -> None:
    """Lees één stuk en zet het bij elk voorstel dat de zoekdienst erbij noemt."""
    identifier = required(record, "identifier")
    named = [pending[n] for n in texts(record, "behandeldDossier") if n in pending]
    bills = [
        bill
        for bill in {bill["Id"]: bill for bill in named}.values()
        if identifier not in [item["Id"] for item in bill.get("Handelingen", [])]
    ]
    files = [e.text for e in find(record, "itemUrl") if e.get("manifestation") == "xml"]
    if not bills or not files:
        return
    item = {
        "Id": identifier,
        "Datum": required(record, "datumVergadering"),
        "Url": required(record, "preferredUrl"),
    }
    xml = get(files[0], attempts=1)
    for bill in bills:
        result = outcome(xml, bill["Kamerstukdossier"][0]["Nummer"])
        bill.setdefault("Handelingen", []).append(item | {"Uitkomst": result})


def outcome(xml: bytes, number: int) -> str | None:
    root = parse_xml(xml)
    links = {
        link.get("doc", "") for part in find(root, "onderwerp") for link in find(part, "extref")
    }
    dossiers = {link for link in links if link.startswith("dossier/")}
    if f"dossier/{number}" not in dossiers:
        return None
    paragraphs = [" ".join("".join(item.itertext()).split()) for item in find(root, "al")]
    one, several = ([m[1] for p in paragraphs if (m := s.fullmatch(p))] for s in (ONE, SEVERAL))
    if len(one) + len(several) != 1 or (one and len(dossiers) > 1):
        return None
    return OUTCOMES[(one + several)[0]]
