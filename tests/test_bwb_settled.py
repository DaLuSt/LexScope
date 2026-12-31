"""Oude, afgesloten publicaties vraagt LexScope één keer per week, verdeeld over de dagen."""

from datetime import date, timedelta

import pytest

from lexscope.connectors import bwb

TODAY = date(2026, 12, 31)
WEEK = [TODAY + timedelta(days=n) for n in range(7)]
OLD, RECENT = "stb-2024-7", "stb-2026-1"


def change(publication, day="2024-07-01", kind="wijziging"):
    return {
        **{"publication": publication, "date": day, "change": kind},
        **{"commencement": [], "dossiers": []},
    }


class Source:
    """Het Basiswettenbestand, met een lijst van wat er is gevraagd."""

    def __init__(self, monkeypatch, regulations, changes):
        self.regulations, self.changes, self.asked = regulations, changes, []
        self.titles = {}
        monkeypatch.setattr(bwb, "fetch_regulations", self.search)
        monkeypatch.setattr(bwb, "fetch_regulation", self.read)

    def search(self, publication, *, get):
        self.asked.append(publication)
        return self.regulations.get(publication, [])

    def read(self, regulation, *, get):
        self.asked.append(regulation)
        title = {"text": self.titles.get(regulation, regulation), "status": "officieel"}
        grounds = {"visible": "2024-01-01", "laws": {}, "publications": []}
        return {"title": title, "grounds": grounds, "changes": self.changes.get(regulation, [])}

    def fetch(self, today, known=None, old=(OLD,)):
        """Geef de uitkomst en wat ervoor is gevraagd."""
        self.asked.clear()
        result = bwb.fetch_all(self.regulations, old=old, known=known, today=today)
        return result, sorted(self.asked)


def quiet_day(publication=OLD):
    return next(day for day in WEEK if not bwb._turn(publication, day))


def turn(publication=OLD):
    return next(day for day in WEEK if bwb._turn(publication, day))


@pytest.fixture
def source(monkeypatch):
    return Source(
        monkeypatch,
        {OLD: ["BWBR1", "BWBR2"], RECENT: ["BWBR2", "BWBR3"]},
        {
            "BWBR1": [change(OLD, kind="nieuwe-regeling")],
            "BWBR2": [change(OLD), change(RECENT, "2026-02-01")],
            "BWBR3": [change(RECENT, "2026-02-01")],
        },
    )


def test_een_keer_per_week_met_steeds_dezelfde_uitkomst(source):
    whole, asked = source.fetch(TODAY)
    everything = ["BWBR1", "BWBR2", "BWBR3", OLD, RECENT]
    assert asked == everything
    assert whole["titles"].keys() == {"BWBR1", "BWBR2", "BWBR3"}
    assert whole["grounds"].keys() == {"BWBR1"}
    for day in WEEK:
        result, asked = source.fetch(day, whole)
        assert result == whole and list(result["changes"]) == list(whole["changes"])
        # BWBR2 hoort ook bij de recente publicatie, en wordt dus elke dag gelezen.
        assert asked == (everything if day == turn() else ["BWBR2", "BWBR3", RECENT])


def test_een_correctie_komt_op_de_vaste_dag_binnen(source):
    known, _ = source.fetch(TODAY)
    source.changes["BWBR1"] = [change(OLD, "2024-08-01", "nieuwe-regeling")]
    source.titles["BWBR1"] = "Andere titel"
    source.regulations[OLD] = ["BWBR1", "BWBR2", "BWBR4"]
    assert source.fetch(quiet_day(), known)[0] == known
    renewed, _ = source.fetch(turn(), known)
    assert renewed["changes"]["BWBR1"][0]["date"] == "2024-08-01"
    assert renewed["titles"]["BWBR1"]["text"] == "Andere titel"
    assert "BWBR4" in renewed["regulations"][OLD]


@pytest.mark.parametrize("day", [None, "2099-01-01"])
def test_met_een_open_ingangsdatum_elke_dag(source, day):
    source.changes["BWBR1"] = [change(OLD), change(OLD, day)]
    known, everything = source.fetch(TODAY)
    assert source.fetch(quiet_day(), known)[1] == everything


def test_een_ingangsdatum_die_vandaag_ingaat_staat_niet_meer_open(source):
    day = quiet_day()
    source.changes["BWBR1"] = [change(OLD, day.isoformat())]
    known, _ = source.fetch(TODAY)
    assert OLD not in source.fetch(day, known)[1]
    assert OLD in source.fetch(day - timedelta(days=1), known)[1]


def test_open_datum_bij_een_andere_publicatie(source):
    """De zoekdienst noemt BWBR1 niet bij de recente publicatie, het bestand wel."""
    source.changes["BWBR1"].append(change(RECENT, None))
    known, _ = source.fetch(TODAY)
    source.changes["BWBR1"][-1]["date"] = "2027-01-01"
    result, asked = source.fetch(quiet_day(), known)
    assert "BWBR1" in asked and OLD not in asked
    assert result["changes"]["BWBR1"][-1]["date"] == "2027-01-01"


def test_nieuw_in_beeld_of_niet_oud_wordt_altijd_gevraagd(source):
    known, everything = source.fetch(TODAY)
    assert source.fetch(quiet_day(), known, old=())[1] == everything
    del known["regulations"][OLD]
    assert source.fetch(quiet_day(), known)[1] == everything


def test_publicatie_zonder_regeling_ook_een_keer_per_week(source):
    """Niet elke publicatie staat in het Basiswettenbestand, zoals een verbeterblad."""
    source.regulations[OLD] = []
    known, _ = source.fetch(TODAY)
    result, asked = source.fetch(quiet_day(), known)
    assert OLD not in asked and result["regulations"][OLD] == []


def test_vaste_dagen_verdelen_de_aanvragen():
    numbers = [f"stb-2024-{n}" for n in range(1, 501)]
    days = [[number for number in numbers if bwb._turn(number, day)] for day in WEEK]
    assert sorted(sum(days, [])) == sorted(numbers)
    assert all(50 <= len(asked) <= 95 for asked in days)
