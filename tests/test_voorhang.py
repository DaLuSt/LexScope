"""De lijst met voorhangzaken: ophalen, omzetten, controleren en los van de dossiers opslaan."""

import copy
import json
from datetime import date

import pytest

from lexscope.connectors import tweede_kamer
from lexscope.http import SourceError
from lexscope.normalize import VOORHANG, voorhang
from lexscope.store import files
from lexscope.validate import rules
from tests.test_update import changes, run

SINCE = date(2024, 12, 24)
TODAY = "2026-12-24"


@pytest.fixture
def cases(fixture_bytes):
    """Drie echte zaken; bij de laatste ontbreekt de brief."""
    return json.loads(fixture_bytes("tweedekamer/voorhang.json"))["value"]


def test_vraagt_voorhang_zonder_verdragen_en_zonder_namen(fixture_bytes):
    requests = []

    def get(url, params):
        requests.append(params)
        return fixture_bytes("tweedekamer/voorhang.json")

    assert len(tweede_kamer.fetch_voorhang(SINCE, get=get)) == 3
    (request,) = requests
    assert request["$filter"] == (
        "Voorhang ne null and Soort ne 'Verdrag' and Verwijderd eq false "
        "and not contains(Voorhang,'Rijkswet goedkeuring en bekendmaking verdragen') "
        "and Datum ge 2024-12-24T00:00:00Z"
    )
    assert "Actor" not in request["$expand"]


def test_ontbrekend_veld_is_een_fout(cases):
    del cases[0]["Termijn"]
    body = json.dumps({"value": cases, "@odata.count": 3}).encode()
    with pytest.raises(SourceError, match="velden ontbreken: Termijn"):
        tweede_kamer.fetch_voorhang(SINCE, get=lambda url, params: body)


def test_echte_zaken(cases):
    items, left_out = voorhang.normalize(cases)
    # Nieuwste brief eerst.
    assert items == [
        {
            "id": "2026Z18173",
            "subject": "Voorhang van het ontwerp van het Tijdelijk besluit peuter-kleutergroepen",
            "article": "Artikel 180, achtste lid, van de Wet op het primair onderwijs en "
            "artikel 3.4 van de Wet kinderopvang (lichte voorhang)",
            "date": "2026-09-07",
            "end_date": "2026-10-05",
            "url": "https://www.tweedekamer.nl/kamerstukken/detail?id=2026D41534&did=2026D41534",
        },
        {
            "id": "2025Z12170",
            "subject": "Ontwerpbesluit tot wijziging van het Besluit kinderopvangtoeslag in "
            "verband met de indexatie per 1 januari 2026 van de toetsingsinkomens en de maximum "
            "uurprijzen en een verhoging van de toeslagpercentages",
            "article": "Artikel 3.4 van de Wet kinderopvang (lichte voorhang)",
            "date": "2025-06-13",
            "end_date": "2025-07-11",
            "url": "https://www.tweedekamer.nl/kamerstukken/detail?id=2025D27800&did=2025D27800",
        },
    ]
    # Zonder brief is er geen datum en geen link. Een ander stuk is geen vervanging.
    assert left_out == ["2026Z11610"]
    assert rules.check_voorhang(items, TODAY) == []


def test_zonder_einddatum_blijft_die_onbekend(cases):
    cases[0]["Termijn"] = None
    items, _ = voorhang.normalize(cases)
    assert items[-1]["end_date"] is None
    assert rules.check_voorhang(items, TODAY) == []


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"end_date": "2026-09-01"}, "2026Z18173: einddatum ligt vóór de brief"),
        ({"date": "2026-12-25", "end_date": "2027-01-25"}, "brief ligt in de toekomst"),
        ({"end_date": "2026-02-30"}, "ongeldige datum"),
        ({"article": ""}, "'' should be non-empty"),
        ({"url": "https://example.org/"}, "does not match"),
        ({"id": "2025Z12170"}, "2025Z12170 komt vaker voor"),
    ],
)
def test_onmogelijke_lijst_wordt_geweigerd(cases, change, message):
    items, _ = voorhang.normalize(cases)
    items[0].update(change)
    assert any(message in found for found in rules.check_voorhang(items, TODAY))


@pytest.fixture
def filled(raw, cases):
    """Genoeg zaken om een afwijking te kunnen zien."""
    raw[VOORHANG] = [{**copy.deepcopy(cases[0]), "Nummer": f"2026Z{n}"} for n in range(100, 140)]
    return raw


def test_staat_los_van_de_dossiers(tmp_path, filled, raw):
    run(tmp_path / "met", filled)
    dataset = files.read(tmp_path / "met")
    assert dataset.voorhang == files.read_voorhang(tmp_path / "met")
    assert len(dataset.voorhang.pop("items")) == 40
    assert dataset.voorhang == {
        "status": "in orde",
        "last_attempt": "2026-12-24T04:00:00+00:00",
        "data_from": "2026-12-24T04:00:00+00:00",
        "last_error": None,
    }
    assert VOORHANG not in dataset.sources | dataset.raw
    assert not any("2026Z100" in json.dumps(record) for record in dataset.records.values())


def test_nog_nooit_opgehaald(tmp_path):
    assert files.read(tmp_path).voorhang == {}


def fails(raw):
    return {"failing": [VOORHANG]}


def loses(raw):
    del raw[VOORHANG][:2]
    return {}


def empties(raw):
    raw[VOORHANG] = []
    return {}


def breaks(raw):
    raw[VOORHANG][0]["Voorhang"] = None
    return {}


@pytest.mark.parametrize(
    ("harm", "status", "message"),
    [
        (fails, "storing", "HTTP 503"),
        (loses, "afwijking", "2 van de 40 bekende records ontbreken"),
        (empties, "afwijking", "geen records ontvangen"),
        (breaks, "afwijking", "verwerking mislukt: AttributeError"),
    ],
)
def test_probleem_met_de_lijst_raakt_de_dossiers_niet(tmp_path, filled, harm, status, message):
    run(tmp_path, filled)
    before = files.read(tmp_path)
    report = run(tmp_path, filled, days=1, **harm(filled))
    after = files.read(tmp_path)

    assert report.published
    assert after.meta["generated"].startswith("2026-12-25")
    assert {state["status"] for state in after.sources.values()} == {"in orde"}
    assert changes(tmp_path) == []

    assert after.voorhang["items"] == before.voorhang["items"]
    assert after.voorhang["data_from"] == "2026-12-24T04:00:00+00:00"
    assert after.voorhang["last_attempt"] == "2026-12-25T04:00:00+00:00"
    assert (after.voorhang["status"], after.voorhang["last_error"]["kind"]) == (status, status)
    assert message in after.voorhang["last_error"]["message"]
    (signal,) = [s for s in report.signals if s.source == VOORHANG and s.active]
    assert signal.kind == status


def test_storing_bij_de_eerste_keer(tmp_path, raw):
    assert run(tmp_path, raw, failing=[VOORHANG]).published
    found = files.read_voorhang(tmp_path)
    assert (found["status"], found["data_from"], found["items"]) == ("storing", None, [])


def test_nagekeken_afwijking_en_herstel(tmp_path, filled):
    run(tmp_path, filled)
    loses(filled)
    run(tmp_path, filled, days=1)
    run(tmp_path, filled, days=2, accept=[VOORHANG])
    found = files.read_voorhang(tmp_path)
    assert (found["status"], len(found["items"])) == ("in orde", 38)
    assert found["last_error"]["time"].startswith("2026-12-25")


def test_geblokkeerde_dossiers_houden_de_lijst_niet_tegen(tmp_path, filled):
    run(tmp_path, filled)
    filled["officiele-publicaties"][0]["url"] = "javascript:alert(1)"
    filled["eu-cellar"]["acts"]["32026R0001"]["in_force"] = ["2026-02-30"]
    assert not run(tmp_path, filled, days=1).published
    assert files.read_voorhang(tmp_path)["data_from"].startswith("2026-12-25")


def test_weggelaten_zaak_wordt_gemeld(tmp_path, raw, cases):
    raw[VOORHANG] = cases
    lines = run(tmp_path, raw).lines
    assert "let op: voorhang: 2026Z11610 heeft niet precies één brief en is weggelaten" in lines
