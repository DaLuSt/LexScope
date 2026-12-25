import json
from datetime import date

import pytest

from lexscope.connectors.tweede_kamer import EXPAND, fetch_bills
from lexscope.http import SourceError

SINCE = date(2024, 12, 24)


def pages(*answers):
    requests = []

    def get(url, params):
        requests.append(params)
        return json.dumps(answers[len(requests) - 1]).encode()

    get.requests = requests
    return get


def page(fixture_bytes, total, *ids):
    row = json.loads(fixture_bytes("tweedekamer/zaak-36932-aangenomen.json"))["value"][0]
    return {"@odata.count": total, "value": [{**row, "Id": i} for i in ids]}


def test_leest_echt_antwoord(fixture_bytes):
    body = fixture_bytes("tweedekamer/zaak-36932-aangenomen.json")
    (bill,) = fetch_bills(SINCE, get=lambda url, params: body)
    assert bill["Kamerstukdossier"][0]["Nummer"] == 36932
    votes = [b for b in bill["Besluit"] if b["Soort"] == "Stemmen - zonder stemming aannemen"]
    assert votes[0]["Agendapunt"]["Activiteit"]["Datum"].startswith("2026-09-17")
    assert any(d["Soort"] == "Brief Eerste Kamer" for d in bill["Document"])


def test_vraagt_ook_begrotingswetten(fixture_bytes):
    body = fixture_bytes("tweedekamer/zaak-36945-IIA-begroting.json")
    get = pages(json.loads(body))
    (bill,) = fetch_bills(SINCE, get=get)
    assert "Soort eq 'Begroting'" in get.requests[0]["$filter"]
    assert (bill["Soort"], bill["Kamerstukdossier"][0]["Toevoeging"]) == ("Begroting", "IIA")


def test_haalt_alle_paginas_op(fixture_bytes):
    get = pages(page(fixture_bytes, 3, "a", "b"), page(fixture_bytes, 3, "c"))
    assert [bill["Id"] for bill in fetch_bills(SINCE, get=get)] == ["a", "b", "c"]
    assert [request["$skip"] for request in get.requests] == ["0", "2"]


@pytest.mark.parametrize("second", [["b"], []], ids=["dubbel", "leeg"])
def test_onvolledige_lijst_is_een_fout(fixture_bytes, second):
    get = pages(page(fixture_bytes, 3, "a", "b"), page(fixture_bytes, 3, *second))
    with pytest.raises(SourceError, match="2 zaken ontvangen, 3 verwacht"):
        fetch_bills(SINCE, get=get)


def test_hernoemd_veld_is_een_fout(fixture_bytes):
    answer = page(fixture_bytes, 1, "a")
    answer["value"][0]["GestartOp"] = answer["value"][0].pop("Datum")
    with pytest.raises(SourceError, match="velden ontbreken: Datum"):
        fetch_bills(SINCE, get=pages(answer))


def test_foutantwoord_is_een_fout(fixture_bytes):
    body = fixture_bytes("tweedekamer/fout-top-limiet.json")
    with pytest.raises(SourceError, match="geen OData"):
        fetch_bills(SINCE, get=lambda url, params: body)


def test_vraagt_geen_namen_van_personen(fixture_bytes):
    assert "$select=Id,Rol,Functie,Afkorting;" in EXPAND
    for name in ("zaak-36932-aangenomen", "zaak-36777-verworpen", "zaak-36945-IIA-begroting"):
        assert b'"Naam"' not in fixture_bytes(f"tweedekamer/{name}.json")


def test_afgedaan_voorstel_blijft_gevolgd(fixture_bytes):
    old, new = "3f931a5b-d304-47d3-a11b-e53934b1d611", "436d0dde-0c4c-4b96-a3f7-08625abf1d7b"
    get = pages(page(fixture_bytes, 1, new), page(fixture_bytes, 1, old))
    bills = fetch_bills(SINCE, known=[old, new], get=get)
    assert [bill["Id"] for bill in bills] == [old, new]
    assert get.requests[1]["$filter"] == f"Id in ({old}) and Verwijderd eq false"


def test_vreemd_id_komt_niet_in_de_vraag(fixture_bytes):
    get = pages(page(fixture_bytes, 0))
    with pytest.raises(ValueError, match="UUID"):
        fetch_bills(SINCE, known=["1) or (true"], get=get)


def test_los_surrogaat_wordt_vervangen(fixture_bytes):
    """Zo'n teken is niet op te slaan en mag de hele bron niet tegenhouden."""
    answer = page(fixture_bytes, 1, "a")
    answer["value"][0]["Titel"] = "Wet \ud800 \N{SCROLL}"
    (bill,) = fetch_bills(SINCE, get=pages(answer))
    assert bill["Titel"] == "Wet \ufffd \N{SCROLL}"
