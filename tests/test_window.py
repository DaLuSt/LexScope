"""Staat een dossier al 15 jaar stil, dan staat het in geen lijst of telling. De pagina blijft."""

import csv
import json
import re

import pytest

from lexscope.site import figures
from lexscope.site.build import build
from lexscope.store import files
from tests.test_site import FIXED, TODAY, check_links, record
from tests.test_update import run

LIMIT, DAY_BEFORE, LONG_AGO = "2011-12-24", "2011-12-23", "2005-09-21"
QUIET = "nl-30309"


def item(*days, documents=(), **changes):
    events = [("ingediend", day, FIXED if day else "onbekend") for day in days]
    found = record("wet", "ingediend", events, **changes)
    found["documents"] = [{"id": f"nr. {n}", "date": day} for n, day in enumerate(documents)]
    return found


@pytest.mark.parametrize(
    ("days", "documents", "deadlines", "expected"),
    [
        ([DAY_BEFORE], [], [], True),
        ([LIMIT], [], [], False),
        ([LONG_AGO, LIMIT], [], [], False),
        ([LONG_AGO, None], [None], [], True),
        # Een brief over een oud voorstel is ook een ontwikkeling.
        ([LONG_AGO], [DAY_BEFORE], [], True),
        ([LONG_AGO], ["2026-05-22"], [], False),
        ([LONG_AGO], [], ["2027-01-01"], False),
        ([LONG_AGO, "2039-01-01"], [], [], False),
        # Zonder datum is niet bekend hoelang het stilstaat.
        ([], [], [], False),
        ([None], [None], [], False),
    ],
)
def test_stil_is_langer_dan_15_jaar_geen_datum(days, documents, deadlines, expected):
    found = item(*days, documents=documents, transposition_deadlines=deadlines)
    assert figures.quiet(found, TODAY) == expected


@pytest.fixture
def dataset(tmp_path, raw):
    run(tmp_path / "data", raw)
    dataset = files.read(tmp_path / "data")
    source = dataset.records["nl-stb-2026-1"]
    dataset.records[QUIET] = {
        **source,
        "id": QUIET,
        "kind": "wet",
        "title": "Voorstel van toen",
        "status": source["status"] | {"phase": "ingediend", "date": LONG_AGO},
        "events": [source["events"][0] | {"kind": "ingediend", "date": LONG_AGO}],
        "identifiers": {"kamerstuk": ["30309"]},
        "alternative_titles": [],
        "documents": [],
        "relations": [],
        "transposition_deadlines": [],
    }
    return dataset


def test_in_geen_lijst_of_telling_maar_de_pagina_blijft(tmp_path, dataset):
    """Behalve die ene pagina is de website precies gelijk aan die zonder het dossier."""
    build(dataset, tmp_path / "met")
    del dataset.records[QUIET]
    build(dataset, tmp_path / "zonder")

    def contents(name):
        root = tmp_path / name
        found = (path for path in root.rglob("*") if path.is_file() and path.name != "sitemap.xml")
        return {path.relative_to(root).as_posix(): path.read_bytes() for path in found}

    with_it, without = contents("met"), contents("zonder")
    pages = {f"dossier/{QUIET}.html", f"en/dossier/{QUIET}.html"}
    assert with_it.keys() - without.keys() == pages
    assert not [name for name in without if without[name] != with_it[name]]
    assert all(b"Voorstel van toen" in with_it[page] for page in pages)
    # Zoekmachines houden het adres.
    assert (tmp_path / "met/sitemap.xml").read_text().count(f"dossier/{QUIET}.html") >= 2
    check_links(tmp_path / "met")


def test_downloads_en_zoekindex_noemen_het_niet(tmp_path, dataset):
    build(dataset, tmp_path / "site")
    out = tmp_path / "site"
    data = json.loads((out / "export/dossiers.json").read_text())
    assert data["count"] == len(data["dossiers"]) == len(dataset.records) - 1
    with (out / "export/dossiers.csv").open(encoding="utf-8-sig", newline="") as file:
        assert len(list(csv.reader(file, delimiter=";"))) == len(dataset.records)
    for path in [*out.rglob("*.json"), *out.rglob("*.xml"), out / "alle-dossiers.html"]:
        if path.name != "sitemap.xml":
            assert not re.search(rf"\b{QUIET}\b", path.read_text("utf-8")), path
