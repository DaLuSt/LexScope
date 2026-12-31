"""Een Nederlands voorstel is ingetrokken als de Tweede Kamer er een intrekkingsbrief bij heeft."""

import json

import pytest

from lexscope.model import DateStatus, Phase, Status
from lexscope.normalize import TWEEDE_KAMER, texts
from tests.test_normalize_netherlands import bwb, law, normalize

LETTER = "Brief houdende intrekking van het wetsvoorstel"


@pytest.fixture
def senate(fixture_bytes):
    """36364: aangenomen door de Tweede Kamer, en ingetrokken voordat de Eerste Kamer besloot."""
    return json.loads(fixture_bytes("tweedekamer/zaak-36364-ingetrokken.json"))["value"][0]


@pytest.fixture
def still_open(fixture_bytes):
    """35825: ingetrokken, maar bij de Tweede Kamer nog niet als afgedaan gemarkeerd."""
    return json.loads(fixture_bytes("tweedekamer/zaak-35825-ingetrokken.json"))["value"][0]


def letter(row):
    (found,) = [d for d in row["Document"] if (d["Onderwerp"] or "").strip() == LETTER]
    return found


def events(dossier):
    return [e for e in dossier.events if e.kind == "ingetrokken"]


def test_ingetrokken_na_de_stemming_in_de_tweede_kamer(senate):
    dossier = normalize([senate])["nl-36364"]
    assert dossier.status == Status(Phase.WITHDRAWN, "2026-05-13", TWEEDE_KAMER, "")
    (event,) = events(dossier)
    assert event.label == "Brief over intrekking gepubliceerd"
    assert (event.date, event.date_status) == ("2026-05-13", DateStatus.ESTABLISHED)
    assert letter(senate)["Nummer"] in event.url
    assert any(e.kind == "tk-aangenomen" for e in dossier.events)


def test_nog_niet_afgedaan_staat_erbij(still_open):
    status = normalize([still_open])["nl-35825"].status
    assert (status.phase, status.date) == (Phase.WITHDRAWN, "2026-01-13")
    assert status.uncertainty == texts.STILL_MARKED_OPEN
    still_open["Afgedaan"] = True
    assert normalize([still_open])["nl-35825"].status.uncertainty == ""


@pytest.mark.parametrize(
    "subject",
    [
        "Brief houdende intrekking van het voorstel",
        "Brief houdende intrekking van het voorstel van Rijkswet Aruba financieel toezicht",
        "Brief  houdende intrekking van het wetsvoorstel ",
        "Brief houdende overname en intrekking van het wetsvoorstel",
        "Brief van het lid Van Voorbeeld houdende intrekking van het wetsvoorstel",
        "Brief van het lid Van Voorbeeld ter overname en intrekking van het voorstel van wet",
        "Brief houdende intrekking van het wetsvoorstel een titel (36364)",
        "Brief houdende intrekking van het wetsvoorstel (Kamerstuk 36 364)",
    ],
)
def test_vaste_formulering(senate, subject):
    letter(senate)["Onderwerp"] = subject
    assert normalize([senate])["nl-36364"].status.phase is Phase.WITHDRAWN


@pytest.mark.parametrize(
    "subject",
    [
        "Toelichting op de intrekking van het wetsvoorstel",
        "Brief houdende verzoek tot intrekking van het wetsvoorstel",
        "Brief houdende intrekking van het intrekking voorstel van wet",
        "Brief houdende intrekking van het amendement",
        "Brief van de vaste commissie over intrekking van het behandelvoorbehoud bij een voorstel",
        "Uitstel van de brief houdende intrekking van het wetsvoorstel",
        "Brief houdende intrekking van het wetsvoorstel met een ander nummer (35825)",
        "Brief houdende intrekking van het wetsvoorstel (Kamerstuk 35 825)",
        None,
    ],
)
def test_andere_brief_verandert_niets(senate, subject):
    """Ook niet als de brief een ander voorstel intrekt."""
    letter(senate)["Onderwerp"] = subject
    dossier = normalize([senate])["nl-36364"]
    assert dossier.status.phase is Phase.TK_ADOPTED
    assert events(dossier) == []


def test_andere_soort_document_telt_niet(senate):
    letter(senate)["Soort"] = "Brief commissie"
    assert normalize([senate])["nl-36364"].status.phase is Phase.TK_ADOPTED


def test_brief_van_een_kamerlid_telt_ook(still_open):
    letter(still_open)["Soort"] = "Brief lid / fractie"
    assert normalize([still_open])["nl-35825"].status.phase is Phase.WITHDRAWN


def test_publicatie_in_het_staatsblad_gaat_voor(senate):
    published = normalize([senate], [law(dossiers=("36364",))], bwb(dossiers=("36364",)))
    assert published["nl-36364"].status.phase is Phase.PUBLISHED


@pytest.mark.parametrize(
    ("outcome", "phase"),
    [
        ("aangenomen", Phase.EK_ADOPTED),
        ("verworpen", Phase.REJECTED),
        (None, Phase.WITHDRAWN),  # Alleen gemeld dat er een besluit is, niet welk.
    ],
)
def test_besluit_van_de_eerste_kamer_gaat_voor(senate, outcome, phase):
    """Na dat besluit kan een voorstel niet meer worden ingetrokken (Grondwet, artikel 86)."""
    decision = {"Id": "x", "Nummer": "2026D1", "Soort": "Brief Eerste Kamer", "Ondernummer": None}
    decision |= {"Titel": "Een wet", "Onderwerp": "Besluit Eerste Kamer", "Datum": "2026-04-01"}
    senate["Document"].append(decision | {"Uitkomst": outcome})
    assert normalize([senate])["nl-36364"].status.phase is phase


def test_verworpen_blijft_verworpen(senate):
    for item in senate["Besluit"]:
        item["Soort"] = item["Soort"].replace("Stemmen - aangenomen", "Stemmen - verworpen")
    assert normalize([senate])["nl-36364"].status.phase is Phase.REJECTED


def test_twee_brieven_geven_de_eerste_datum(senate):
    """Een herdruk trekt het voorstel niet opnieuw in."""
    again = {**letter(senate), "Nummer": "2026D9", "Datum": "2026-06-01T00:00:00"}
    senate["Document"].append(again)
    dossier = normalize([senate])["nl-36364"]
    assert [e.date for e in events(dossier)] == ["2026-05-13"]
    assert dossier.status.date == "2026-05-13"
