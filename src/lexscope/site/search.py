"""Compacte gegevens waarmee de browser kan zoeken, filteren en de tijdlijn kan tonen."""

from lexscope.model import DateStatus
from lexscope.site import figures
from lexscope.site.sectors import Assignment

SEARCHABLE = ("kamerstuk", "staatsblad", "celex", "com", "procedure", "bwb", "zaak")


def index(
    records: list[dict],
    today: str,
    short_title,
    list_title,
    sectors: dict[str, list[Assignment]],
    language: str = "nl",
) -> list[dict]:
    """Eén rij per dossier, met de meest recente bovenaan. `language` is de taal van de pagina."""
    rows = []
    for record in records:
        numbers = [n for kind in SEARCHABLE for n in record["identifiers"].get(kind, [])]
        numbers += [document["id"] for document in record["documents"]]
        row = {
            "id": record["id"],
            "herkomst": record["origin"],
            "type": record["kind"],
            "fase": record["status"]["phase"],
            "jaar": figures.started(record)[:4],
            "inwerking": figures.effect(record, today),
            "lijst": figures.selections(record, today),
            "laatst": _last(record, today),
            "titel": list_title(record),
            "nummers": sorted(set(numbers)),
        }
        if keys := [item.key for item in sectors[record["id"]]]:
            row["sector"] = keys
        # Andere titels zijn wel te vinden, maar staan niet in de lijst. Bij de EU is dat alleen
        # de titel van het voorstel, die bijna gelijk is.
        others = [short_title(record), record["title"]]
        others += record["alternative_titles"] if record["origin"] == "nl" else []
        if others := [title for title in dict.fromkeys(others) if title != row["titel"]]:
            row["ook"] = others
        if record["language"] != language:
            row["taal"] = record["language"]
        rows.append(row)
    return sorted(rows, key=lambda row: (row["laatst"], row["id"]), reverse=True)


def timeline(records: list[dict], dutch: frozenset[str] = frozenset()) -> dict:
    """Gebeurtenissen als [datum, dossier, naam, verwacht], met dossiers en namen als verwijzing.

    Alleen mijlpalen, en alles met een verwachte datum, zoals een gepland debat. Zonder
    begrotingswetten. Namen uit `dutch` staan apart: op een Engelse pagina horen die bij een andere
    taal.
    """
    ids, labels = {}, {}
    rows, foreign = set(), set()
    for record in figures.counted(records):
        for event in record["events"]:
            expected = event["date_status"] == DateStatus.EXPECTED
            if event["date"] and (expected or event["kind"] in figures.MILESTONES):
                dossier = ids.setdefault(record["id"], len(ids))
                label = labels.setdefault(event["label"].partition(" (stb-")[0], len(labels))
                rows.add((event["date"], dossier, label, int(expected)))
                if event["label"] in dutch:
                    foreign.add(label)
    found = {"dossiers": list(ids), "namen": list(labels), "gebeurtenissen": sorted(rows)}
    return found | ({"nederlands": sorted(foreign)} if foreign else {})


def _last(record: dict, today: str) -> str:
    """De meest recente datum tot en met vandaag, of leeg."""
    return max(
        (e["date"] for e in record["events"] if e["date"] and not figures.is_ahead(e, today)),
        default="",
    )
