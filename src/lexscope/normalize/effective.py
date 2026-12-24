"""Inwerkingtreding: van datums naar fase. Gedeeld door Nederland en de EU."""

from collections.abc import Iterable

from lexscope.model import Phase


def phase_in_force(dates: Iterable[str | None], today: str) -> tuple[Phase, str] | None:
    """Geef de fase met de datum waarop die inging, of None als nog niets in werking is."""
    known = {day for day in dates if day}
    reached = {day for day in known if day <= today}
    if not reached:
        return None
    if None in set(dates) or known - reached:
        return Phase.PARTLY_IN_FORCE, min(reached)
    return Phase.IN_FORCE, max(reached)
