"""Per regeling de dossiers die haar wijzigen, intrekken of als grondslag noemen."""

import re
from collections import defaultdict

from lexscope.normalize import BWB
from lexscope.site.figures import is_ahead

AMENDMENTS = ("wijzigt", "trekt-in")
GROUNDS = ("grondslag",)
NUMBER = re.compile(r"\w+")


def shared(records: list[dict], today: str) -> dict[str, dict]:
    """Elke regeling die in minstens twee dossiers voorkomt. Bij één dossier valt niets te zien."""
    found = defaultdict(list)
    for record in records:
        for relation in record["relations"]:
            if relation["kind"] in (*AMENDMENTS, *GROUNDS):
                found[relation["target"]].append((relation, record))
    regulations = {}
    for number, rows in found.items():
        count = len({record["id"] for _, record in rows})
        if count > 1 and NUMBER.fullmatch(number):  # Het nummer wordt een bestandsnaam.
            regulations[number] = {
                # De naam bij een wijziging zegt ook of die redactioneel is.
                "named": min(
                    (relation for relation, _ in rows),
                    key=lambda item: (item["note"] == number, item["kind"] in GROUNDS),
                ),
                "origin": rows[0][1]["origin"],
                "count": count,
                "changes": _changes(rows, number, today),
                "grounded": [row for row in rows if row[0]["kind"] in GROUNDS],
            }
    return regulations


def _changes(rows: list[tuple], number: str, today: str) -> dict[str, list[tuple]]:
    """De wijzigingen op datum: de eerste die nog komt, anders een onbekende, anders de laatste."""
    found = {"komt": [], "onbekend": [], "voorbij": []}
    for relation, record in rows:
        if relation["kind"] not in AMENDMENTS:
            continue
        events = _events(record, number)
        ahead = [event for event in events if is_ahead(event, today)]
        unknown = [event for event in events if not event["date"]]
        if ahead:
            name, first = "komt", ahead[0]
        elif unknown or not events:
            name, first = "onbekend", unknown[0] if unknown else None
        else:
            name, first = "voorbij", events[-1]
        others = [event for event in events if event is not first]
        found[name].append((relation, record, first, others))
    for name, items in found.items():
        items.sort(
            key=lambda item: (item[2]["date"] or "" if item[2] else "", item[1]["id"]),
            reverse=name == "voorbij",
        )
    return found


def _events(record: dict, number: str) -> list[dict]:
    """Wanneer een publicatie ingaat: voor deze regeling (BWB), of als geheel (EU)."""
    events = [
        event
        for event in record["events"]
        if event["kind"] in ("in-werking", "toepassing")
        and (event["source"] != BWB or number in NUMBER.findall(event["note"]))
    ]
    return sorted(events, key=lambda event: event["date"] or "")
