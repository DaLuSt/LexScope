"""Onverwacht grote verschillen met de vorige versie."""

from collections.abc import Callable

from lexscope.config import Limits
from lexscope.normalize import BWB, CELLAR, STAATSBLAD, TWEEDE_KAMER
from lexscope.store.history import date_reached, fixed_dates

# Zo herkennen we losse records in de ruwe gegevens van elke bron.
RECORD_IDS: dict[str, Callable[[object], set[str]]] = {
    TWEEDE_KAMER: lambda data: {item["Id"] for item in data},
    STAATSBLAD: lambda data: {item["id"] for item in data},
    CELLAR: lambda data: data["proposals"].keys() | data["acts"].keys(),
    BWB: lambda data: {key for key, regulations in data["regulations"].items() if regulations},
}


def check_source(source: str, previous: object, current: object, limits: Limits) -> str:
    """Vergelijk een bron met de vorige keer. Geeft een uitleg, of leeg als het klopt."""
    old, new = RECORD_IDS[source](previous), RECORD_IDS[source](current)
    if not new:
        return "geen records ontvangen"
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

    Verlies van gegevens telt ook per type, want een klein type valt weg in het geheel. Fasen
    niet: na twee weken zonder publicatie heeft één op de tien wetsvoorstellen terecht een andere.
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

    checks = (
        (limits.status_changes, "kregen een andere fase", new_phase),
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
            if name and applies is new_phase:
                continue
            count = sum(bool(applies(old, new)) for old, new in pairs)
            if count >= limits.min_dossiers and count > limit * len(pairs):
                found.append(f"{count} van de {len(pairs)} dossiers{name} {message}")
                break
    return found


def _transpositions(record: dict) -> set[str]:
    return {r["target"] for r in record["relations"] if r["kind"] == "nederlandse-omzetting"}
