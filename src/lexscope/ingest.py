"""Haal de ruwe gegevens van alle bronnen op. Een storing bij één bron raakt de andere niet.

Gebruik: python -m lexscope.ingest --since 2024-12-24 --out map
"""

import argparse
import json
import sys
import time
import traceback
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from lexscope.connectors import bwb, cellar, staatsblad, tweede_kamer
from lexscope.http import SourceError


@dataclass(frozen=True)
class Outcome:
    source: str
    data: object | None
    error: str | None
    seconds: float


def _run(source: str, load: Callable[[], object]) -> Outcome:
    start = time.monotonic()
    try:
        data, error = load(), None
    except SourceError as exc:
        data, error = None, str(exc)
    except Exception as exc:  # Ook een fout in één koppeling mag de andere bronnen niet stoppen.
        traceback.print_exc()
        data, error = None, f"onverwachte fout: {type(exc).__name__}: {exc}"
    return Outcome(source, data, error, time.monotonic() - start)


def _load_eu(since: date) -> dict:
    proposals, acts = cellar.fetch_proposals(since), cellar.fetch_acts(since)
    items = [*proposals.values(), *acts.values()]
    codes = {f"event/{event['type']}" for item in proposals.values() for event in item["events"]}
    for item in items:
        codes |= {f"subject-matter/{code}" for code in item.get("subjects", [])}
        bodies = item.get("authors", []) + item.get("service", [])
        codes |= {f"corporate-body/{code}" for code in bodies}
    return {
        "proposals": proposals,
        "acts": acts,
        "measures": cellar.fetch_dutch_measures(
            c for c, act in acts.items() if "DIR" in act["type"]
        ),
        "labels": cellar.fetch_labels(codes),
    }


def _load_bwb(publications: Outcome) -> dict:
    if publications.data is None:
        raise SourceError("overgeslagen: Staatsblad is niet opgehaald")
    return bwb.fetch_all(item["id"] for item in publications.data)


def ingest(since: date) -> list[Outcome]:
    with ThreadPoolExecutor() as pool:
        bills = pool.submit(_run, "tweede-kamer", lambda: tweede_kamer.fetch_bills(since))
        eu = pool.submit(_run, "eu-cellar", lambda: _load_eu(since))
        publications = _run("officiele-publicaties", lambda: staatsblad.fetch_publications(since))
        regulations = _run("bwb", lambda: _load_bwb(publications))
        return [bills.result(), publications, eu.result(), regulations]


def main() -> int:
    parser = argparse.ArgumentParser(description="Haal ruwe brongegevens op.")
    parser.add_argument("--since", type=date.fromisoformat, required=True)
    parser.add_argument("--out", type=Path, required=True)
    options = parser.parse_args()
    options.out.mkdir(parents=True, exist_ok=True)
    outcomes = ingest(options.since)
    for outcome in outcomes:
        if outcome.error is None:
            path = options.out / f"{outcome.source}.json"
            path.write_text(json.dumps(outcome.data, ensure_ascii=False, indent=1), "utf-8")
        print(f"{outcome.source}: {outcome.error or 'opgehaald'} ({outcome.seconds:.0f} s)")
    return int(any(outcome.error for outcome in outcomes))


if __name__ == "__main__":
    sys.exit(main())
