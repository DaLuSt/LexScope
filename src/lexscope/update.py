"""Werk de dataset bij: ophalen, normaliseren, valideren, vergelijken en pas dan opslaan.

Gebruik: python -m lexscope.update --data map
"""

import argparse
import sys
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from lexscope import config
from lexscope.config import Config, Limits
from lexscope.ingest import Outcome, ingest
from lexscope.normalize import (
    BWB,
    CELLAR,
    RULES_VERSION,
    STAATSBLAD,
    TWEEDE_KAMER,
    europe,
    netherlands,
)
from lexscope.store import files, history
from lexscope.store.files import Dataset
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


@dataclass(frozen=True)
class Report:
    published: bool
    lines: list[str]


def update(
    root: Path,
    settings: Config,
    now: datetime,
    *,
    accept: Collection[str] = (),
    fetch_all=ingest,
) -> Report:
    """Werk `root` bij. Bij een blokkade verandert alleen de toestand van de bronnen.

    `accept` noemt bronnen (of "dossiers") waarvan een mens een grote afwijking heeft nagekeken.
    """
    today = now.astimezone(ZoneInfo("Europe/Amsterdam")).date().isoformat()
    old = files.read(root)
    outcomes = fetch_all(settings.since, old.raw)
    raw, sources, lines = _accept_sources(old, outcomes, settings.limits, now, accept)

    if missing := [name for name in SOURCES if name not in raw]:
        files.write_sources(root, sources)
        return Report(False, [*lines, f"geblokkeerd: nog geen gegevens van {', '.join(missing)}"])

    dossiers = netherlands.normalize(
        raw[TWEEDE_KAMER], raw[STAATSBLAD], raw[BWB], today
    ) + europe.normalize(raw[CELLAR], today)
    merged = history.merge(
        old.records,
        [dossier.to_dict() for dossier in dossiers],
        today,
        same_rules=old.meta.get("rules_version") == RULES_VERSION,
    )
    problems = rules.check(list(merged.records.values()), today)
    blocking = [f"{p.dossier}: {p.message}" for p in problems if p.blocking]
    if "dossiers" not in accept:
        blocking += anomalies.check_dossiers(old.records, merged.records, settings.limits)
    lines += [f"let op: {p.dossier}: {p.message}" for p in problems if not p.blocking]
    lines += [
        f"let op: {key} ontbreekt al {record['missing_checks']} keer in de bron"
        for key, record in merged.records.items()
        if record["missing_checks"] >= settings.limits.missing_checks
    ]
    if blocking:
        files.write_sources(root, sources)
        return Report(False, [*lines, *(f"geblokkeerd: {reason}" for reason in blocking)])

    replaced = {**old.meta.get("replaced", {}), **merged.replaced}
    meta = {
        "generated": now.isoformat(timespec="seconds"),
        "since": settings.since.isoformat(),
        "rules_version": RULES_VERSION,
        "dossiers": len(merged.records),
        "replaced": {key: replaced.get(target, target) for key, target in replaced.items()},
    }
    files.write(root, Dataset(merged.records, raw, sources, meta), merged.changes, today)
    lines.append(f"opgeslagen: {len(merged.records)} dossiers, {len(merged.changes)} wijzigingen")
    return Report(True, lines)


def _accept_sources(
    old: Dataset,
    outcomes: Mapping[str, Outcome],
    limits: Limits,
    now: datetime,
    accept: Collection[str],
) -> tuple[dict[str, object], dict[str, dict], list[str]]:
    """Neem per bron de nieuwe gegevens over, of houd bij een probleem de vorige."""
    raw, sources, lines = dict(old.raw), {}, []
    moment = now.isoformat(timespec="seconds")
    for name, (title, url, content) in SOURCES.items():
        outcome = outcomes[name]
        state = {
            "name": title,
            "url": url,
            "content": content,
            "last_success": None,
            "last_structure_check": None,
            "last_error": None,
            "failures": 0,
            "records": 0,
            **old.sources.get(name, {}),
            "last_attempt": moment,
        }
        status, reason = ("storing", outcome.error) if outcome.error else ("in orde", "")
        if not reason:
            state["last_structure_check"] = moment
            if name in old.raw and name not in accept:
                reason = anomalies.check_source(name, old.raw[name], outcome.data, limits)
            elif not anomalies.RECORD_IDS[name](outcome.data):
                reason = "geen records ontvangen"
            status = "afwijking" if reason else "in orde"
        state["status"] = status
        if reason:
            state["failures"] += 1
            state["last_error"] = {"time": moment, "kind": status, "message": reason}
        else:
            raw[name] = outcome.data
            state["failures"] = 0
            state["last_success"] = moment
            state["records"] = len(anomalies.RECORD_IDS[name](outcome.data))
        sources[name] = state
        lines.append(f"{name}: {reason or status} ({outcome.seconds:.0f} s)")
    return raw, sources, lines


def main() -> int:
    parser = argparse.ArgumentParser(description="Werk de dataset bij.")
    parser.add_argument("--data", type=Path, required=True, help="map met de dataset")
    parser.add_argument("--config", type=Path, default=Path("config.toml"))
    parser.add_argument(
        "--accept",
        action="append",
        default=[],
        choices=[*SOURCES, "dossiers"],
        help="accepteer eenmalig een grote afwijking die je hebt nagekeken",
    )
    options = parser.parse_args()
    report = update(
        options.data, config.load(options.config), datetime.now(UTC), accept=options.accept
    )
    print("\n".join(report.lines))
    return 0 if report.published else 1


if __name__ == "__main__":
    sys.exit(main())
