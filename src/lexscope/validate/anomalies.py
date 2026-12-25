"""Onverwacht grote verschillen met de vorige versie."""

from collections import Counter
from collections.abc import Callable, Collection

from lexscope.config import Limits
from lexscope.normalize import BWB, CELLAR, LAPSES, STAATSBLAD, TWEEDE_KAMER, VOORHANG
from lexscope.store.history import date_reached, fixed_dates

# Zo herkennen we losse records in de ruwe gegevens van elke bron.
RECORD_IDS: dict[str, Callable[[object], set[str]]] = {
    TWEEDE_KAMER: lambda data: {item["Id"] for item in data},
    STAATSBLAD: lambda data: {item["id"] for item in data},
    # Een handeling met `missing` staat niet in het antwoord, maar is van de vorige keer bewaard.
    CELLAR: lambda data: (
        data["proposals"].keys()
        | {celex for celex, act in data["acts"].items() if not act.get("missing")}
    ),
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
    previous: dict[str, dict],
    current: dict[str, dict],
    limits: Limits,
    since: str,
    today: str,
    new_rules: Collection[str] = (),
) -> list[str]:
    """Vergelijk dossiers die in beide versies voorkomen. `since` is de dag van de vorige versie.

    `new_rules` noemt de bronnen waarvan de vorige gegevens onder andere regels zijn opgehaald. Hun
    relaties in `previous` horen dan al volgens de nieuwe regels te zijn. Alleen nieuwe relaties
    tellen bij hen niet: die kunnen komen uit iets wat we voorheen niet ophaalden.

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
        # Hieruit volgen de sectoren.
        (
            limits.title_changes,
            "verloren een onderwerp",
            lambda old, new: set(old["subjects"]) - set(new["subjects"]),
        ),
        (
            limits.title_changes,
            "verloren een trefwoord",
            lambda old, new: set(old["eurovoc"]) - set(new["eurovoc"]),
        ),
        (
            limits.date_changes,
            "verloren een vaststaande datum",
            lambda old, new: fixed_dates(old) - fixed_dates(new),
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
    return found + _check_relations(groups[""], limits, new_rules)


def _check_relations(
    pairs: list[tuple[dict, dict]], limits: Limits, new_rules: Collection[str]
) -> list[str]:
    """Per bron en soort relatie, als aandeel van de dossiers die zo'n relatie hadden.

    Een nieuwe publicatie of regeling brengt relaties mee, maar ook een nieuw nummer. Zo'n dossier
    telt niet als gegroeid, anders zou herstel na een lange storing de publicatie tegenhouden. Een
    andere soort bij dezelfde regeling telt als verlies van de ene en groei van de andere soort.
    """
    known, lost, gained, unnamed = Counter(), Counter(), Counter(), Counter()
    for old, new in pairs:
        before, after = _relations(old), _relations(new)
        same_numbers = old["identifiers"] == new["identifiers"]
        bare = {key for key in before.keys() & after.keys() if before[key] and not after[key]}
        for counter, keys in (
            (known, before.keys()),
            (lost, before.keys() - after.keys()),
            (gained, after.keys() - before.keys() if same_numbers else ()),
            (unnamed, bare),
        ):
            counter.update({(source, kind) for source, kind, _ in keys})
    return [
        f"{count} dossiers {message} {kind} uit {source}, "
        f"van de {known[source, kind]} met zo'n relatie"
        for limit, message, counter in (
            (limits.relation_changes, "verloren een relatie", lost),
            (limits.relation_changes, "kregen zonder nieuw nummer een relatie", gained),
            (limits.title_changes, "verloren de naam bij een relatie", unnamed),
        )
        for (source, kind), count in sorted(counter.items())
        if not (counter is gained and source in new_rules)
        and count >= limits.min_dossiers
        and count > limit * known[source, kind]
    ]


def lapse_notes(previous: dict[str, dict], current: dict[str, dict]) -> list[str]:
    """Regelingen die eerst vanzelf vervielen en nu door de publicatie ingetrokken lijken.

    De bron zegt dat verschil alleen in een opmerking. Valt die weg, dan klopt "trekt in" niet.
    """

    def targets(record: dict, kind: str) -> set[str]:
        return {r["target"] for r in record["relations"] if r["kind"] == kind}

    return [
        f"{key}: {target} verviel eerst van rechtswege en heet nu ingetrokken; kijk dit na"
        for key in sorted(previous.keys() & current.keys())
        for target in sorted(targets(previous[key], LAPSES) & targets(current[key], "trekt-in"))
    ]


def _named(record: dict) -> set[tuple[str, str | None]]:
    return {(e["kind"], e["date"]) for e in record["events"] if e["label"] != e["kind"]}


def _unnamed(record: dict) -> set[tuple[str, str | None]]:
    """Gebeurtenissen waarvoor de bron geen naam gaf; dan staat er een code."""
    return {(e["kind"], e["date"]) for e in record["events"] if e["label"] == e["kind"]}


def _relations(record: dict) -> dict[tuple[str, str, str], str]:
    """Per relatie de naam, of leeg als er alleen een nummer staat."""
    return {
        (r["source"], r["kind"], r["target"]): "" if r["note"] == r["target"] else r["note"]
        for r in record["relations"]
    }
