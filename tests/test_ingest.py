import json
from datetime import date

import pytest

from lexscope import ingest
from lexscope.http import SourceError


@pytest.fixture
def sources(monkeypatch):
    monkeypatch.setattr(ingest.tweede_kamer, "fetch_bills", lambda since: [{"Id": "a"}])
    monkeypatch.setattr(
        ingest.staatsblad, "fetch_publications", lambda since: [{"id": "stb-2026-1"}]
    )
    monkeypatch.setattr(ingest.cellar, "fetch_proposals", lambda since: {})
    monkeypatch.setattr(ingest.cellar, "fetch_acts", lambda since: {})
    monkeypatch.setattr(ingest.bwb, "fetch_all", lambda ids: {"ids": list(ids)})
    return monkeypatch


def fail(*args):
    raise SourceError("HTTP 503")


def outcomes():
    return {o.source: o for o in ingest.ingest(date(2024, 12, 24))}


def test_alle_bronnen(sources):
    result = outcomes()
    assert {name: o.error for name, o in result.items()} == dict.fromkeys(
        ["tweede-kamer", "officiele-publicaties", "eu-cellar", "bwb"]
    )
    assert result["bwb"].data == {"ids": ["stb-2026-1"]}


def test_storing_bij_een_bron_raakt_andere_niet(sources):
    sources.setattr(ingest.cellar, "fetch_acts", fail)
    result = outcomes()
    assert result["eu-cellar"].error == "HTTP 503"
    assert result["eu-cellar"].data is None
    assert all(o.error is None for name, o in result.items() if name != "eu-cellar")


def test_onverwachte_fout_raakt_andere_niet(sources):
    sources.setattr(ingest.bwb, "fetch_all", lambda ids: 1 / 0)
    result = outcomes()
    assert result["bwb"].error == "onverwachte fout: ZeroDivisionError: division by zero"
    assert all(o.error is None for name, o in result.items() if name != "bwb")


def test_bwb_wacht_op_staatsblad(sources):
    sources.setattr(ingest.staatsblad, "fetch_publications", fail)
    assert outcomes()["bwb"].error == "overgeslagen: Staatsblad is niet opgehaald"


def test_storing_laat_eerder_bestand_staan(sources, tmp_path, capsys):
    (tmp_path / "tweede-kamer.json").write_text('"eerder"')
    sources.setattr(ingest.tweede_kamer, "fetch_bills", fail)
    arguments = ["ingest", "--since", "2024-12-24", "--out", str(tmp_path)]
    sources.setattr("sys.argv", arguments)
    assert ingest.main() == 1
    assert json.loads((tmp_path / "tweede-kamer.json").read_text()) == "eerder"
    assert json.loads((tmp_path / "bwb.json").read_text()) == {"ids": ["stb-2026-1"]}
    assert "tweede-kamer: HTTP 503" in capsys.readouterr().out
