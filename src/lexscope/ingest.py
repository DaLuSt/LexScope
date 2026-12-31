"""Haal de ruwe gegevens van alle bronnen op. Een storing bij één bron raakt de andere niet."""

import time
import traceback
from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, timedelta

from lexscope.connectors import bwb, cellar, eerste_kamer, handelingen, staatsblad, tweede_kamer
from lexscope.http import SourceError
from lexscope.normalize import BWB, CELLAR, EU_RULES, STAATSBLAD, TWEEDE_KAMER, VOORHANG
from lexscope.normalize.netherlands import dossier_number
from lexscope.site import sectors

# Zo lang na het verschijnen is een publicatie oud genoeg om niet meer elke dag na te vragen.
OLD_DAYS = 2 * 365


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


def _load_publications(since: date, previous: list[dict], bills: list[dict]) -> list[dict]:
    older = {dossier_number(bill) for bill in bills if bill["Datum"][:10] < since.isoformat()}
    publications = staatsblad.fetch_publications(since) + staatsblad.fetch_earlier(older, since)
    staatsblad.add_advice(publications, previous, since)
    return publications


def _load_eu(since: date, previous: dict) -> dict:
    proposals = cellar.fetch_proposals(since, known=previous.get("proposals", {}))
    acts = cellar.fetch_acts(since, known=previous.get("acts", {}), proposals=proposals)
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


def _run_bwb(publications: Outcome, previous: dict | None, today: date) -> Outcome:
    if publications.error:
        reason = "overgeslagen: Staatsblad is niet opgehaald"
        return Outcome(BWB, None, reason, 0, skipped=True)
    limit = (today - timedelta(days=OLD_DAYS)).isoformat()
    old = {item["id"] for item in publications.data if item["published"] < limit}
    wanted = [item["id"] for item in publications.data]
    return _run(BWB, lambda: bwb.fetch_all(wanted, old=old, known=previous, today=today))


def _run_eu_rules(legislation: Outcome, known: list[dict], today: date) -> Outcome:
    if legislation.error:
        reason = "overgeslagen: de EU-wetgeving is niet opgehaald"
        return Outcome(EU_RULES, None, reason, 0, skipped=True)
    return _run(EU_RULES, lambda: cellar.fetch_upcoming_rules(today, known))


def ingest(since: date, previous: Mapping[str, object], today: date) -> dict[str, Outcome]:
    """Haal alles op. `previous` zijn de vorige ruwe gegevens; die dossiers blijven gevolgd.

    Ontbreekt daarin het Basiswettenbestand, dan wordt alles daarvan opnieuw gevraagd.
    """
    bills = previous.get(TWEEDE_KAMER, [])
    decrees = previous.get(STAATSBLAD, [])
    legislation = previous.get(CELLAR, {})
    with ThreadPoolExecutor() as pool:
        union = pool.submit(_run, CELLAR, lambda: _load_eu(since, legislation))
        # Pas na de EU-wetgeving: beide vragen dezelfde dienst.
        rules = pool.submit(
            lambda: _run_eu_rules(union.result(), previous.get(EU_RULES, []), today)
        )
        chamber = _run(TWEEDE_KAMER, lambda: _load_bills(since, bills))
        # Pas na de wetsvoorstellen: beide vragen dezelfde dienst.
        listed = pool.submit(_run, VOORHANG, lambda: tweede_kamer.fetch_voorhang(since))
        # Bij een storing of een afgekeurd antwoord blijven de vorige voorstellen gelden, dus daar
        # horen ook wetten bij.
        current = bills + (chamber.data or [])
        publications = _run(STAATSBLAD, lambda: _load_publications(since, decrees, current))
        regulations = _run_bwb(publications, previous.get(BWB), today)
        separate = [listed.result(), rules.result()]
        outcomes = [chamber, union.result(), publications, regulations, *separate]
    return {outcome.source: outcome for outcome in outcomes}
