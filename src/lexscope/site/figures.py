"""De cijfers en lijsten op de website. Alles is uit de dossiers te herleiden."""

import re
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, timedelta
from itertools import groupby

from lexscope.model import DateStatus, Phase
from lexscope.normalize import BUDGET
from lexscope.normalize import texts as record_texts
from lexscope.site import texts
from lexscope.site.texts import Translate, translated

RECENT_DAYS = 30
SOON_DAYS = 90
YEAR_DAYS = 365
OLD_YEARS = 2
QUIET_YEARS = 15
REPEATED = 3  # Zo vaak achter elkaar dezelfde stap wordt één regel op de tijdlijn.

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
CLOSED = {Phase.IN_FORCE, Phase.EXPIRED, *STOPPED}
PUBLICATION = {"gepubliceerd", "PUB_OJ"}
TRANSPOSITION = "nederlandse-omzetting"
ENDS_WITH_DATE = re.compile(r"\d{4}-\d{2}-\d{2}$")
DIRECTIVE = re.compile(r"3\d{4}L")  # CELEX-nummer van een vastgestelde richtlijn
# Deze datums volgen uit de inhoud van de regeling en kunnen vóór het voorstel liggen.
CONTENT_DATES = {"in-werking", "toepassing", "omzettingstermijn", "einde-geldigheid"}
# Mijlpalen voor de tijdlijn. Alle andere stappen staan op de dossierpagina.
MILESTONES = {
    *("ingediend", "tk-aangenomen", "tk-verworpen", "ek-besluit", "ingetrokken"),
    *("gepubliceerd", "in-werking"),
    *("toepassing", "omzettingstermijn", "einde-geldigheid", "voorstel"),
    *("ADP_PROPLEG_byCOM", "ADP_byCOM", "ADP_R1_POS_byEP", "ADP_APPRGEN_byCONSIL"),
    *("ENDORSE_AGRPROV_COREPER_byCONSIL", "APR_R2_POS_CONSIL_byEP", "APR_R1_byCONSIL"),
    *("ADP_FRM_byCONSIL", "SIGN_byEP_CONSIL"),
}

# Soort datum van een uitvoeringsregel, en of die voor een deel van de regel geldt.
RULE_DATES = {
    ("in_force", False): record_texts.IN_FORCE,
    ("in_force", True): record_texts.IN_FORCE_PARTLY,
    ("application", False): record_texts.APPLICABLE,
    ("application", True): record_texts.APPLICABLE_PARTLY,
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
    earlier: list[tuple[str, list[str]]] = field(default_factory=list)  # Nieuwste eerst

    @property
    def size(self) -> int:
        """Op hoeveel datums er iets gebeurde."""
        return 1 + len(self.earlier)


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


def _transposed(record: dict) -> list[str]:
    """De datums bij de Nederlandse omzetting. De bron zet die achteraan: "Staatsblad, 60, …"."""
    notes = [item["note"] for item in record["relations"] if item["kind"] == TRANSPOSITION]
    return [found[0] for note in notes if (found := ENDS_WITH_DATE.search(note))]


def _dates(record: dict) -> list[str]:
    """Van alles wat er gebeurde of komt: stappen, documenten, termijnen en omzettingen."""
    dated = [item["date"] for item in record["events"] + record["documents"] if item["date"]]
    return dated + record["transposition_deadlines"] + _transposed(record)


def older(record: dict, today: str) -> bool:
    """Afgerond, en alle datums liggen meer dan 24 maanden terug. De website laadt die apart.

    Zo'n dossier zit nooit in een kerncijfer of een lijst met recente of komende datums. Zonder
    datum bij de status is niet bekend wanneer het is afgerond, en blijft het gewoon zichtbaar.
    """
    status = record["status"]
    return (
        (status["phase"] in CLOSED or _without_date(record))
        and any(event["date"] for event in record["events"])
        and bool(status["date"])
        and max(_dates(record)) < _years_ago(today, OLD_YEARS)
    )


def quiet(record: dict, today: str) -> bool:
    """Alle datums liggen meer dan 15 jaar terug, ook als het voorstel officieel nog openstaat.

    Zo'n dossier staat in geen lijst of telling. Zonder datum is niet bekend hoelang het stilstaat.
    """
    dates = _dates(record)
    return bool(dates) and max(dates) < _years_ago(today, QUIET_YEARS)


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


def names(translate: Translate = str) -> dict[str, tuple[str, str]]:
    """Per kerncijfer de naam en de toelichting."""
    days = {"recent": RECENT_DAYS, "binnenkort": SOON_DAYS}
    return {
        key: (translate(name), translate(note) % days)
        for key, (name, note) in texts.FIGURES.items()
    }


def key_figures(records: list[dict], today: str, translate: Translate = str) -> list[Figure]:
    count = Counter(name for record in records for name in selections(record, today))
    return [Figure(key, label, count[key], note) for key, (label, note) in names(translate).items()]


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
    """Dossiers met een gebeurtenis in de periode tot en met vandaag, laatste ontwikkeling eerst.

    Elk dossier staat er één keer, met alle datums uit de periode.
    """
    since = _shift(today, -days)
    items = []
    for record in counted(records):
        found = _by_day(record["events"]).items()
        dated = sorted((pair for pair in found if since <= pair[0] <= today), reverse=True)
        if dated:
            (day, labels), *earlier = dated
            items.append(Item(record, day, labels, earlier=earlier))
    return sorted(items, key=lambda item: (_days(item.day), item.record["id"]), reverse=True)


def new(records: list[dict], today: str) -> list[Item]:
    """Dossiers met hun eerste datum in de afgelopen dagen, nieuwste eerst."""
    found = [record for record in records if "nieuw" in selections(record, today)]
    items = [Item(r, started(r), _by_day(r["events"]).get(started(r), [])) for r in found]
    return sorted(items, key=lambda item: (item.day, item.record["id"]), reverse=True)


def upcoming(records: list[dict], today: str, translate: Translate = str) -> list[Item]:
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
            label = translate(texts.STARTS["deel" if rest else "geheel"])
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


def starting(items: list[dict], today: str) -> dict[str, list[tuple[dict, list]]]:
    """Uitvoeringsregels van de EU per jaar van hun eerstvolgende datum, met alle komende datums.

    `today` is de dag waarop de lijst is opgehaald.
    """
    years = defaultdict(list)
    for item in items:
        days = defaultdict(list)
        for found in sorted(item["dates"], key=lambda found: found["date"]):
            if found["date"] >= today:
                days[found["date"]].append(RULE_DATES[found["kind"], found["partly"]])
        if days:
            years[min(days)[:4]].append((item, list(days.items())))
    for rows in years.values():
        rows.sort(key=lambda row: (row[1][0][0], row[0]["id"]))
    return dict(sorted(years.items()))


def phases(records: list[dict]) -> list[tuple[str, list[tuple[str, int]]]]:
    """Aantal lopende dossiers per fase, in de volgorde van de procedure."""
    count = Counter((record["origin"], record["status"]["phase"]) for record in counted(records))
    return [
        (origin, [(str(phase), count[origin, phase]) for phase in order])
        for origin, order in (("nl", NL_PHASES), ("eu", EU_PHASES))
    ]


def kinds(records: list[dict], today: str, translate: Translate = str) -> list[KindRow]:
    """Vergelijking van Nederland en de EU per type regelgeving."""
    month, year = _shift(today, -RECENT_DAYS), _shift(today, -YEAR_DAYS)
    rows = []
    for kind, label in texts.KINDS_PLURAL.items():
        own = [record for record in records if record["kind"] == kind]
        rows.append(
            (
                "eu" if kind in {"verordening", "richtlijn"} else "nl",
                translate(label),
                sum(record["status"]["phase"] in ACTIVE for record in own),
                sum(month <= started(record) <= today for record in own),
                sum(year <= published(record) <= today for record in own),
            )
        )
    largest = max(row[-1] for row in rows) or 1
    return [KindRow(*row, share=round(100 * row[-1] / largest, 1)) for row in rows]


def steps(record: dict, today: str, translate: Translate = str) -> list[tuple[str, Item | None]]:
    """De eerste, meest recente en eerstvolgende datum, als korte beschrijving."""
    past = {day: labels for day, labels in _by_day(record["events"]).items() if day <= today}
    ahead = [event for event in record["events"] if is_ahead(event, today)]
    named = translated(texts.STEPS, translate)
    found = []
    if past:
        first, last = started(record), max(past)
        if first in past and first != last:
            found.append((named["eerste"], Item(record, first, past[first])))
        found.append((named["laatste"], Item(record, last, past[last])))
    if ahead:
        event = min(ahead, key=lambda event: event["date"])
        same = [
            e
            for e in ahead
            if (e["date"], e["date_status"]) == (event["date"], event["date_status"])
        ]
        labels = list(dict.fromkeys(e["label"] for e in same))
        found.append((named["volgende"], Item(record, event["date"], labels, event["date_status"])))
    elif _without_date(record):
        pass  # De toelichting bij de status zegt al dat de datum niet bekend is.
    elif record["status"]["phase"] in {*ACTIVE, Phase.PUBLISHED, Phase.PARTLY_IN_FORCE}:
        found.append((named["volgende"], None))
    return found


def grouped(events: list[dict], today: str) -> list[list[dict]]:
    """De tijdlijn van een dossier, met gelijke stappen direct na elkaar in één groep.

    Een mijlpaal, een verwachte of komende datum en een onbekende datum staan altijd los. Twee
    gelijke stappen ook, want samenvatten scheelt dan geen regel.
    """

    def same(event: dict) -> tuple | None:
        routine = event["date"] and event["date_status"] == DateStatus.ESTABLISHED
        if not routine or event["kind"] in MILESTONES or is_ahead(event, today):
            return None
        return event["label"], event["source"]

    found = []
    for step, run in groupby(events, same):
        run = list(run)
        found += [run] if step and len(run) >= REPEATED else [[event] for event in run]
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


def _years_ago(day: str, years: int) -> str:
    """Alleen om mee te vergelijken: 29 februari bestaat dat jaar niet altijd."""
    return f"{int(day[:4]) - years}{day[4:]}"


def _days(day: str) -> int:
    return date.fromisoformat(day).toordinal()
