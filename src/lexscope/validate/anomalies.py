"""Onverwacht grote verschillen met de vorige versie."""

from collections.abc import Callable

from lexscope.config import Limits
from lexscope.normalize import BWB, CELLAR, STAATSBLAD, TWEEDE_KAMER, VOORHANG
from lexscope.store.history import date_reached, fixed_dates

# Zo herkennen we losse records in de ruwe gegevens van elke bron.
RECORD_IDS: dict[str, Callable[[object], set[str]]] = {
    TWEEDE_KAMER: lambda data: {item["Id"] for item in data},
    STAATSBLAD: lambda data: {item["id"] for item in data},
    CELLAR: lambda data: data["proposals"].keys() | data["acts"].keys(),
    VOORHANG: lambda data: {item["id"] for item in data},
    BWB: lambda data: {key for key, regulations in data["regulations"].items() if regulations},
}


# Bij een gewoon antwoord heeft elk voorstel deze velden. Zonder procedurenummer zou een dossier een
# ander adres krijgen, en zonder status een verkeerde fase.
PROPOSAL_FIELDS = ("procedure", "flag_pending", "flag_adopted", "flag_withdrawn")


def check_complete(source: str, data: object, limits: Limits) -> str:
    """Is het antwoord op zichzelf bruikbaar? Geeft een uitleg, of leeg als het klopt."""
    if not RECORD_IDS[source](data):
        return "geen records ontvangen"
    if source != CELLAR:
        return ""
    proposals = data["proposals"].values()
    bare = sum(not all(item.get(field) for field in PROPOSAL_FIELDS) for item in proposals)
    if bare < limits.min_dossiers or bare <= limits.decrease * len(proposals):
        return ""
    return f"{bare} van de {len(proposals)} voorstellen missen hun procedurenummer of status"


def check_source(source: str, previous: object, current: object, limits: Limits) -> str:
    """Vergelijk een bron met de vorige keer. Geeft een uitleg, of leeg als het klopt."""
    old, new = RECORD_IDS[source](previous), RECORD_IDS[source](current)
    if not old:
        return ""
    if (lost := len(old - new)) > limits.decrease * len(old):
        return f"{lost} van de {len(old)} bekende records ontbreken"
    if (added := len(new) - len(old)) > limits.increase * len(old):
        return f"{added} records meer dan de vorige {len(old)}"
    return ""


def check_dossiers(
    previous: dict[str, dict], current: dict[str, dict], limits: Limits, since: str, today: str
) -> list[str]:
    """Vergelijk dossiers die in beide versies voorkomen. `since` is de dag van de vorige versie.

    Verlies van gegevens telt ook per type, want een klein type valt weg in het geheel. Fasen en
    titels niet: na twee weken zonder publicatie heeft één op de tien wetsvoorstellen terecht een
    andere fase, en een vastgesteld EU-voorstel krijgt de titel van de handeling.
    """
    groups: dict[str, list[tuple[dict, dict]]] = {"": []}
    for key in sorted(previous.keys() & current.keys()):
        pair = previous[key], current[key]
        groups[""].append(pair)
        groups.setdefault(f" van type {pair[1]['kind']}", []).append(pair)

    def new_phase(old: dict, new: dict) -> bool:
        # Op 1 januari treedt veel tegelijk in werking. Dat staat al vast en telt niet mee.
        changed = old["status"]["phase"] != new["status"]["phase"]
        return changed and not date_reached(old, new, since, today)

    def new_title(old: dict, new: dict) -> bool:
        return old["title"] != new["title"]

    checks = (
        (limits.status_changes, "kregen een andere fase", new_phase),
        (limits.title_changes, "kregen een andere titel", new_title),
        (
            limits.title_changes,
            "verloren de naam van een gebeurtenis",
            lambda old, new: _named(old) & _unnamed(new),
        ),
        (
            limits.date_changes,
            "verloren een vaststaande datum",
            lambda old, new: fixed_dates(old) - fixed_dates(new),
        ),
        (
            limits.date_changes,
            "verloren een Nederlandse omzetting",
            lambda old, new: _transpositions(old) - _transpositions(new),
        ),
        (
            limits.decrease,
            "ontbreken ineens in de bron",
            lambda old, new: new["missing_checks"] and not old["missing_checks"],
        ),
    )
    found = []
    for limit, message, applies in checks:
        for name, pairs in groups.items():
            if name and applies in (new_phase, new_title):
                continue
            count = sum(bool(applies(old, new)) for old, new in pairs)
            if count >= limits.min_dossiers and count > limit * len(pairs):
                found.append(f"{count} van de {len(pairs)} dossiers{name} {message}")
                break
    return found


def _named(record: dict) -> set[tuple[str, str | None]]:
    return {(e["kind"], e["date"]) for e in record["events"] if e["label"] != e["kind"]}


def _unnamed(record: dict) -> set[tuple[str, str | None]]:
    """Gebeurtenissen waarvoor de bron geen naam gaf; dan staat er een code."""
    return {(e["kind"], e["date"]) for e in record["events"] if e["label"] == e["kind"]}


def _transpositions(record: dict) -> set[str]:
    return {r["target"] for r in record["relations"] if r["kind"] == "nederlandse-omzetting"}
