"""Gedelegeerde en uitvoeringshandelingen van de EU waarvan een datum nog komt.

Dit zijn geen dossiers. Ze staan in een eigen lijst en tellen nergens mee.
"""

from lexscope.connectors.cellar import RULE_TYPES
from lexscope.normalize.europe import eur_lex_url

AHEAD = 15  # Zoveel jaar kijkt LexScope hoogstens vooruit.


def normalize(data: dict, today: str) -> tuple[list[dict], list[str]]:
    """Geef de lijst, eerste datum vooraan, en de nummers van handelingen die nog wachten.

    Een handeling die al is ingetrokken voordat ze zou ingaan, valt af. Zonder titel of met een
    andere soort wacht ze op een volgende run.
    """
    horizon = f"{int(today[:4]) + AHEAD}{today[4:]}"
    items, waiting = [], []
    for celex, rule in data["rules"].items():
        # De laatste einddatum telt; een eerdere geldt voor een deel. Onbeperkt is 9999-12-31.
        last = min(horizon, max(rule.get("end_of_validity", []), default=horizon))
        dates = [found for found in rule["dates"] if today <= found["date"] <= last]
        whole = {(found["date"], found["kind"]) for found in dates if not found["partly"]}
        dates = [
            found
            for found in dates
            if not found["partly"] or (found["date"], found["kind"]) not in whole
        ]
        if not dates:
            continue
        titles = data["titles"].get(celex)
        if not titles or not RULE_TYPES & set(rule.get("type", [])):
            waiting.append(celex)
            continue
        items.append(
            {
                "id": celex,
                "titles": titles,
                "published": min(rule.get("published", []), default=None),
                "dates": sorted(dates, key=lambda found: (found["date"], found["kind"])),
                "based_on": [
                    {"id": base, "titles": data["titles"].get(base, {}), "url": eur_lex_url(base)}
                    for base in sorted(rule["based_on"])
                ],
                "url": eur_lex_url(celex),
            }
        )
    items.sort(key=lambda item: (item["dates"][0]["date"], item["id"]))
    return items, sorted(waiting)
