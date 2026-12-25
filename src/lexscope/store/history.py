"""Nieuwe dossiers samenvoegen met de vorige versie en vastleggen wat er veranderde.

Drie datums blijven gescheiden: wanneer iets officieel gebeurde (`date` van de gebeurtenis),
wanneer de bron het record wijzigde (`source_modified`) en wanneer LexScope het zag (`discovered`).
"""

from collections.abc import Collection
from dataclasses import dataclass, field

from lexscope.model import DateStatus
from lexscope.normalize import LAPSES

TRACKED = ("title", "kind", "status", "transposition_deadlines", "quality")
ITEMS = {
    "events": ("kind", "label", "date", "date_status", "source"),
    "documents": ("id",),
    "relations": ("kind", "target", "date"),
}
# Hieraan is een dossier te herkennen als zijn ID verandert.
STABLE = ("staatsblad", "celex", "zaak")
SOURCE, RULES, CALENDAR = "bron", "normalisatie", "kalender"


@dataclass
class Merge:
    records: dict[str, dict]
    changes: list[dict] = field(default_factory=list)
    replaced: dict[str, str] = field(default_factory=dict)


def merge(
    previous: dict[str, dict],
    current: list[dict],
    today: str,
    *,
    since: str,
    new_rules: Collection[str] = (),
) -> Merge:
    """Voeg samen. Verdwenen dossiers blijven staan, met een teller.

    `since` is de dag van de vorige versie. `new_rules` noemt de bronnen waarvan de gegevens de
    vorige keer onder andere regels zijn verwerkt.
    """
    result = Merge({})
    for record in current:
        old = previous.get(record["id"])
        result.records[record["id"]] = _carry_over(old, record, today)
        if old:
            found = _compare(old, record, new_rules, date_reached(old, record, since, today))
        else:
            cause = _cause(record, None, new_rules)
            found = [{"field": "dossier", "old": None, "new": record["title"], "cause": cause}]
        if found and previous:
            result.changes += [_entry(record, change, today) for change in found]
        if any(_is_news(change) for change in found):
            result.records[record["id"]]["last_changed"] = today

    owners = {
        (kind, value): record["id"]
        for record in current
        for kind, values in record["identifiers"].items()
        if kind in STABLE
        for value in values
    }
    for key, old in previous.items():
        if key in result.records:
            continue
        if successor := _successor(old, owners):
            result.replaced[key] = successor
            cause = _cause(old, None, new_rules)
            change = {"field": "dossier", "old": old["title"], "new": successor, "cause": cause}
            result.changes.append(_entry(old, change, today))
        else:
            result.records[key] = {**old, "missing_checks": old["missing_checks"] + 1}
    return result


def _carry_over(old: dict | None, record: dict, today: str) -> dict:
    seen = {_key("events", event): event["discovered"] for event in (old or {}).get("events", [])}
    return {
        **record,
        "events": [
            {**event, "discovered": seen.get(_key("events", event), today)}
            for event in record["events"]
        ],
        "first_fetched": old["first_fetched"] if old else today,
        "last_changed": old["last_changed"] if old else today,
        "missing_checks": 0,
    }


def _key(name: str, item: dict) -> tuple:
    return tuple(item.get(part) for part in ITEMS[name])  # Niet elke relatie heeft een datum.


def _is_news(change: dict) -> bool:
    """Relaties door een nieuwe regel, of met een regeling die vanzelf vervalt, zijn dat niet."""
    if change["field"] != "relations":
        return True
    return change["cause"] != RULES and (change["new"] or change["old"])["kind"] != LAPSES


def fixed_dates(record: dict) -> set[tuple[str, str]]:
    return {
        (event["kind"], event["date"])
        for event in record["events"]
        if event["date_status"] == DateStatus.ESTABLISHED
    }


def date_reached(old: dict, new: dict, since: str, today: str) -> bool:
    """Of een datum die al vaststond sinds de vorige versie is bereikt."""
    return any(since <= day <= today for _, day in fixed_dates(old) & fixed_dates(new))


def _cause(record: dict, source: str | None, new_rules: Collection[str]) -> str:
    """Een veld zonder eigen bron is pas `normalisatie` als dat voor alle bronnen geldt."""
    sources = {source} if source else {record["status"]["source"], *record["sources"]}
    return RULES if sources <= set(new_rules) else SOURCE


def _compare(old: dict, new: dict, new_rules: Collection[str], calendar: bool) -> list[dict]:
    found = []
    for name in ITEMS:
        before = {_key(name, item): item for item in old[name]}
        after = {_key(name, item): item for item in new[name]}
        for key in sorted(before.keys() - after.keys(), key=str):
            item = before[key]
            cause = _cause(old, item["source"], new_rules)
            found.append({"field": name, "old": _brief(item), "new": None, "cause": cause})
        for key in sorted(after.keys() - before.keys(), key=str):
            item = after[key]
            cause = _cause(new, item["source"], new_rules)
            found.append({"field": name, "old": None, "new": _brief(item), "cause": cause})
    events_changed = any(change["field"] == "events" for change in found)
    for name in TRACKED:
        if old[name] != new[name]:
            cause = _cause(new, None, new_rules)
            # Een fase kan ook veranderen doordat een datum uit de vorige bron vervalt.
            if name == "status" and {old[name]["source"], new[name]["source"]} & set(new_rules):
                cause = RULES
            by_date = name == "status" and calendar and not events_changed and cause == SOURCE
            found.append(
                {
                    "field": name,
                    "old": old[name],
                    "new": new[name],
                    "cause": CALENDAR if by_date else cause,
                }
            )
    return found


def _brief(item: dict) -> dict:
    return {key: value for key, value in item.items() if key not in ("discovered", "language")}


def _entry(record: dict, change: dict, today: str) -> dict:
    value = change["new"] or change["old"]
    inner = value if isinstance(value, dict) else {}
    return {
        "discovered": today,
        "dossier": record["id"],
        **change,
        "date": inner.get("date"),
        "source": inner.get("source") or record["status"]["source"],
        "source_modified": record["source_modified"],
    }


def _successor(old: dict, owners: dict[tuple[str, str], str]) -> str | None:
    """Zoek het dossier dat alle officiële nummers van een verdwenen dossier overnam."""
    numbers = [(kind, value) for kind in STABLE for value in old["identifiers"].get(kind, [])]
    found = {owners.get(number) for number in numbers}
    return found.pop() if len(found) == 1 else None
