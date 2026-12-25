"""Sectoren volgen alleen uit onderwerpen die een officiële bron zelf gaf."""

import json
import re
from pathlib import Path

import pytest

from lexscope.connectors import cellar
from lexscope.site import sectors
from lexscope.site.sectors import KEYWORD, SUBJECT, Reason
from lexscope.store import files
from tests.test_cellar import SINCE, replay

TABLE = sectors.load()


def record(origin="nl", subjects=(), eurovoc=(), **changes):
    return {"origin": origin, "subjects": list(subjects), "eurovoc": list(eurovoc), **changes}


def names(item):
    return {found.name: found.reasons for found in TABLE.assign(item)}


def test_elke_sector_vermeldt_het_officiele_onderwerp():
    found = names(record(subjects=["Zorg en gezondheid | Voeding", "Werk | Werkgelegenheid"]))
    assert found == {
        "Landbouw en voedselvoorziening": (Reason(SUBJECT, "Zorg en gezondheid | Voeding"),),
        "Arbeid en sociale zekerheid": (Reason(SUBJECT, "Werk | Werkgelegenheid"),),
    }


def test_tabel_is_precies_de_goedgekeurde_tabel():
    """Een nieuw onderwerp krijgt pas een sector als een mens dat heeft goedgekeurd."""
    text = Path("docs/onderzoek/fase-3-sectorindeling.md").read_text("utf-8")
    part = text.split("## Tabel: Nederland")[1].split("**Zonder sector")[0]
    approved = dict(re.findall(r"^\| (.+?) \| \d+ \| (.+?) \|$", part, re.MULTILINE))
    table = {
        subject.replace(" | ", ": "): "; ".join(TABLE.names[key] for key in keys)
        for subject, keys in TABLE.subjects["nl"].items()
    }
    assert table == approved
    assert len(table) == 56


@pytest.mark.parametrize(
    "item",
    [
        record(),
        record(subjects=["Financiën | Belasting"]),
        record(subjects=["Werk"]),
        record(subjects=["Werk | Iets nieuws"]),
        record(subjects=["Energie"]),  # Een onderwerp van de EU bij een Nederlands dossier
        record("eu", subjects=["Werk"]),
        record("eu", eurovoc=["1"]),
        record(title="Wet op de cybersecurity in de zorg"),
    ],
)
def test_zonder_passend_onderwerp_geen_sector(item):
    assert TABLE.assign(item) == []


def test_trefwoorden_vullen_onderwerpen_aan():
    found = names(record("eu", subjects=["Informatica"], eurovoc=["3030", "17280"]))
    assert found == {
        "ICT en software": (
            Reason(SUBJECT, "Informatica"),
            Reason(KEYWORD, "kunstmatige intelligentie"),
        ),
        "Cybersecurity": (Reason(KEYWORD, "cyberveerkracht"),),
    }


def test_overzicht_telt_ook_wat_ontbreekt():
    items = [
        record(subjects=["Werk | Werkgelegenheid"]),
        record(subjects=["Financiën | Belasting"]),
        record(),
        record("eu", subjects=["Vervoer", "Interne markt - Beginselen"]),
    ]
    found = sectors.overview(items, TABLE)
    assert found["totals"] == {"nl": 3, "eu": 1}
    assert found["without"] == {"nl": 2, "eu": 0}
    assert found["unmatched"] == {
        "nl": ["Financiën | Belasting"],
        "eu": ["Interne markt - Beginselen"],
    }
    assert len(found["sectors"]) == 18
    by_key = {item["key"]: item for item in found["sectors"]}
    assert by_key["arbeid"]["counts"] == {"nl": 1, "eu": 0}
    assert by_key["arbeid"]["reasons"] == {
        "nl": [Reason(SUBJECT, "Werk | Werkgelegenheid")],
        "eu": [],
    }


def test_tabel_met_onbekende_sector_is_een_fout(tmp_path):
    path = tmp_path / "sectoren.toml"
    path.write_text(
        '[sectoren]\nzorg = "Zorg"\n[nl]\n"Werk" = ["werk"]\n[eu]\n[eurovoc]\n', "utf-8"
    )
    with pytest.raises(ValueError, match="onbekende sector werk"):
        sectors.load(path)


def test_leest_echte_trefwoorden(fixture_bytes):
    get = replay(json.loads(fixture_bytes("eu/koppeling.json")), "act", "32024L3237")
    act = cellar.fetch_acts(SINCE, runs=1, get=get)["32024L3237"]
    assert len(act["eurovoc"]) == 10
    assert "http://eurovoc.europa.eu/c_71b063b1" in act["eurovoc"]


def test_oude_dataset_zonder_trefwoorden_blijft_leesbaar(tmp_path):
    (tmp_path / "dossiers/nl").mkdir(parents=True)
    old = [{"id": "nl-1", "sectors": []}]
    (tmp_path / "dossiers/nl/2025.json").write_text(json.dumps(old), "utf-8")
    assert files.read(tmp_path).records == {"nl-1": {"id": "nl-1", "eurovoc": []}}
