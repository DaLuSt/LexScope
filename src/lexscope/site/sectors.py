"""Sectoren bij een dossier, afgeleid van onderwerpen die een officiële bron zelf gaf.

De dataset bevat alleen die onderwerpen. De vertaling staat in `sectoren.toml` en gebeurt pas bij
het maken van de website, zodat feit en interpretatie gescheiden blijven.
"""

import tomllib
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

SUBJECT, KEYWORD = "onderwerp", "trefwoord"
RULES = Path(__file__).with_name("sectoren.toml")
DIVIDER = " | "  # Tussen hoofdonderwerp en onderwerp in het Staatsblad.


@dataclass(frozen=True)
class Reason:
    """Het officiële gegeven dat tot een sector leidde."""

    kind: str  # SUBJECT of KEYWORD
    name: str


@dataclass(frozen=True)
class Assignment:
    key: str
    name: str
    reasons: tuple[Reason, ...]


@dataclass(frozen=True)
class Table:
    names: dict[str, str]
    subjects: dict[str, dict[str, list[str]]]  # Per herkomst: onderwerp naar sectoren
    keywords: dict[str, dict]  # Per EuroVoc-code: naam en sectoren

    def assign(self, record: dict) -> list[Assignment]:
        """De sectoren van een dossier, in de volgorde van de tabel. Leeg is: nog niet bekend."""
        found: dict[str, list[Reason]] = {}
        for subject in record["subjects"]:
            for key in self.for_subject(record["origin"], subject):
                found.setdefault(key, []).append(Reason(SUBJECT, subject))
        for code in record["eurovoc"]:
            rule = self.keywords.get(code, {"sectoren": []})
            for key in rule["sectoren"]:
                found.setdefault(key, []).append(Reason(KEYWORD, rule["naam"]))
        return [
            Assignment(key, name, tuple(found[key]))
            for key, name in self.names.items()
            if key in found
        ]

    def for_subject(self, origin: str, subject: str) -> list[str]:
        return self.subjects[origin].get(subject, [])


def load(path: Path = RULES) -> Table:
    data = tomllib.loads(path.read_text("utf-8"))
    table = Table(data["sectoren"], {"nl": data["nl"], "eu": data["eu"]}, data["eurovoc"])
    rules = [*data["nl"].values(), *data["eu"].values()]
    rules += [rule["sectoren"] for rule in data["eurovoc"].values()]
    if unknown := {key for keys in rules for key in keys} - table.names.keys():
        raise ValueError(f"{path.name}: onbekende sector {', '.join(sorted(unknown))}")
    return table


def overview(records: Iterable[dict], table: Table, shown: Callable[[str], str] = str) -> dict:
    """Per sector de aantallen en onderwerpen, en wat er nog zonder sector is.

    `shown` geeft de naam van een onderwerp op de pagina. Die bepaalt alleen de volgorde.
    """
    records = list(records)
    counts, totals, without = Counter(), Counter(), Counter()
    reasons: dict[tuple[str, str], set[Reason]] = {}
    unmatched: dict[str, set[str]] = {"nl": set(), "eu": set()}
    for record in records:
        origin, assigned = record["origin"], table.assign(record)
        totals[origin] += 1
        without[origin] += not assigned
        for item in assigned:
            counts[item.key, origin] += 1
            reasons.setdefault((item.key, origin), set()).update(item.reasons)
        unmatched[origin] |= {s for s in record["subjects"] if not table.for_subject(origin, s)}
    return {
        "sectors": [
            {
                "key": key,
                "name": name,
                "counts": {origin: counts[key, origin] for origin in unmatched},
                "reasons": {
                    origin: sorted(
                        reasons.get((key, origin), ()),
                        key=lambda r: (r.kind, shown(r.name).lower()),
                    )
                    for origin in unmatched
                },
            }
            for key, name in table.names.items()
        ],
        "totals": {origin: totals[origin] for origin in unmatched},
        "without": {origin: without[origin] for origin in unmatched},
        "unmatched": {
            origin: sorted(found, key=lambda name: shown(name).lower())
            for origin, found in unmatched.items()
        },
    }
