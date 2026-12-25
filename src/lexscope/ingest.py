"""Haal de ruwe gegevens van alle bronnen op. Een storing bij één bron raakt de andere niet."""

import time
import traceback
from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date

from lexscope.connectors import bwb, cellar, eerste_kamer, handelingen, staatsblad, tweede_kamer
from lexscope.http import SourceError
from lexscope.normalize import BWB, CELLAR, STAATSBLAD, TWEEDE_KAMER, VOORHANG
from lexscope.site import sectors


@dataclass(frozen=True)
class Outcome:
    source: str
    data: object | None
    error: str | None
    seconds: float
    skipped: bool = False  # Niet opgehaald, omdat een andere bron uitviel.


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


def _load_bills(since: date, previous: list[dict]) -> list[dict]:
    bills = tweede_kamer.fetch_bills(since, known=[item["Id"] for item in previous])
    eerste_kamer.add_outcomes(bills, previous)
    handelingen.add_votes(bills, previous)
    return bills


def _load_publications(since: date, previous: list[dict]) -> list[dict]:
    publications = staatsblad.fetch_publications(since)
    staatsblad.add_advice(publications, previous, since)
    return publications


def _load_eu(since: date, previous: dict) -> dict:
    proposals = cellar.fetch_proposals(since, known=previous.get("proposals", {}))
    acts = cellar.fetch_acts(since, known=previous.get("acts", {}))
    codes = {f"event/{event['type']}" for item in proposals.values() for event in item["events"]}
    for item in (*proposals.values(), *acts.values()):
        codes |= {f"subject-matter/{code}" for code in item.get("subjects", [])}
        bodies = item.get("authors", []) + item.get("service", [])
        codes |= {f"corporate-body/{code}" for code in bodies}
    # De sectorpagina toont de namen van deze trefwoorden.
    keywords = {f"eurovoc/{code}" for code in sectors.load().keywords}
    directives = [celex for celex, act in acts.items() if "DIR" in act["type"]]
    return {
        "proposals": proposals,
        "acts": acts,
        "measures": cellar.fetch_dutch_measures(directives),
        "labels": cellar.fetch_labels(codes),
        "amended": cellar.fetch_amended_titles(acts, previous.get("amended", {})),
        **cellar.fetch_english(acts, codes | keywords, previous),
    }


def _run_chamber(since: date, previous: list[dict]) -> list[Outcome]:
    """Na elkaar, want beide vragen dezelfde dienst."""
    return [
        _run(TWEEDE_KAMER, lambda: _load_bills(since, previous)),
        _run(VOORHANG, lambda: tweede_kamer.fetch_voorhang(since)),
    ]


def _run_bwb(publications: Outcome) -> Outcome:
    if publications.error:
        reason = "overgeslagen: Staatsblad is niet opgehaald"
        return Outcome(BWB, None, reason, 0, skipped=True)
    return _run(BWB, lambda: bwb.fetch_all(item["id"] for item in publications.data))


def ingest(since: date, previous: Mapping[str, object]) -> dict[str, Outcome]:
    """Haal alles op. `previous` zijn de vorige ruwe gegevens; die dossiers blijven gevolgd."""
    bills = previous.get(TWEEDE_KAMER, [])
    decrees = previous.get(STAATSBLAD, [])
    legislation = previous.get(CELLAR, {})
    with ThreadPoolExecutor() as pool:
        chamber = pool.submit(_run_chamber, since, bills)
        union = pool.submit(_run, CELLAR, lambda: _load_eu(since, legislation))
        publications = _run(STAATSBLAD, lambda: _load_publications(since, decrees))
        regulations = _run_bwb(publications)
        outcomes = [*chamber.result(), union.result(), publications, regulations]
    return {outcome.source: outcome for outcome in outcomes}
