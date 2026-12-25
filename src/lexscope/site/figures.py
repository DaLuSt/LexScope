"""De cijfers en lijsten op de website. Alles is uit de dossiers te herleiden."""

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

from lexscope.model import DateStatus, Phase
from lexscope.normalize import BUDGET

RECENT_DAYS = 30
SOON_DAYS = 90
YEAR_DAYS = 365

NL_PHASES = (
    *(Phase.SUBMITTED, Phase.TK_PENDING, Phase.TK_ADOPTED),
    *(Phase.EK_DECIDED, Phase.EK_ADOPTED),
)
EU_PHASES = (Phase.PROPOSED, Phase.EU_PENDING, Phase.PROVISIONAL, Phase.ADOPTED)
ACTIVE = {*NL_PHASES, *EU_PHASES}
# Na "aangenomen door de Tweede Kamer" ligt een voorstel bij de Eerste Kamer.
IN_PARLIAMENT = {
    *(Phase.SUBMITTED, Phase.TK_PENDING, Phase.TK_ADOPTED),
    *(Phase.EU_PENDING, Phase.PROVISIONAL),
}
STOPPED = {Phase.REJECTED, Phase.WITHDRAWN, Phase.ENDED}
PUBLICATION = {"gepubliceerd", "PUB_OJ"}
DIRECTIVE = re.compile(r"3\d{4}L")  # CELEX-nummer van een vastgestelde richtlijn
# Deze datums volgen uit de inhoud van de regeling en kunnen vóór het voorstel liggen.
CONTENT_DATES = {"in-werking", "toepassing", "omzettingstermijn", "einde-geldigheid"}

KINDS = {
    "wet": "Wetten",
    "rijkswet": "Rijkswetten",
    "amvb": "AMvB's",
    "rijks-amvb": "Rijks-AMvB's",
    "verordening": "Verordeningen",
    "richtlijn": "Richtlijnen",
}


FIGURES = {
    "actief": ("Actief", "nog geen bevestigde publicatie"),
    "nieuw": ("Nieuw", f"eerste datum in de afgelopen {RECENT_DAYS} dagen"),
    "parlement": (
        "In het parlement",
        "bij de Tweede of Eerste Kamer, of in behandeling bij de EU",
    ),
    "vastgesteld": ("Recent vastgesteld", f"gepubliceerd in de afgelopen {RECENT_DAYS} dagen"),
    "binnenkort": ("Binnenkort van kracht", f"geheel of deels, binnen {SOON_DAYS} dagen"),
    "termijn": ("Met omzettingstermijn", "EU-richtlijnen met een deadline die nog komt"),
}
EFFECTS = {
    "ja": "In werking",
    "deels": "Gedeeltelijk in werking",
    "toekomst": "Nog niet, datum bekend",
    "onbekend": "Nog niet, geen datum bekend",
    "verlopen": "Niet meer geldig",
    "nee": "Gaat niet door of beëindigd",
}
# Mijlpalen voor de tijdlijn. Alle andere stappen staan op de dossierpagina.
MILESTONES = {
    *("ingediend", "tk-aangenomen", "tk-verworpen", "ek-besluit", "gepubliceerd", "in-werking"),
    *("toepassing", "omzettingstermijn", "einde-geldigheid", "voorstel"),
    *("ADP_PROPLEG_byCOM", "ADP_byCOM", "ADP_R1_POS_byEP", "ADP_APPRGEN_byCONSIL"),
    *("ENDORSE_AGRPROV_COREPER_byCONSIL", "APR_R2_POS_CONSIL_byEP", "APR_R1_byCONSIL"),
    *("ADP_FRM_byCONSIL", "SIGN_byEP_CONSIL"),
}


@dataclass(frozen=True)
class Figure:
    key: str
    label: str
    value: int
    note: str


@dataclass(frozen=True)
class Item:
    """Een dossier op een lijst, met wat er op welke datum gebeurt."""

    record: dict
    day: str
    labels: list[str]
    date_status: str = DateStatus.ESTABLISHED


@dataclass(frozen=True)
class KindRow:
    origin: str
    label: str
    active: int
    new: int
    published: int
    share: float  # Lengte van de staaf, als percentage van de grootste.


def counted(records: Iterable[dict]) -> list[dict]:
    """Alles behalve begrotingswetten: die tellen nergens mee en staan in geen enkele tijdlijst."""
    return [record for record in records if record["kind"] != BUDGET]


def started(record: dict) -> str:
    """Datum van de eerste bekende stap. Een ingangsdatum telt alleen als er niets anders is."""
    dated = [event for event in record["events"] if event["date"]]
    steps = [event for event in dated if event["kind"] not in CONTENT_DATES]
    return min((event["date"] for event in steps or dated), default="")


def published(record: dict) -> str:
    return max(
        (e["date"] for e in record["events"] if e["kind"] in PUBLICATION and e["date"]), default=""
    )


def selections(record: dict, today: str) -> list[str]:
    """In welke kerncijfers dit dossier meetelt. Cijfer en lijst komen zo altijd overeen."""
    if record["kind"] == BUDGET:
        return []
    since, until = _shift(today, -RECENT_DAYS), _shift(today, SOON_DAYS)
    phase = record["status"]["phase"]
    tests = {
        "actief": phase in ACTIVE,
        "nieuw": since <= started(record) <= today,
        "parlement": phase in IN_PARLIAMENT,
        "vastgesteld": since <= published(record) <= today,
        "binnenkort": today < next_start(record, today) <= until,
        "termijn": max(record["transposition_deadlines"], default="") >= today,
    }
    return [name for name, applies in tests.items() if applies]


def key_figures(records: list[dict], today: str) -> list[Figure]:
    count = Counter(name for record in records for name in selections(record, today))
    return [Figure(key, label, count[key], note) for key, (label, note) in FIGURES.items()]


def next_start(record: dict, today: str) -> str:
    """De eerstvolgende ingangsdatum na vandaag, of leeg."""
    ahead = [
        event["date"]
        for event in record["events"]
        if event["kind"] == "in-werking" and event["date"] and event["date"] > today
    ]
    return min(ahead, default="")


def effect(record: dict, today: str) -> str:
    """Inwerkingtredingsstatus, voor het filter. Leeg als de bronnen er niets over zeggen."""
    phase = record["status"]["phase"]
    if _without_date(record):
        return ""
    if phase in {Phase.IN_FORCE, Phase.PARTLY_IN_FORCE, Phase.EXPIRED}:
        return {Phase.IN_FORCE: "ja", Phase.PARTLY_IN_FORCE: "deels"}.get(phase, "verlopen")
    if phase in STOPPED:
        return "nee"
    return "toekomst" if next_start(record, today) else "onbekend"


def _without_date(record: dict) -> bool:
    """Een begrotingswet in het Staatsblad geldt meestal al, maar geen bron geeft de datum."""
    return record["kind"] == BUDGET and record["status"]["phase"] == Phase.PUBLISHED


def recent(records: list[dict], today: str, days: int = RECENT_DAYS) -> list[Item]:
    """Gebeurtenissen tot en met vandaag, nieuwste eerst, per dossier en dag samengevoegd."""
    since = _shift(today, -days)
    items = [
        Item(record, day, labels)
        for record in counted(records)
        for day, labels in _by_day(record["events"]).items()
        if since <= day <= today
    ]
    return sorted(items, key=lambda item: (_days(item.day), item.record["id"]), reverse=True)


def new(records: list[dict], today: str) -> list[Item]:
    """Dossiers met hun eerste datum in de afgelopen dagen, nieuwste eerst."""
    found = [record for record in records if "nieuw" in selections(record, today)]
    items = [Item(r, started(r), _by_day(r["events"]).get(started(r), [])) for r in found]
    return sorted(items, key=lambda item: (item.day, item.record["id"]), reverse=True)


def upcoming(records: list[dict], today: str) -> list[Item]:
    """De eerstvolgende ingangsdatum per dossier, vroegste eerst."""
    items = []
    for record in counted(records):
        ahead = [
            event
            for event in record["events"]
            if event["kind"] == "in-werking" and event["date"] and event["date"] > today
        ]
        if ahead:
            event = min(ahead, key=lambda event: event["date"])
            rest = record["status"]["phase"] in {Phase.PARTLY_IN_FORCE, Phase.IN_FORCE}
            label = "Een volgend deel treedt in werking" if rest else "Treedt in werking"
            items.append(Item(record, event["date"], [label], event["date_status"]))
    return sorted(items, key=lambda item: (item.day, item.record["id"]))


def transposition(records: list[dict], today: str) -> dict[str, list[tuple[dict, str]]]:
    """Vastgestelde richtlijnen, elk met de eerstvolgende of anders de laatste uiterste datum."""
    found = {"komt": [], "voorbij": [], "onbekend": []}
    for record in records:
        if record["kind"] != "richtlijn":
            continue
        if not any(DIRECTIVE.match(number) for number in record["identifiers"].get("celex", [])):
            continue
        days = record["transposition_deadlines"]
        if ahead := [day for day in days if day >= today]:
            found["komt"].append((record, min(ahead)))
        else:
            found["voorbij" if days else "onbekend"].append((record, max(days, default="")))
    for name, rows in found.items():
        rows.sort(key=lambda row: (row[1], row[0]["id"]), reverse=name == "voorbij")
    return found


def consultations(items: list[dict], today: str) -> dict[str, list[dict]]:
    """Voorhangzaken naar hun einddatum. `today` is de dag waarop de lijst is opgehaald."""
    newest = sorted(items, key=lambda item: (item["date"], item["id"]), reverse=True)
    ending = sorted(items, key=lambda item: (item["end_date"] or "", item["id"]))
    found = {
        "loopt": [item for item in ending if item["end_date"] and item["end_date"] >= today],
        "onbekend": [item for item in newest if not item["end_date"]],
        "voorbij": [
            item for item in reversed(ending) if item["end_date"] and item["end_date"] < today
        ],
    }
    return {name: rows for name, rows in found.items() if rows or name != "onbekend"}


def phases(records: list[dict]) -> list[tuple[str, list[tuple[str, int]]]]:
    """Aantal lopende dossiers per fase, in de volgorde van de procedure."""
    count = Counter((record["origin"], record["status"]["phase"]) for record in counted(records))
    return [
        (origin, [(str(phase), count[origin, phase]) for phase in order])
        for origin, order in (("nl", NL_PHASES), ("eu", EU_PHASES))
    ]


def kinds(records: list[dict], today: str) -> list[KindRow]:
    """Vergelijking van Nederland en de EU per type regelgeving."""
    month, year = _shift(today, -RECENT_DAYS), _shift(today, -YEAR_DAYS)
    rows = []
    for kind, label in KINDS.items():
        own = [record for record in records if record["kind"] == kind]
        rows.append(
            (
                "eu" if kind in {"verordening", "richtlijn"} else "nl",
                label,
                sum(record["status"]["phase"] in ACTIVE for record in own),
                sum(month <= started(record) <= today for record in own),
                sum(year <= published(record) <= today for record in own),
            )
        )
    largest = max(row[-1] for row in rows) or 1
    return [KindRow(*row, share=round(100 * row[-1] / largest, 1)) for row in rows]


def steps(record: dict, today: str) -> list[tuple[str, Item | None]]:
    """De eerste, meest recente en eerstvolgende datum, als korte beschrijving."""
    past = {day: labels for day, labels in _by_day(record["events"]).items() if day <= today}
    ahead = [event for event in record["events"] if is_ahead(event, today)]
    found = []
    if past:
        first, last = started(record), max(past)
        if first in past and first != last:
            found.append(("Eerste datum", Item(record, first, past[first])))
        found.append(("Meest recent", Item(record, last, past[last])))
    if ahead:
        event = min(ahead, key=lambda event: event["date"])
        same = [
            e
            for e in ahead
            if (e["date"], e["date_status"]) == (event["date"], event["date_status"])
        ]
        labels = list(dict.fromkeys(e["label"] for e in same))
        found.append(("Hierna", Item(record, event["date"], labels, event["date_status"])))
    elif _without_date(record):
        pass  # De toelichting bij de status zegt al dat de datum niet bekend is.
    elif record["status"]["phase"] in {*ACTIVE, Phase.PUBLISHED, Phase.PARTLY_IN_FORCE}:
        found.append(("Hierna", None))
    return found


def is_ahead(event: dict, today: str) -> bool:
    """Nog te komen. Een verwachte datum van vandaag is nog niet bevestigd en telt dus mee."""
    if not event["date"]:
        return False
    return event["date"] > today or (
        event["date"] == today and event["date_status"] == DateStatus.EXPECTED
    )


def _by_day(events: list[dict]) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for event in events:
        if event["date"] and event["date_status"] == DateStatus.ESTABLISHED:
            labels = found.setdefault(event["date"], [])
            if event["label"] not in labels:
                labels.append(event["label"])
    return found


def _shift(day: str, days: int) -> str:
    return (date.fromisoformat(day) + timedelta(days=days)).isoformat()


def _days(day: str) -> int:
    return date.fromisoformat(day).toordinal()
