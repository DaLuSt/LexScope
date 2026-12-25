from datetime import date

import pytest

from lexscope import ingest
from lexscope.http import SourceError


@pytest.fixture
def sources(monkeypatch):
    monkeypatch.setattr(
        ingest.tweede_kamer, "fetch_bills", lambda since, known: [{"Id": "a", "known": known}]
    )
    monkeypatch.setattr(
        ingest.staatsblad, "fetch_publications", lambda since: [{"id": "stb-2026-1"}]
    )
    monkeypatch.setattr(ingest.tweede_kamer, "fetch_voorhang", lambda since: [])
    monkeypatch.setattr(ingest.staatsblad, "add_advice", lambda items, previous, since: None)
    monkeypatch.setattr(ingest.cellar, "fetch_proposals", lambda since, known: {})
    monkeypatch.setattr(ingest.cellar, "fetch_acts", lambda since, known: {})
    monkeypatch.setattr(ingest.cellar, "fetch_english", lambda acts, codes, previous: {})
    monkeypatch.setattr(ingest.bwb, "fetch_all", lambda ids: {"ids": list(ids)})
    return monkeypatch


def fail(*args, **kwargs):
    raise SourceError("HTTP 503")


def outcomes(previous=None):
    return ingest.ingest(date(2024, 12, 24), previous or {})


def test_alle_bronnen(sources):
    result = outcomes()
    assert {name: o.error for name, o in result.items()} == dict.fromkeys(
        ["tweede-kamer", "voorhang", "officiele-publicaties", "eu-cellar", "bwb"]
    )
    assert result["bwb"].data == {"ids": ["stb-2026-1"]}


def test_bekende_handelingen_gaan_mee(sources):
    act = {"celex": "32026R0001", "type": ["REG"], "amends": []}
    sources.setattr(ingest.cellar, "fetch_acts", lambda since, known: known)
    sources.setattr(ingest.cellar, "fetch_labels", lambda codes: {})
    data = outcomes({"eu-cellar": {"proposals": {}, "acts": {"32026R0001": act}}})["eu-cellar"].data
    assert data["acts"] == {"32026R0001": act}


def test_storing_bij_een_bron_raakt_andere_niet(sources):
    sources.setattr(ingest.cellar, "fetch_acts", fail)
    result = outcomes()
    assert result["eu-cellar"].error == "HTTP 503"
    assert result["eu-cellar"].data is None
    assert all(o.error is None for name, o in result.items() if name != "eu-cellar")


@pytest.mark.parametrize(
    ("function", "source"), [("fetch_voorhang", "voorhang"), ("fetch_bills", "tweede-kamer")]
)
def test_voorhang_en_wetsvoorstellen_raken_elkaar_niet(sources, function, source):
    sources.setattr(ingest.tweede_kamer, function, fail)
    assert [name for name, outcome in outcomes().items() if outcome.error] == [source]


def test_onverwachte_fout_raakt_andere_niet(sources):
    sources.setattr(ingest.bwb, "fetch_all", lambda ids: 1 / 0)
    result = outcomes()
    assert result["bwb"].error == "onverwachte fout: ZeroDivisionError: division by zero"
    assert all(o.error is None for name, o in result.items() if name != "bwb")


def test_bwb_wacht_op_staatsblad(sources):
    sources.setattr(ingest.staatsblad, "fetch_publications", fail)
    result = outcomes()
    assert result["bwb"].error == "overgeslagen: Staatsblad is niet opgehaald"
    assert [name for name, outcome in result.items() if outcome.skipped] == ["bwb"]


def test_gelezen_brief_van_de_eerste_kamer_blijft_bewaard(sources):
    letter = {"Id": "b", "Soort": "Brief Eerste Kamer"}
    sources.setattr(
        ingest.tweede_kamer, "fetch_bills", lambda since, known: [{"Id": "a", "Document": [letter]}]
    )
    previous = {"Id": "a", "Document": [{**letter, "Uitkomst": "verworpen"}]}
    result = outcomes({"tweede-kamer": [previous]})
    assert result["tweede-kamer"].data == [previous]


def test_adviezen_gaan_uit_van_de_vorige_publicaties(sources):
    def add_advice(items, previous, since):
        items[0]["advice_documents"] = previous

    sources.setattr(ingest.staatsblad, "add_advice", add_advice)
    (item,) = outcomes()["officiele-publicaties"].data
    assert item["advice_documents"] == []
    (item,) = outcomes({"officiele-publicaties": [{"id": "oud"}]})["officiele-publicaties"].data
    assert item["advice_documents"] == [{"id": "oud"}]


def test_titels_gaan_uit_van_de_vorige_gegevens(sources):
    sources.setattr(ingest.cellar, "fetch_amended_titles", lambda acts, known: known)
    assert outcomes()["eu-cellar"].data["amended"] == {}
    previous = {"eu-cellar": {"proposals": {}, "acts": {}, "amended": {"32020R0001": "Titel"}}}
    assert outcomes(previous)["eu-cellar"].data["amended"] == {"32020R0001": "Titel"}


def test_engels_staat_naast_het_nederlands_en_gaat_uit_van_de_vorige_gegevens(sources):
    act = {"type": ["REG"], "amends": [], "subjects": ["TRAN"], "authors": ["EP"]}
    sources.setattr(ingest.cellar, "fetch_acts", lambda since, known: {"32026R0001": act})
    sources.setattr(ingest.cellar, "fetch_labels", lambda codes: {"dutch": sorted(codes)})
    seen = []

    def fetch_english(acts, codes, previous):
        seen.append((list(acts), codes, previous))
        return {"amended_en": {}, "labels_en": {"corporate-body/EP": "European Parliament"}}

    sources.setattr(ingest.cellar, "fetch_english", fetch_english)
    previous = {"proposals": {}, "acts": {}, "labels_en": {}}
    data = outcomes({"eu-cellar": previous})["eu-cellar"].data
    assert data["labels_en"] == {"corporate-body/EP": "European Parliament"}
    own = {"corporate-body/EP", "subject-matter/TRAN"}
    assert data["labels"] == {"dutch": sorted(own)}
    ((acts, codes, known),) = seen
    assert (acts, known) == (["32026R0001"], previous)
    # De trefwoorden waar de sectorpagina een naam van toont, komen erbij.
    assert {code.partition("/")[0] for code in codes - own} == {"eurovoc"}
    assert "eurovoc/4658" in codes


def test_bekende_dossiers_blijven_gevolgd(sources):
    seen = {}
    sources.setattr(
        ingest.cellar, "fetch_proposals", lambda since, known: seen.update(eu=known) or {}
    )
    previous = {
        "tweede-kamer": [{"Id": "oud"}],
        "eu-cellar": {"proposals": {"52019PC0001": {}}, "acts": {}},
    }
    result = outcomes(previous)
    assert result["tweede-kamer"].data == [{"Id": "a", "known": ["oud"]}]
    assert seen == {"eu": {"52019PC0001": {}}}
