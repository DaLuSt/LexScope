import re

import pytest

from lexscope.site import figures
from lexscope.site.build import build, dutch_date, short_title
from lexscope.store import files
from tests.test_update import run


@pytest.fixture
def dataset(tmp_path, raw):
    run(tmp_path / "data", raw)
    return files.read(tmp_path / "data")


def page(dataset, out, name="index.html"):
    build(dataset, out)
    return (out / name).read_text()


def record(kind="wet", phase="in werking", events=(), **changes):
    keys = ("kind", "date", "date_status")
    return {
        "id": "nl-1",
        "origin": "nl",
        "kind": kind,
        "status": {"phase": phase},
        "events": [{**dict(zip(keys, e, strict=True)), "label": e[0]} for e in events],
        "transposition_deadlines": [],
        **changes,
    }


FIXED, EXPECTED = "vastgesteld", "verwacht"
TODAY = "2026-12-24"


def test_kerncijfers():
    records = [
        record(phase="ingediend", events=[("ingediend", "2026-12-01", FIXED)]),
        record(phase="voorlopig akkoord", events=[("x", "2025-01-01", FIXED)]),
        record(events=[("gepubliceerd", "2026-12-20", FIXED), ("in-werking", "2027-01-01", FIXED)]),
        record(events=[("in-werking", "2028-01-01", FIXED)]),
        record(transposition_deadlines=["2025-01-01", "2027-06-01"]),
        record(transposition_deadlines=["2025-01-01"]),
        record(phase="ingetrokken"),
    ]
    found = {figure.label: figure.value for figure in figures.key_figures(records, TODAY)}
    assert found == {
        "Actief": 2,
        "Nieuw": 2,
        "In het parlement": 1,
        "Recent vastgesteld": 1,
        "Binnenkort van kracht": 1,
        "Met omzettingstermijn": 1,
    }


def test_recent_toont_geen_verwachte_of_toekomstige_datums():
    events = [
        ("a", "2026-12-20", FIXED),
        ("b", "2026-12-20", FIXED),
        ("c", "2026-12-23", FIXED),
        ("d", "2026-12-24", EXPECTED),
        ("e", "2027-01-01", FIXED),
        ("f", None, "onbekend"),
    ]
    items = figures.recent([record(events=events)], TODAY)
    assert [(item.day, item.labels) for item in items] == [
        ("2026-12-23", ["c"]),
        ("2026-12-20", ["a", "b"]),
    ]


def test_binnenkort_toont_eerstvolgende_datum():
    events = [
        ("in-werking", "2026-01-01", FIXED),
        ("in-werking", "2028-01-01", FIXED),
        ("in-werking", "2027-01-01", EXPECTED),
    ]
    (item,) = figures.upcoming(
        [record(phase="gedeeltelijk in werking", events=events), record()], TODAY
    )
    assert (item.day, item.date_status) == ("2027-01-01", EXPECTED)
    assert item.labels == ["Een volgend deel treedt in werking"]


@pytest.mark.parametrize(
    ("names", "expected"),
    [
        (["Energiewet"], "Energiewet"),
        (["(Besluit banenafspraak) [WGK027220]"], "Besluit banenafspraak"),
        (["(Warenwetbesluit machines 2026) [Keten ID WGK027758]"], "Warenwetbesluit machines 2026"),
        (["Alcoholmeter"], "Wijziging van de Warenwet en enkele andere wetten"),
        (["Spoorwegwet 20.."], "Wijziging van de Warenwet en enkele andere wetten"),
        ([], "Wijziging van de Warenwet en enkele andere wetten"),
    ],
)
def test_korte_titel(names, expected):
    title = "Wijziging van de Warenwet en enkele andere wetten"
    assert short_title({"title": title, "alternative_titles": names, "origin": "nl"}) == expected


def test_korte_titel_eu_blijft_volledig():
    names = ["Voorstel voor een besluit"]
    item = {"title": "Verordening van de Raad", "alternative_titles": names, "origin": "eu"}
    assert short_title(item) == "Verordening van de Raad"


def test_datum():
    assert dutch_date("2027-01-01") == "1 januari 2027"


def test_externe_tekst_wordt_niet_uitgevoerd(tmp_path, dataset):
    for item in dataset.records.values():
        item["title"] = '<script>alert("x")</script>'
        item["alternative_titles"] = []
    html = page(dataset, tmp_path / "site")
    assert "<script>alert" not in html
    assert "&lt;script&gt;" in html
    assert not re.search(r"<script(?! src=)|\son\w+=|\sstyle=", html)


def test_storing_staat_op_het_dashboard(tmp_path, raw):
    run(tmp_path / "data", raw)
    assert 'class="notice"' not in page(files.read(tmp_path / "data"), tmp_path / "site")
    run(tmp_path / "data", raw, days=1, failing=["bwb"])
    html = page(files.read(tmp_path / "data"), tmp_path / "site")
    assert "Basiswettenbestand: storing." in html
    assert "24 december 2026" in html


def test_interne_links_bestaan(tmp_path, dataset):
    out = tmp_path / "site"
    build(dataset, out)
    for path in out.glob("*.html"):
        html = path.read_text()
        for link in re.findall(r'(?:href|src)="([^"]+)"', html):
            if link.startswith("#"):
                assert f'id="{link[1:]}"' in html
            elif not link.startswith("https://"):
                assert (out / link).is_file(), f"{path.name}: {link}"


def test_oude_paginas_verdwijnen(tmp_path, dataset):
    (tmp_path / "site").mkdir()
    (tmp_path / "site" / "oud.html").write_text("oud")
    build(dataset, tmp_path / "site")
    assert not (tmp_path / "site" / "oud.html").exists()
