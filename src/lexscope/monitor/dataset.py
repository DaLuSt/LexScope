"""Controleer de opgeslagen dataset opnieuw: is ze geldig en niet te oud?

Gebruik: python -m lexscope.monitor.dataset --data map --signals bestand
Afsluitcode: 0 is in orde, 3 is iets gevonden. Elke andere code is een programmafout.
"""

import argparse
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from lexscope.monitor import signals
from lexscope.monitor.signals import Signal
from lexscope.store import files
from lexscope.store.files import Dataset
from lexscope.validate import rules

MAX_AGE = timedelta(days=3)


def check(dataset: Dataset, now: datetime) -> list[str]:
    """Geef de problemen. Vandaag is de dag van opslaan: een verwachting mag sindsdien verlopen."""
    if not dataset.meta:
        return ["er is nog geen dataset opgeslagen"]
    generated = datetime.fromisoformat(dataset.meta["generated"])
    day = generated.astimezone(ZoneInfo("Europe/Amsterdam")).date().isoformat()
    found = rules.check(list(dataset.records.values()), day)
    problems = [f"{p.dossier}: {p.message}" for p in found if p.blocking]
    if now - generated > MAX_AGE:
        problems.insert(0, f"de dataset is van {day}, ouder dan {MAX_AGE.days} dagen")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description="Controleer de opgeslagen dataset.")
    parser.add_argument("--data", type=Path, required=True, help="map met de dataset")
    parser.add_argument("--signals", type=Path, required=True, help="bestand voor de signalen")
    options = parser.parse_args()
    problems = check(files.read(options.data), datetime.now(UTC))
    for problem in problems or ["dataset in orde"]:
        print(" ".join(problem.split()))
    signal = Signal("dossiers", "dataset", bool(problems), "\n".join(problems))
    signals.write(options.signals, [signal])
    return 3 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
