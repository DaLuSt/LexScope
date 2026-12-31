"""Werk de dataset bij: ophalen, normaliseren, valideren, vergelijken en pas dan opslaan.

Gebruik: python -m lexscope.update --data map
Afsluitcode: 0 is opgeslagen, 3 is geblokkeerd. Elke andere code is een programmafout.
"""

import argparse
import sys
import traceback
from collections import Counter
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from functools import partial
from pathlib import Path
from zoneinfo import ZoneInfo

from lexscope import config
from lexscope.config import Config, Limits
from lexscope.ingest import Outcome, ingest
from lexscope.model import Dossier
from lexscope.monitor import signals
from lexscope.monitor.signals import Signal
from lexscope.normalize import (
    BWB,
    CELLAR,
    EU_RULES,
    RULES_VERSION,
    STAATSBLAD,
    TWEEDE_KAMER,
    VOORHANG,
    europe,
    netherlands,
    uitvoeringsregels,
    voorhang,
)
from lexscope.store import files, history
from lexscope.store.files import Dataset
from lexscope.store.history import Merge
from lexscope.validate import anomalies, rules

SOURCES = {
    TWEEDE_KAMER: ("Tweede Kamer", "https://opendata.tweedekamer.nl/", "Wetsvoorstellen"),
    STAATSBLAD: (
        "Officiële publicaties",
        "https://www.officielebekendmakingen.nl/",
        "Staatsbladpublicaties",
    ),
    BWB: ("Basiswettenbestand", "https://wetten.overheid.nl/", "Inwerkingtreding"),
    CELLAR: (
        "Publicatiebureau van de EU",
        "https://op.europa.eu/",
        "Commissievoorstellen, procedures en vastgestelde wetgeving",
    ),
}

LATE_DAYS = 14


@dataclass(frozen=True)
class Report:
    published: bool
    lines: list[str]
    signals: list[Signal] = field(default_factory=list)


def update(
    root: Path,
    settings: Config,
    now: datetime,
    *,
    accept: Collection[str] = (),
    fetch_all=ingest,
) -> Report:
    """Werk `root` bij. Bij een blokkade blijven de dossiers zoals ze waren.

    `accept` noemt bronnen (of "dossiers") waarvan een mens een grote afwijking heeft nagekeken.
    """
    today = _day(now)
    old = files.read(root)
    for state in old.sources.values():  # Oudere datasets hebben alleen een versie voor alles.
        state.setdefault("rules_version", old.meta.get("rules_version"))
    previous = dict(old.raw)
    if old.sources.get(BWB, {}).get("rules_version") != RULES_VERSION:
        # Hergebruik zou gegevens missen die de nieuwe regels nodig hebben.
        previous.pop(BWB, None)
    previous[EU_RULES] = old.eu_rules.get("items", [])
    outcomes = fetch_all(settings.since, previous, date.fromisoformat(today))
    raw, sources, lines = _accept_sources(old, outcomes, settings.limits, now, accept)
    # Los van de dossiers: een probleem hier houdt die niet tegen, en andersom.
    listed = {}
    for name, known, judge, write in (
        (VOORHANG, old.voorhang, _judge_voorhang, files.write_voorhang),
        (EU_RULES, old.eu_rules, _judge_eu_rules, files.write_eu_rules),
    ):
        check = partial(judge, known, settings.limits, today, name in accept)
        listed[name], notes = _list(name, known, outcomes[name], now, check)
        write(root, listed[name])
        lines += notes

    if missing := [name for name in SOURCES if name not in raw]:
        merged, notes = Merge({}), []
        blocking = [f"nog geen gegevens van {', '.join(missing)}"]
    else:
        merged, notes, blocking = _attempt(old, raw, settings.limits, today, accept)
    if blocking:
        suspects = [
            name
            for name, state in sources.items()
            if state["status"] == "in orde" and name in old.raw and name not in accept
        ]
        results = {
            name: _attempt(old, raw | {name: old.raw[name]}, settings.limits, today, accept)
            for name in suspects
        }
        solved = [name for name, result in results.items() if not result[-1]]
        # Ligt het aan precies één bron, dan gaan de andere door met haar vorige gegevens.
        if len(solved) == 1:
            (name,) = solved
            reason = _summary(blocking)
            sources[name] = _state(name, old.sources.get(name, {}), now, "afwijking", reason)
            lines.append(f"{name}: vorige gegevens blijven gelden: {reason}")
            raw[name] = old.raw[name]
            merged, notes, blocking = results[name]
    gone = [
        f"{key} ontbreekt al {record['missing_checks']} keer in de bron"
        for key, record in merged.records.items()
        if record["missing_checks"] >= settings.limits.missing_checks
    ]
    lines += notes + [f"let op: {line}" for line in gone]
    found = _source_signals(sources | listed)
    found.append(Signal("dossiers", "publicatie", bool(blocking), "\n".join(blocking)))
    if blocking:
        files.write_sources(root, sources)
        return Report(False, lines + [f"geblokkeerd: {reason}" for reason in blocking], found)
    found.append(Signal("dossiers", "verdwenen", bool(gone), "\n".join(gone)))

    for state in sources.values():
        if state["status"] == "in orde":
            state["data_from"] = state["last_attempt"]
            state["rules_version"] = RULES_VERSION
    replaced = {**old.meta.get("replaced", {}), **merged.replaced}
    # Een vervangen dossier kan terugkeren. Dan geldt de verwijzing niet meer.
    replaced = {key: target for key, target in replaced.items() if key not in merged.records}
    meta = {
        "generated": now.isoformat(timespec="seconds"),
        "since": settings.since.isoformat(),
        "rules_version": RULES_VERSION,
        "dossiers": len(merged.records),
        "replaced": {key: replaced.get(target, target) for key, target in replaced.items()},
    }
    files.write(root, Dataset(merged.records, raw, sources, meta), merged.changes, today)
    lines.append(f"opgeslagen: {len(merged.records)} dossiers, {len(merged.changes)} wijzigingen")
    return Report(True, lines, found)


def _list(
    name: str,
    known: dict,
    outcome: Outcome,
    now: datetime,
    judge: Callable[[object], tuple[list[dict], str, list[str]]],
) -> tuple[dict, list[str]]:
    """Een nieuwe lijst naast de dossiers, of bij een probleem de vorige, met haar eigen datum.

    `judge` geeft de nieuwe lijst, een reden om haar te weigeren, en opmerkingen.
    """
    status = "overgeslagen" if outcome.skipped else "storing"
    reason, items, notes = outcome.error, [], []
    if not reason:
        try:
            items, reason, notes = judge(outcome.data)
        except Exception as exc:  # Ook een fout in deze lijst mag de dossiers niet tegenhouden.
            traceback.print_exc()
            reason = f"verwerking mislukt: {type(exc).__name__}: {exc}"
        status = "afwijking" if reason else "in orde"
    moment = now.isoformat(timespec="seconds")
    error = {"time": moment, "kind": status, "message": reason}
    state = {
        "status": status,
        "last_attempt": moment,
        "data_from": known.get("data_from") if reason else moment,
        "last_error": error if reason else known.get("last_error"),
        "items": known.get("items", []) if reason else items,
    }
    lines = [f"{name}: {reason or status} ({outcome.seconds:.0f} s)"]
    return state, lines + [f"let op: {name}: {note}" for note in notes]


def _judge_voorhang(
    known: dict, limits: Limits, today: str, accepted: bool, data: list[dict]
) -> tuple[list[dict], str, list[str]]:
    items, left_out = voorhang.normalize(data)
    reason = anomalies.check_complete(VOORHANG, items, limits)
    if not reason and not accepted:
        reason = anomalies.check_source(VOORHANG, known.get("items", []), items, limits)
    notes = [f"{number} heeft niet precies één brief en is weggelaten" for number in left_out]
    return items, reason or _summary(rules.check_voorhang(items, today)), notes


def _judge_eu_rules(
    known: dict, limits: Limits, today: str, accepted: bool, data: dict
) -> tuple[list[dict], str, list[str]]:
    """Beoordeel de uitvoeringsregels van de EU.

    Deze lijst wisselt vanzelf: regels gaan in, worden ingetrokken of komen erbij. Voor de
    vergelijking telt daarom alleen wat niet zo te verklaren is.
    """
    items, waiting = uitvoeringsregels.normalize(data, today)
    reason = anomalies.check_complete(EU_RULES, [item["id"] for item in items], limits)
    if not reason and not accepted and known.get("data_from"):
        before = {i["id"] for i in known["items"] if i["dates"][-1]["date"] >= today}
        delivered = {celex for celex, rule in data["rules"].items() if rule["dates"]}
        # De bron noemt een nieuwe regel soms pas dagen na de publicatie.
        recent = _day(datetime.fromisoformat(known["data_from"]) - timedelta(days=LATE_DAYS))
        new = {i["id"] for i in items if not i["published"] or i["published"] < recent}
        now_there = (before & delivered) | (new - {i["id"] for i in known["items"]})
        reason = anomalies.check_source(EU_RULES, before, now_there, limits)
    notes = [f"{celex} heeft nog geen titel of een andere soort, en wacht" for celex in waiting]
    return items, reason or _summary(rules.check_eu_rules(items)), notes


def _source_signals(sources: dict[str, dict]) -> list[Signal]:
    """Bij een storing is een eerdere afwijking niet te beoordelen, dus daarover geen signaal."""
    found = []
    for name, state in sources.items():
        status = state["status"]
        if status == "storing":
            found.append(Signal(name, "storing", True, state["last_error"]["message"]))
        elif status == "afwijking":
            found.append(Signal(name, "storing", False))
            found.append(Signal(name, "afwijking", True, state["last_error"]["message"]))
        elif status == "in orde":
            found += [Signal(name, "storing", False), Signal(name, "afwijking", False)]
    return found


def _day(moment: datetime) -> str:
    return moment.astimezone(ZoneInfo("Europe/Amsterdam")).date().isoformat()


def _summary(reasons: list[str]) -> str:
    more = [f"en nog {len(reasons) - 5}"] if len(reasons) > 5 else []
    return "; ".join(reasons[:5] + more)


def _attempt(*arguments) -> tuple[Merge, list[str], list[str]]:
    """Als `_process`, maar een onverwachte fout is ook een reden om niet op te slaan."""
    try:
        return _process(*arguments)
    except Exception as exc:  # De toestand van de bronnen moet dan toch bewaard blijven.
        traceback.print_exc()
        return Merge({}), [], [f"verwerking mislukt: {type(exc).__name__}: {exc}"]


def _process(
    old: Dataset, raw: dict[str, object], limits: Limits, today: str, accept: Collection[str]
) -> tuple[Merge, list[str], list[str]]:
    """Maak en controleer de dossiers. Geeft ook opmerkingen en redenen om niet op te slaan."""
    dossiers = _normalize(raw, today)
    # Bij het samenvoegen zou een van beide dossiers ongemerkt verdwijnen.
    count = Counter(dossier.id for dossier in dossiers)
    blocking = [f"{key}: ID komt {n} keer voor" for key, n in count.items() if n > 1]
    since = _day(datetime.fromisoformat(old.meta["generated"])) if old.meta else today
    new_rules = _new_rules(old, raw)
    merged = history.merge(
        old.records,
        [dossier.to_dict() for dossier in dossiers],
        today,
        since=since,
        new_rules=new_rules,
    )
    previous = _under_new_rules(old, new_rules, today)
    problems = rules.check(list(merged.records.values()), today)
    blocking += [f"{p.dossier}: {p.message}" for p in problems if p.blocking]
    if "dossiers" not in accept:
        blocking += anomalies.check_dossiers(
            previous, merged.records, limits, since, today, new_rules
        )
    notes = [f"let op: {p.dossier}: {p.message}" for p in problems if not p.blocking]
    notes += [f"let op: {line}" for line in anomalies.lapse_notes(previous, merged.records)]
    return merged, notes, blocking


def _normalize(raw: dict[str, object], today: str) -> list[Dossier]:
    return netherlands.normalize(
        raw[TWEEDE_KAMER], raw[STAATSBLAD], raw[BWB], today
    ) + europe.normalize(raw[CELLAR], today)


def _under_new_rules(old: Dataset, new_rules: Collection[str], today: str) -> dict[str, dict]:
    """De vorige dossiers, met de relaties zoals de nieuwe regels ze uit de vorige gegevens halen.

    Wat dan nog wegvalt, komt niet door onze regels maar door de bron.
    """
    if not (new_rules and old.records):
        return old.records
    renewed = {dossier.id: dossier.to_dict() for dossier in _normalize(old.raw, today)}
    return {
        key: {
            **record,
            "relations": [
                relation
                for origin, wanted in ((record, False), (renewed.get(key, {}), True))
                for relation in origin.get("relations", [])
                if (relation["source"] in new_rules) == wanted
            ],
        }
        for key, record in old.records.items()
    }


def _new_rules(old: Dataset, raw: dict[str, object]) -> set[str]:
    """De bronnen waarvan de vorige gegevens onder andere regels zijn opgehaald of verwerkt.

    Viel een bron uit bij de eerste run met nieuwe regels, dan volgt ze pas bij haar herstel.
    """
    if old.meta.get("rules_version") != RULES_VERSION:
        return set(SOURCES)
    return {
        name
        for name, state in old.sources.items()
        if state["rules_version"] != RULES_VERSION and raw[name] is not old.raw[name]
    }


def _accept_sources(
    old: Dataset,
    outcomes: Mapping[str, Outcome],
    limits: Limits,
    now: datetime,
    accept: Collection[str],
) -> tuple[dict[str, object], dict[str, dict], list[str]]:
    """Neem per bron de nieuwe gegevens over, of houd bij een probleem de vorige."""
    raw, sources, lines = dict(old.raw), {}, []
    for name in SOURCES:
        outcome = outcomes[name]
        failure = "overgeslagen" if outcome.skipped else "storing"
        status, reason = (failure, outcome.error) if outcome.error else ("in orde", "")
        if not reason:
            reason = anomalies.check_complete(name, outcome.data, limits)
            if not reason and name in old.raw and name not in accept:
                reason = anomalies.check_source(name, old.raw[name], outcome.data, limits)
            status = "afwijking" if reason else "in orde"
        sources[name] = _state(name, old.sources.get(name, {}), now, status, reason)
        if not outcome.error:
            sources[name]["last_structure_check"] = sources[name]["last_attempt"]
        if not reason:
            raw[name] = outcome.data
            sources[name]["records"] = len(anomalies.RECORD_IDS[name](outcome.data))
        lines.append(f"{name}: {reason or status} ({outcome.seconds:.0f} s)")
    return raw, sources, lines


def _state(name: str, known: dict, now: datetime, status: str, reason: str) -> dict:
    """De nieuwe toestand van een bron, uitgaand van de vorige. Zonder `reason` is alles goed."""
    title, url, content = SOURCES[name]
    moment = now.isoformat(timespec="seconds")
    state = {
        "name": title,
        "url": url,
        "content": content,
        "last_success": None,
        "last_structure_check": None,
        "last_error": None,
        "failures": 0,
        "records": 0,
        "data_from": known.get("last_success"),  # Voor een dataset zonder dit veld.
        **known,
        "last_attempt": moment,
        "status": status,
    }
    if reason:
        state["failures"] += 1
        state["last_error"] = {"time": moment, "kind": status, "message": reason}
    else:
        state["failures"] = 0
        state["last_success"] = moment
    return state


def main() -> int:
    parser = argparse.ArgumentParser(description="Werk de dataset bij.")
    parser.add_argument("--data", type=Path, required=True, help="map met de dataset")
    parser.add_argument("--config", type=Path, default=Path("config.toml"))
    parser.add_argument(
        "--accept",
        action="append",
        default=[],
        choices=[*SOURCES, VOORHANG, EU_RULES, "dossiers"],
        help="accepteer eenmalig een grote afwijking die je hebt nagekeken",
    )
    parser.add_argument("--signals", type=Path, help="bestand voor de signalen")
    options = parser.parse_args()
    report = update(
        options.data, config.load(options.config), datetime.now(UTC), accept=options.accept
    )
    for line in report.lines:
        print(" ".join(line.split()))
    if options.signals:
        signals.write(options.signals, report.signals)
    return 0 if report.published else 3


if __name__ == "__main__":
    sys.exit(main())
