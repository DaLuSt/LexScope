"""De hele keten na het ophalen: storing, afwijking, herstel en historie."""

import copy
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from lexscope import config
from lexscope import update as pipeline
from lexscope.ingest import Outcome
from lexscope.store import files
from lexscope.update import SOURCES, update
from tests.test_normalize_europe import act, proposal
from tests.test_normalize_netherlands import law

START = datetime(2026, 12, 24, 4, tzinfo=UTC)
SETTINGS = config.load(Path(__file__).parent.parent / "config.toml")


@pytest.fixture
def raw(fixture_bytes):
    """Twee echte wetsvoorstellen, dertig AMvB's en een EU-voorstel met en zonder handeling."""
    names = ("zaak-36932-aangenomen", "zaak-36777-verworpen")
    bills = [json.loads(fixture_bytes(f"tweedekamer/{name}.json"))["value"][0] for name in names]
    publications = [law(f"stb-2026-{n}", type="AMvB", dossiers=[]) for n in range(1, 31)]
    pending = proposal(celex="52025PC0002", procedure=["2025/0002/COD"])
    return {
        "tweede-kamer": bills,
        "officiele-publicaties": publications,
        "bwb": {
            "regulations": {item["id"]: ["BWBR0000001"] for item in publications},
            "changes": {
                "BWBR0000001": [
                    {
                        "publication": item["id"],
                        "date": "2027-01-01",
                        "change": "wijziging",
                        "commencement": [],
                        "dossiers": [],
                    }
                    for item in publications
                ]
            },
        },
        "eu-cellar": {
            "proposals": {"52025PC0001": proposal(), "52025PC0002": pending},
            "acts": {"32026R0001": act()},
            "measures": [],
            "labels": {},
        },
    }


def run(root, raw, *, days=0, failing=(), accept=()):
    def fetch_all(since, previous):
        return {
            name: Outcome(name, None, "HTTP 503", 0)
            if name in failing
            else Outcome(name, copy.deepcopy(raw[name]), None, 0)
            for name in SOURCES
        }

    return update(root, SETTINGS, START + timedelta(days=days), accept=accept, fetch_all=fetch_all)


def snapshot(root):
    """Alles behalve de toestand van de bronnen."""
    return {
        path.relative_to(root).as_posix(): path.read_text()
        for path in root.rglob("*.json")
        if path.name != "bronnen.json"
    }


def changes(root):
    return [item for path in sorted(root.glob("wijzigingen/*.json")) for item in files._load(path)]


def test_eerste_keer(tmp_path, raw):
    assert run(tmp_path, raw).published
    dataset = files.read(tmp_path)
    assert len(dataset.records) == 34
    assert dataset.meta["dossiers"] == 34
    assert {state["status"] for state in dataset.sources.values()} == {"in orde"}
    assert dataset.sources["tweede-kamer"]["last_success"] == "2026-12-24T04:00:00+00:00"
    assert changes(tmp_path) == []


def test_zonder_eerdere_gegevens_wordt_een_onvolledige_set_niet_gepubliceerd(tmp_path, raw):
    report = run(tmp_path, raw, failing=["bwb"])
    assert not report.published
    assert "nog geen gegevens van bwb" in report.lines[-1]
    assert snapshot(tmp_path) == {}


def test_storing_en_herstel(tmp_path, raw):
    run(tmp_path, raw)
    before = files.read(tmp_path)

    assert run(tmp_path, raw, days=1, failing=["eu-cellar"]).published
    down = files.read(tmp_path)
    assert down.records == before.records
    state = down.sources["eu-cellar"]
    assert (state["status"], state["failures"]) == ("storing", 1)
    assert state["last_success"] == before.sources["eu-cellar"]["last_success"]
    assert state["last_error"]["message"] == "HTTP 503"
    assert down.sources["bwb"]["status"] == "in orde"

    run(tmp_path, raw, days=2)
    state = files.read(tmp_path).sources["eu-cellar"]
    assert (state["status"], state["failures"]) == ("in orde", 0)
    assert state["last_success"].startswith("2026-12-26")


@pytest.mark.parametrize(
    ("size", "message"), [(0, "geen records"), (20, "10 van de 30 bekende records ontbreken")]
)
def test_halve_of_lege_bron_vervangt_niets(tmp_path, raw, size, message):
    run(tmp_path, raw)
    before = files.read(tmp_path).records
    raw["officiele-publicaties"] = raw["officiele-publicaties"][:size]
    run(tmp_path, raw, days=1)
    after = files.read(tmp_path)
    assert after.records == before
    assert after.sources["officiele-publicaties"]["status"] == "afwijking"
    assert message in after.sources["officiele-publicaties"]["last_error"]["message"]


def test_nagekeken_afwijking_kan_worden_geaccepteerd(tmp_path, raw):
    run(tmp_path, raw)
    raw["officiele-publicaties"] += [
        law(f"stb-2026-{n}", type="AMvB", dossiers=[]) for n in range(100, 120)
    ]
    run(tmp_path, raw, days=1)
    assert len(files.read(tmp_path).records) == 34
    run(tmp_path, raw, days=2, accept=["officiele-publicaties"])
    assert len(files.read(tmp_path).records) == 54


def test_ongeldig_dossier_blokkeert_publicatie(tmp_path, raw):
    run(tmp_path, raw)
    before = snapshot(tmp_path)
    raw["officiele-publicaties"][0]["url"] = "javascript:alert(1)"
    report = run(tmp_path, raw, days=1)
    assert not report.published
    assert any("nl-stb-2026-1: $" in line for line in report.lines)
    assert snapshot(tmp_path) == before
    assert files.read(tmp_path).sources["bwb"]["last_success"].startswith("2026-12-25")


def test_massale_statuswijziging_blokkeert(tmp_path, raw):
    run(tmp_path, raw)
    for change in raw["bwb"]["changes"]["BWBR0000001"]:
        change["date"] = "2026-12-01"
    report = run(tmp_path, raw, days=1)
    assert not report.published
    assert any("30 van de 34 dossiers kregen een andere fase" in line for line in report.lines)
    assert run(tmp_path, raw, days=2, accept=["dossiers"]).published


def test_nieuwjaar_is_geen_afwijking(tmp_path, raw):
    """Dertig dossiers treden tegelijk in werking, zoals al in de tijdlijn stond."""
    run(tmp_path, raw)
    assert run(tmp_path, raw, days=8).published
    logged = changes(tmp_path)
    assert len(logged) == 30
    assert {(item["field"], item["cause"], item["date"]) for item in logged} == {
        ("status", "kalender", "2027-01-01")
    }


def test_wijziging_bewaart_oude_waarde_en_drie_datums(tmp_path, raw):
    run(tmp_path, raw)
    raw["eu-cellar"]["proposals"]["52025PC0002"]["events"] = [
        {"id": "1", "date": "2026-12-20", "type": "DELIB_WP_byCONSIL"}
    ]
    run(tmp_path, raw, days=1)
    event, status = changes(tmp_path)
    assert (event["field"], event["date"], event["discovered"]) == (
        "events",
        "2026-12-20",
        "2026-12-25",
    )
    assert "source_modified" in event
    assert (status["old"]["phase"], status["new"]["phase"]) == (
        "voorstel",
        "in behandeling bij Parlement en Raad",
    )
    assert status["cause"] == "bron"
    record = files.read(tmp_path).records["eu-2025-0002-cod"]
    assert [(event["kind"], event["discovered"]) for event in record["events"]] == [
        ("voorstel", "2026-12-24"),
        ("DELIB_WP_byCONSIL", "2026-12-25"),
    ]
    assert (record["first_fetched"], record["last_changed"]) == ("2026-12-24", "2026-12-25")


def test_wijziging_door_eigen_regels_is_herkenbaar(tmp_path, raw):
    run(tmp_path, raw)
    meta = files._load(tmp_path / "meta.json")
    files._save(tmp_path / "meta.json", {**meta, "rules_version": 0})
    raw["tweede-kamer"][0]["Titel"] = "Andere titel"
    run(tmp_path, raw, days=1)
    assert {item["cause"] for item in changes(tmp_path)} == {"normalisatie"}


def test_verdwenen_dossier_blijft_staan_en_wordt_gemeld(tmp_path, raw):
    run(tmp_path, raw)
    del raw["eu-cellar"]["proposals"]["52025PC0002"]
    for day in (1, 2):
        run(tmp_path, raw, days=day, accept=["eu-cellar"])
        assert files.read(tmp_path).records["eu-2025-0002-cod"]["missing_checks"] == day
    report = run(tmp_path, raw, days=3)
    assert "let op: eu-2025-0002-cod ontbreekt al 3 keer in de bron" in report.lines


def test_dossier_gaat_op_in_eigen_wetsvoorstel(tmp_path, raw):
    """Zodra het BWB het dossier bevestigt, verdwijnt het losse dossier van de wet."""
    raw["officiele-publicaties"].append(law("stb-2026-99", dossiers=["36932", "1"]))
    raw["bwb"]["regulations"]["stb-2026-99"] = []
    run(tmp_path, raw)
    assert "nl-stb-2026-99" in files.read(tmp_path).records
    confirmed = {**raw["bwb"]["changes"]["BWBR0000001"][0], "publication": "stb-2026-99"}
    raw["bwb"]["changes"]["BWBR0000002"] = [{**confirmed, "dossiers": ["36932"]}]
    run(tmp_path, raw, days=1)
    dataset = files.read(tmp_path)
    assert "nl-stb-2026-99" not in dataset.records
    assert dataset.meta["replaced"] == {"nl-stb-2026-99": "nl-36932"}
    assert dataset.records["nl-36932"]["identifiers"]["staatsblad"] == ["stb-2026-99"]


def test_voorstel_zonder_procedure_krijgt_later_zijn_vaste_id(tmp_path, raw):
    procedure = raw["eu-cellar"]["proposals"]["52025PC0002"].pop("procedure")
    assert run(tmp_path, raw).published
    assert "eu-52025PC0002" in files.read(tmp_path).records
    raw["eu-cellar"]["proposals"]["52025PC0002"]["procedure"] = procedure
    assert run(tmp_path, raw, days=1).published
    dataset = files.read(tmp_path)
    assert "eu-52025PC0002" not in dataset.records
    assert dataset.meta["replaced"] == {"eu-52025PC0002": "eu-2025-0002-cod"}


@pytest.mark.parametrize(("published", "code"), [(True, 0), (False, 3)])
def test_afsluitcode_en_uitvoer_op_een_regel(tmp_path, monkeypatch, capsys, published, code):
    report = pipeline.Report(published, ["let op: titel\r\n::error::nep", "klaar"])
    monkeypatch.setattr(pipeline, "update", lambda *a, **k: report)
    settings = str(Path(__file__).parent.parent / "config.toml")
    monkeypatch.setattr("sys.argv", ["update", "--data", str(tmp_path), "--config", settings])
    assert pipeline.main() == code
    assert capsys.readouterr().out == "let op: titel ::error::nep\nklaar\n"


def test_fout_bij_verwerken_blokkeert_en_bewaart_de_bronstatus(tmp_path, raw, capsys):
    run(tmp_path, raw)
    before = snapshot(tmp_path)
    del raw["tweede-kamer"][0]["Titel"]
    report = run(tmp_path, raw, days=1, failing=["bwb"])
    assert not report.published
    assert report.lines[-1] == "geblokkeerd: verwerking mislukt: KeyError: 'Titel'"
    assert "Traceback" in capsys.readouterr().err
    assert snapshot(tmp_path) == before
    sources = files.read(tmp_path).sources
    assert sources["bwb"]["status"] == "storing"
    assert sources["tweede-kamer"]["last_attempt"] == "2026-12-25T04:00:00+00:00"


def test_moment_van_de_gebruikte_gegevens(tmp_path, raw):
    def moments():
        return {name: s["data_from"] for name, s in files.read(tmp_path).sources.items()}

    first, second, fourth = (f"2026-12-{day}T04:00:00+00:00" for day in (24, 25, 27))
    run(tmp_path, raw, failing=["bwb"])
    assert moments() == dict.fromkeys(SOURCES)
    run(tmp_path, raw)
    assert moments() == dict.fromkeys(SOURCES, first)
    run(tmp_path, raw, days=1, failing=["bwb"])
    assert moments() == {**dict.fromkeys(SOURCES, second), "bwb": first}

    title = raw["tweede-kamer"][0].pop("Titel")
    assert not run(tmp_path, raw, days=2).published
    assert moments() == {**dict.fromkeys(SOURCES, second), "bwb": first}
    raw["tweede-kamer"][0]["Titel"] = title
    run(tmp_path, raw, days=3)
    assert moments() == dict.fromkeys(SOURCES, fourth)


def test_oudere_dataset_zonder_moment_van_de_gegevens(tmp_path, raw):
    run(tmp_path, raw)
    sources = files.read(tmp_path).sources
    for state in sources.values():
        state.pop("data_from", None)
    files.write_sources(tmp_path, sources)
    run(tmp_path, raw, days=1, failing=["bwb"])
    assert files.read(tmp_path).sources["bwb"]["data_from"] == "2026-12-24T04:00:00+00:00"


def test_overgeslagen_bron_heeft_een_eigen_status(tmp_path, raw):
    run(tmp_path, raw)

    def fetch_all(since, previous):
        result = {name: Outcome(name, raw[name], None, 0) for name in SOURCES}
        result["bwb"] = Outcome("bwb", None, "Staatsblad is niet opgehaald", 0, skipped=True)
        return result

    update(tmp_path, SETTINGS, START + timedelta(days=1), fetch_all=fetch_all)
    state = files.read(tmp_path).sources["bwb"]
    assert (state["status"], state["failures"]) == ("overgeslagen", 1)
    assert state["last_error"]["kind"] == "overgeslagen"


def test_teruggekeerd_dossier_is_niet_meer_vervangen(tmp_path, raw):
    """Verliest een voorstel zijn procedure weer, dan bestaat het oude ID opnieuw."""
    proposal = raw["eu-cellar"]["proposals"]["52025PC0002"]
    procedure = proposal.pop("procedure")
    run(tmp_path, raw)
    proposal["procedure"] = procedure
    run(tmp_path, raw, days=1)
    del proposal["procedure"]
    run(tmp_path, raw, days=2)
    dataset = files.read(tmp_path)
    assert "eu-52025PC0002" in dataset.records
    assert dataset.meta["replaced"] == {"eu-2025-0002-cod": "eu-52025PC0002"}


def test_dossier_zonder_datum_wordt_bewaard(tmp_path, raw):
    run(tmp_path, raw)
    dataset = files.read(tmp_path)
    record = dataset.records["nl-stb-2026-1"]
    for item in (*record["events"], *record["documents"]):
        item["date"] = None
    files.write(tmp_path, dataset, [], "2026-12-24")
    assert files.read(tmp_path).records == dataset.records
    assert (tmp_path / "dossiers/nl/onbekend.json").exists()
