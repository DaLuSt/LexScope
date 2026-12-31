"""Contracttests tegen de echte bronnen, met een klein venster. Uitvoeren met: pytest -m live"""

from datetime import date, timedelta

import pytest

from lexscope.connectors import bwb, cellar, eerste_kamer, handelingen, staatsblad, tweede_kamer
from lexscope.normalize import uitvoeringsregels, voorhang
from lexscope.validate import rules

pytestmark = pytest.mark.live
SINCE = date.today() - timedelta(days=120)


def test_tweede_kamer():
    bills = tweede_kamer.fetch_bills(SINCE)
    assert len(bills) > 50
    assert all(len(bill["Kamerstukdossier"]) == 1 for bill in bills)


def test_voorhang():
    items, left_out = voorhang.normalize(tweede_kamer.fetch_voorhang(SINCE))
    assert len(items) > 10
    assert len(left_out) < 5
    assert rules.check_voorhang(items, date.today().isoformat()) == []


def test_brief_van_de_eerste_kamer():
    letter = {"Id": "9f756167-4f28-4932-ab16-a097d8f35f55", "Soort": eerste_kamer.LETTER}
    bill = {"Kamerstukdossier": [{"Nummer": 36937}], "Document": [letter]}
    eerste_kamer.add_outcomes([bill], [])
    assert letter["Uitkomst"] == "aangenomen"


def test_handelingen_van_de_eerste_kamer():
    bill = {
        "Id": "zaak",
        "Kamerstukdossier": [{"Nummer": 36704, "Toevoeging": None}],
        "Document": [{"Uitkomst": None}],
    }
    handelingen.add_votes([bill], [])
    assert [item["Uitkomst"] for item in bill["Handelingen"]] == ["verworpen"]


def test_staatsblad_met_en_zonder_kleine_paginas():
    publications = staatsblad.fetch_publications(SINCE)
    assert len(publications) > 20
    paged = staatsblad.fetch_publications(SINCE, page_size=25)
    assert {p["id"] for p in paged} == {p["id"] for p in publications}


def test_adviezen_van_de_raad_van_state():
    decree = {"id": "stb-2025-388", "advice": ["W13.25.00174/III"], "dossiers": ["29515;397"]}
    staatsblad.add_advice([decree], [], date(2025, 12, 1))
    assert [item["id"] for item in decree["advice_documents"]] == ["stcrt-2025-41036"]


def test_eu_voorstellen_en_handelingen():
    assert all(p["events"] for p in cellar.fetch_proposals(SINCE, runs=3).values())
    acts = cellar.fetch_acts(SINCE, runs=3)
    assert len(acts) > 5
    assert all(act["in_force"] for act in acts.values())


def test_eu_uitvoeringsregels_die_nog_ingaan():
    today = date.today()
    items, waiting = uitvoeringsregels.normalize(
        cellar.fetch_upcoming_rules(today, runs=3), today.isoformat()
    )
    assert len(items) > 10
    assert len(waiting) < 10
    assert all(item["based_on"] for item in items)
    assert rules.check_eu_rules(items) == []


def test_eu_nederlandse_omzetting():
    measures = cellar.fetch_dutch_measures(["32019L1937"], runs=3)
    assert any(m["number"] and m["date"] for m in measures)


def test_eu_nederlandse_namen():
    labels = cellar.fetch_labels(["event/PUB_OJ", "corporate-body/EP"], runs=3)
    assert labels["event/PUB_OJ"] == "Publicatie in het Publicatieblad"
    assert labels["corporate-body/EP"] == "Europees Parlement"


def test_eu_engelse_titel_en_namen():
    codes = ["event/PUB_OJ", "eurovoc/4658"]
    found = cellar.fetch_english({"32024L3237": {"amends": ["32015L0413"]}}, codes, {})
    assert found["amended_en"]["32015L0413"].startswith("Directive (EU) 2015/413")
    assert found["labels_en"] == {
        "event/PUB_OJ": "Publication in the Official Journal",
        "eurovoc/4658": "commercial vehicle",
    }


def test_bwb_gefaseerde_inwerkingtreding():
    result = bwb.fetch_all(["stb-2026-27"])
    dates = {c["date"] for changes in result["changes"].values() for c in changes}
    assert {"2027-01-01", "2028-01-01"} <= dates
    assert result["titles"].keys() == result["changes"].keys()
    assert {item["status"] for item in result["titles"].values()} <= {"officieel", "redactioneel"}


def test_bwb_noemt_het_dossier_waaruit_een_wet_voortkomt():
    """Het Staatsblad noemt hier ook 36512, 36824; alleen 36881 is het eigen dossier."""
    result = bwb.fetch_all(["stb-2026-155"])
    dossiers = {d for changes in result["changes"].values() for c in changes for d in c["dossiers"]}
    assert dossiers == {"36881"}
