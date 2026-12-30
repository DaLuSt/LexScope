"""Compacte gegevens waarmee de browser kan zoeken, filteren en de tijdlijn kan tonen."""

from lexscope.model import DateStatus
from lexscope.normalize import BUDGET
from lexscope.site import figures
from lexscope.site.sectors import Assignment
from lexscope.site.titles import without_opening

SEARCHABLE = ("kamerstuk", "staatsblad", "celex", "com", "procedure", "bwb", "zaak")
CUT = " …"  # Zo eindigt een titel die voor de lijst is afgekapt.


def index(
    records: list[dict],
    today: str,
    list_title,
    sectors: dict[str, list[Assignment]],
    language: str = "nl",
) -> list[dict]:
    """Eén rij per dossier, met de meest recente bovenaan. `language` is de taal van de pagina."""
    rows = []
    for record in records:
        row = {
            "id": record["id"],
            "herkomst": record["origin"],
            "type": record["kind"],
            "fase": record["status"]["phase"],
            "eerst": figures.started(record),
            "inwerking": figures.effect(record, today),
            "lijst": figures.selections(record, today),
            "laatst": _last(record, today),
            "titel": list_title(record),
        }
        if keys := [item.key for item in sectors[record["id"]]]:
            row["sector"] = keys
        ahead = [event for event in record["events"] if figures.is_ahead(event, today)]
        if ahead:
            row["volgend"] = min(event["date"] for event in ahead)
            # Is één stap op die dag vastgesteld, dan staat de datum vast.
            on_day = [e["date_status"] for e in ahead if e["date"] == row["volgend"]]
            if all(status == DateStatus.EXPECTED for status in on_day):
                row["verwacht"] = 1
        if record["language"] != language:
            row["taal"] = record["language"]
        rows.append(row)
    return sorted(rows, key=lambda row: (row["laatst"], row["id"]), reverse=True)


def summary(rows: list[dict]) -> list[dict]:
    """Hoeveel dossiers er per herkomst, type en sectoren zijn, zonder begrotingswetten.

    Mijn overzicht telt hiermee ook de dossiers die het niet laadt.
    """
    names = ("herkomst", "type", "sector")
    kept = [{n: row[n] for n in names if n in row} for row in rows if row["type"] != BUDGET]
    unique = [row for i, row in enumerate(kept) if row not in kept[:i]]
    return [row | {"aantal": kept.count(row)} for row in unique]


def texts(records: list[dict], short_title, list_title) -> dict[str, list]:
    """Per dossier `[nummers, titels]`: wat wel te vinden is, maar niet in de lijst staat."""
    found = {}
    for record in records:
        numbers = {n for kind in SEARCHABLE for n in record["identifiers"].get(kind, [])}
        numbers |= {document["id"] for document in record["documents"]}
        titles = [short_title(record), record["title"]]
        # Bij de EU is een andere titel die van het voorstel, en die is bijna gelijk.
        titles += record["alternative_titles"] if record["origin"] == "nl" else []
        language = record["language"] if record["origin"] == "eu" else ""
        found[record["id"]] = [sorted(numbers), other_titles(list_title(record), titles, language)]
    return found


def other_titles(listed: str, titles: list[str], language: str = "") -> list[str | list[str]]:
    """De titels waarin iets staat dat nog niet in de lijsttitel of een andere titel te vinden is.

    Begint een titel zoals de lijsttitel, dan staat er een lijst `[vervolg, aanhef]`. Het vervolg op
    een afgekapte lijsttitel begint precies waar die ophoudt: met een spatie, of midden in een woord
    met een streepje. De aanhef zijn de woorden die in een lijst zijn weggelaten, als die er zijn.
    """
    start = listed.removesuffix(CUT)
    known = list(dict.fromkeys(" ".join(title.split()) for title in titles))
    new = [
        title
        for title in known
        if title not in start and not any(title in other for other in known if other != title)
    ]
    return [_shortest(title, listed, start, language) for title in new]


def _shortest(title: str, listed: str, start: str, language: str) -> str | list[str]:
    kept, omitted = without_opening(title, language)
    if kept == listed or (start != listed and kept.startswith(start)):
        return [kept.removeprefix(start), *([omitted] if omitted else [])]
    return title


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
