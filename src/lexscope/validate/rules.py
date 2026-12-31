"""Regels voor een geloofwaardige levensloop van een dossier."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date

from lexscope.model import DateStatus, Phase
from lexscope.normalize.europe import ADOPTION, COUNCIL_APPROVES, PROVISIONAL
from lexscope.normalize.netherlands import DECREES
from lexscope.normalize.texts import GAZETTE_ADVICE
from lexscope.validate import schema

UNIQUE = ("staatsblad", "zaak", "celex", "kamerstuk")
# Deze datums staan officieel vast, ook als ze in de toekomst liggen.
FIXED_AHEAD = {"in-werking", "toepassing", "omzettingstermijn", "einde-geldigheid"}
IN_FORCE = {Phase.IN_FORCE, Phase.PARTLY_IN_FORCE}


@dataclass(frozen=True)
class Problem:
    dossier: str
    message: str
    blocking: bool = True


def check(records: list[dict], today: str) -> list[Problem]:
    problems = []
    for record in records:
        found = schema.errors(record) or _logic(record, today)
        # Een dossier dat in de bron ontbreekt, houden we zoals het was. Een verlopen verwachting
        # daarin mag de publicatie van de andere dossiers niet tegenhouden.
        blocking = not record.get("missing_checks")
        problems += [Problem(record.get("id", "?"), message, blocking) for message in found]
        if not found:
            problems += [Problem(record["id"], m, blocking=False) for m in _order(record)]
    return problems + _duplicates(records)


def check_voorhang(items: list[dict], today: str) -> list[str]:
    """Controleer de lijst met voorhangzaken. Elke melding houdt de nieuwe lijst tegen."""
    found = []
    count = Counter(item["id"] for item in items)
    found += [f"{key} komt vaker voor" for key, number in count.items() if number > 1]
    for item in items:
        problems = schema.errors(item, schema.VOORHANG_VALIDATOR) or _voorhang_logic(item, today)
        found += [f"{item['id']}: {problem}" for problem in problems]
    return found


def _voorhang_logic(item: dict, today: str) -> list[str]:
    try:
        for day in filter(None, (item["date"], item["end_date"])):
            date.fromisoformat(day)
    except ValueError as exc:
        return [f"ongeldige datum: {exc}"]
    found = []
    if item["date"] > today:
        found.append("brief ligt in de toekomst")
    if item["end_date"] and item["end_date"] < item["date"]:
        found.append("einddatum ligt vóór de brief")
    return found


def check_eu_rules(items: list[dict]) -> list[str]:
    """Controleer de uitvoeringsregels van de EU. Elke melding houdt de nieuwe lijst tegen."""
    count = Counter(item["id"] for item in items)
    found = [f"{key} komt vaker voor" for key, number in count.items() if number > 1]
    for item in items:
        problems = schema.errors(item, schema.EU_RULE_VALIDATOR)
        if not problems:
            days = [item["published"], *(entry["date"] for entry in item["dates"])]
            try:
                for day in filter(None, days):
                    date.fromisoformat(day)
            except ValueError as exc:
                problems = [f"ongeldige datum: {exc}"]
        found += [f"{item['id']}: {problem}" for problem in problems]
    return found


def _logic(record: dict, today: str) -> list[str]:
    try:
        for day in _all_dates(record):
            date.fromisoformat(day)
    except ValueError as exc:
        return [f"ongeldige datum: {exc}"]

    found = []
    events, status = record["events"], record["status"]
    phase = status["phase"]
    kinds = {event["kind"] for event in events}
    for event in events:
        name = f"{event['kind']} op {event['date']}"
        if (event["date"] is None) != (event["date_status"] == DateStatus.UNKNOWN):
            found.append(f"{name}: datum en datumstatus passen niet bij elkaar")
        elif event["date_status"] == DateStatus.EXPECTED and event["date"] < today:
            found.append(f"{name}: verwachte datum ligt in het verleden")
        elif (
            event["date_status"] == DateStatus.ESTABLISHED
            and event["date"] > today
            and event["kind"] not in FIXED_AHEAD
        ):
            found.append(f"{name}: toekomstige datum gepresenteerd als vaststaand")

    if status["date"] and status["date"] > today:
        found.append("statusdatum ligt in de toekomst")
    reached = [e for e in events if e["kind"] == "in-werking" and e["date"] and e["date"] <= today]
    if phase in IN_FORCE and not reached:
        found.append("in werking zonder bereikte ingangsdatum")
    if phase == Phase.PUBLISHED and reached:
        found.append("gepubliceerd, terwijl een ingangsdatum al bereikt is")
    if phase in IN_FORCE | {Phase.PUBLISHED} and not kinds & {"gepubliceerd", "PUB_OJ"}:
        found.append("geldende wetgeving zonder publicatie")
    if phase == Phase.ADOPTED and not (
        kinds & (ADOPTION | {COUNCIL_APPROVES}) or status["uncertainty"]
    ):
        found.append("vastgesteld zonder gebeurtenis die dat onderbouwt")
    if phase == Phase.PROVISIONAL and not any(PROVISIONAL.match(kind) for kind in kinds):
        found.append("voorlopig akkoord zonder gebeurtenis die dat onderbouwt")
    for relation in record["relations"]:
        if relation["kind"] == "nederlandse-omzetting" and record["kind"] != "richtlijn":
            found.append("Nederlandse omzetting bij iets anders dan een richtlijn")
        if relation["kind"] == "grondslag" and record["kind"] not in DECREES.values():
            found.append("wettelijke grondslag bij iets anders dan een AMvB")
    for document in record["documents"]:
        if document["kind"] != GAZETTE_ADVICE:
            continue
        if record["kind"] not in DECREES.values():
            found.append("advies uit de Staatscourant bij iets anders dan een AMvB")
        if not document["id"].startswith("stcrt-"):
            found.append(
                f"advies uit de Staatscourant zonder Staatscourantnummer: {document['id']}"
            )
    if not record["id"].startswith(record["origin"]):
        found.append("herkomst past niet bij het ID")
    return found


def _all_dates(record: dict) -> list[str]:
    values = [event["date"] for event in record["events"]]
    values += [document["date"] for document in record["documents"]]
    values += [relation.get("date") for relation in record["relations"]]
    values += [record["status"]["date"], *record["transposition_deadlines"]]
    return [value for value in values if value]


def _order(record: dict) -> list[str]:
    """Ongebruikelijke volgorde. Dat komt echt voor en houdt publicatie dus niet tegen."""
    first: dict[str, str] = {}
    for event in record["events"]:
        if event["date"]:
            first.setdefault(event["kind"], event["date"])
    pairs = (
        ("ingediend", "tk-aangenomen"),
        ("ingediend", "gepubliceerd"),
        ("ondertekend", "gepubliceerd"),
        ("vastgesteld", "gepubliceerd"),
    )
    return [
        f"{later} ({first[later]}) ligt vóór {earlier} ({first[earlier]})"
        for earlier, later in pairs
        if earlier in first and later in first and first[later] < first[earlier]
    ]


def _duplicates(records: list[dict]) -> list[Problem]:
    """Een dossier dat in de bron ontbreekt, kan daar een nieuw ID hebben. Dat blokkeert niet."""
    missing = {record.get("id", "?") for record in records if record.get("missing_checks")}
    seen: dict[tuple[str, str], list[str]] = defaultdict(list)
    for record in records:
        seen["id", record.get("id", "?")].append(record.get("id", "?"))
        for kind in UNIQUE:
            for value in record.get("identifiers", {}).get(kind, []):
                key = value.partition(" ")[0]  # Zonder toevoeging bij een rijkswet: "(R2193)".
                seen[kind, key].append(record.get("id", "?"))
    return [
        Problem(
            owners[0],
            f"{kind} {value} komt vaker voor: {', '.join(owners)}",
            blocking=missing.isdisjoint(owners),
        )
        for (kind, value), owners in seen.items()
        if len(owners) > 1
    ]
