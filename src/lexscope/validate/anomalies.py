"""Onverwacht grote verschillen met de vorige versie."""

from collections.abc import Callable

from lexscope.config import Limits
from lexscope.model import DateStatus
from lexscope.normalize import BWB, CELLAR, STAATSBLAD, TWEEDE_KAMER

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
    previous: dict[str, dict], current: dict[str, dict], limits: Limits
) -> list[str]:
    """Vergelijk dossiers die in beide versies voorkomen."""
    shared = previous.keys() & current.keys()
    # Op 1 januari treedt veel tegelijk in werking. Dat staat al in de tijdlijn en telt niet mee.
    phases = sum(
        previous[key]["status"]["phase"] != current[key]["status"]["phase"]
        and _fixed(previous[key]) != _fixed(current[key])
        for key in shared
    )
    dates = sum(bool(_fixed(previous[key]) - _fixed(current[key])) for key in shared)
    found = []
    if phases > limits.status_changes * len(shared):
        found.append(f"{phases} van de {len(shared)} dossiers kregen een andere fase")
    if dates > limits.date_changes * len(shared):
        found.append(f"bij {dates} van de {len(shared)} dossiers wijzigde een vaststaande datum")
    return found


def _fixed(record: dict) -> set[tuple[str, str]]:
    return {
        (event["kind"], event["date"])
        for event in record["events"]
        if event["date_status"] == DateStatus.ESTABLISHED
    }
