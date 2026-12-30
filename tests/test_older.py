"""Oudere, afgeronde dossiers staan apart, en verdwijnen nergens."""

import json
import re

import pytest

from lexscope.model import Phase
from lexscope.site import figures, search, size
from lexscope.site.build import DUTCH, build
from lexscope.store import files
from tests.test_site import FIXED, TODAY, check_links, record
from tests.test_texts import PSEUDO, data_of, forgotten
from tests.test_update import run

LONG_AGO, LIMIT, DAY_BEFORE = "2024-03-01", "2024-12-24", "2024-12-23"
CLOSED = {
    *("in werking", "niet meer geldig", "verworpen", "ingetrokken"),
    "beëindigd, reden onbekend",
}


def closed(phase="in werking", day=LONG_AGO, kind="wet", **changes):
    return record(kind, phase, [("gepubliceerd", day, FIXED)], **changes)


@pytest.mark.parametrize("phase", list(Phase))
def test_alleen_een_afgerond_dossier_kan_ouder_zijn(phase):
    assert figures.older(closed(phase), TODAY) == (phase in CLOSED)
    # Van een begrotingswet geeft geen bron de ingangsdatum. Met de publicatie is die klaar.
    assert figures.older(closed(phase, kind="begrotingswet"), TODAY) == (
        phase in {*CLOSED, "gepubliceerd"}
    )


@pytest.mark.parametrize(
    ("events", "deadlines", "expected"),
    [
        ([DAY_BEFORE], [], True),
        ([LIMIT], [], False),
        ([LONG_AGO, LIMIT], [], False),
        ([LONG_AGO, None], [], True),
        ([LONG_AGO, "2027-01-01"], [], False),
        ([LONG_AGO], [DAY_BEFORE], True),
        ([LONG_AGO], [LONG_AGO, LIMIT], False),
        ([LONG_AGO], ["2027-01-01"], False),
        ([None], [], False),
        ([], [], False),
        ([], [LONG_AGO], False),
    ],
)
def test_ouder_is_langer_dan_24_maanden_zonder_datum(events, deadlines, expected):
    item = record(
        events=[("x", day, FIXED if day else "onbekend") for day in events],
        transposition_deadlines=deadlines,
    )
    assert figures.older(item, TODAY) == expected


@pytest.mark.parametrize(
    ("kind", "note", "expected"),
    [
        ("nederlandse-omzetting", f"Staatsblad, stb-2024-60, {LIMIT}", False),
        ("nederlandse-omzetting", f"Publicatieblad niet vermeld, 123, {LIMIT}", False),
        ("nederlandse-omzetting", f"Staatscourant, 2024, 12345, {DAY_BEFORE}", True),
        ("nederlandse-omzetting", "Staatsblad, stb-2024-606", True),
        # Een wijziging is een gebeurtenis van het andere dossier.
        ("wijzigt", f"Besluit, {LIMIT}", True),
    ],
)
def test_een_recente_omzetting_houdt_een_richtlijn_zichtbaar(kind, note, expected):
    source = {"source": "eu-cellar", "url": "https://eur-lex.europa.eu/"}
    item = closed(relations=[{"kind": kind, "target": "72024L0001", "note": note, **source}])
    assert figures.older(item, TODAY) == expected


def test_zonder_datum_bij_de_status_nooit_ouder():
    """Een intrekking blijkt soms alleen uit een brief, en dan is niet bekend wanneer."""
    item = closed("ingetrokken")
    assert figures.older(item, TODAY)
    item["status"]["date"] = None
    assert not figures.older(item, TODAY)


@pytest.mark.parametrize(("day", "expected"), [(DAY_BEFORE, True), (LIMIT, False), (None, True)])
def test_een_recent_document_is_ook_een_ontwikkeling(day, expected):
    item = closed()
    item["documents"] = [{"id": "nr. 9", "date": day}]
    assert figures.older(item, TODAY) == expected


def test_grens_op_een_schrikkeldag():
    assert figures.older(closed(day="2026-02-28"), "2028-02-29")
    assert not figures.older(closed(day="2026-03-01"), "2028-02-29")


@pytest.mark.parametrize("phase", list(Phase))
@pytest.mark.parametrize("kind", ["wet", "begrotingswet", "richtlijn"])
def test_ouder_dossier_staat_nooit_in_een_cijfer_of_lijst_met_datums(phase, kind):
    """Anders klopt een aantal op het dashboard niet met de lijst erachter."""
    days = [None, LONG_AGO, DAY_BEFORE, LIMIT, "2026-12-01", TODAY, "2027-01-10"]
    records = [
        record(kind, phase, [(event, day, FIXED), ("x", LONG_AGO, FIXED)], **deadline)
        for event in ("gepubliceerd", "in-werking", "ingediend")
        for day in days
        for deadline in ({}, *({"transposition_deadlines": [d]} for d in days if d))
    ]
    old = [item for item in records if figures.older(item, TODAY)]
    assert bool(old) == (phase in CLOSED or (kind, phase) == ("begrotingswet", "gepubliceerd"))
    assert not [name for item in old for name in figures.selections(item, TODAY)]
    for listed in (figures.recent, figures.new, figures.upcoming):
        assert listed(old, TODAY) == []
    assert not sum(count for _, phases in figures.phases(old) for _, count in phases)


@pytest.fixture
def dataset(tmp_path, raw):
    """Vijf oudere: een AMvB en een EU-dossier uit 2023, een AMvB uit 2024 en twee begrotingen."""
    run(tmp_path / "data", raw)
    dataset = files.read(tmp_path / "data")
    add_older(dataset.records)
    return dataset


def add_older(records):
    decree, act = records["nl-stb-2026-1"], records["eu-2025-0001-cod"]
    for source, name, day, changes in (
        (decree, "nl-stb-2023-7", "2023-05-02", {"title": "Besluit van toen"}),
        (decree, "nl-stb-2024-8", "2024-05-02", {"title": "Besluit van later"}),
        (act, "eu-32023R0009", "2023-06-01", {"title": "Verordening van toen"}),
        (decree, "nl-36400-V", "2023-12-01", {"title": "Begroting vijf"}),
        (decree, "nl-36400-VI", "2024-02-01", {"title": "Begroting zes"}),
    ):
        budget = name.startswith("nl-36400")
        published = {**source["events"][0], "kind": "gepubliceerd", "date": day}
        records[name] = {
            **source,
            "id": name,
            "kind": "begrotingswet" if budget else source["kind"],
            "status": source["status"] | {"phase": "gepubliceerd" if budget else "in werking"},
            "events": [published | {"label": "Gepubliceerd"}],
            "identifiers": {"zaak": [f"oud-{name}"]},
            "alternative_titles": [],
            "documents": [],
            "relations": [],
            "transposition_deadlines": [],
            **changes,
        }


OLD = {"nl-stb-2023-7", "nl-stb-2024-8", "eu-32023R0009", "nl-36400-V", "nl-36400-VI"}


def read(out, name):
    return json.loads((out / name).read_text())


@pytest.mark.parametrize("folder", ["", "en/"])
def test_standaard_en_oudere_bestanden_zijn_samen_alles(tmp_path, dataset, monkeypatch, folder):
    build(dataset, tmp_path / "gesplitst")
    monkeypatch.setattr(figures, "older", lambda record, today: False)
    build(dataset, tmp_path / "heel")
    split, whole = tmp_path / "gesplitst" / folder, tmp_path / "heel" / folder
    assert not [path for path in whole.iterdir() if "ouder" in path.name]

    parts = [read(split, name) for name in ("zoekindex.json", "zoekindex-ouder.json")]
    rows = read(whole, "zoekindex.json")
    assert sorted(sum(parts, []), key=lambda row: (row["laatst"], row["id"]))[::-1] == rows
    assert {row["id"] for row in parts[1]} == OLD
    assert [row["id"] for row in parts[1]] == [r["id"] for r in rows if r["id"] in OLD]

    texts = [read(split, name) for name in ("zoektekst.json", "zoektekst-ouder.json")]
    assert texts[0] | texts[1] == read(whole, "zoektekst.json")
    assert [text.keys() for text in texts] == [{row["id"] for row in part} for part in parts]

    def dates(data):
        foreign = data.get("nederlands", [])
        return [
            (day, data["dossiers"][dossier], data["namen"][name], expected, name in foreign)
            for day, dossier, name, expected in data["gebeurtenissen"]
        ]

    current, old = (dates(read(split, f"tijdlijn{part}.json")) for part in ("", "-ouder"))
    assert sorted(current + old) == sorted(dates(read(whole, "tijdlijn.json")))
    assert {dossier for _, dossier, *_ in old} == {name for name in OLD if "36400" not in name}


def attributes(html):
    return dict(re.findall(r'\b(data-ouder[\w-]*)="([^"]*)"', html))


@pytest.mark.parametrize("folder", ["", "en/"])
def test_paginas_noemen_de_oudere_bestanden(tmp_path, dataset, folder):
    out = tmp_path / "site" / folder
    build(dataset, tmp_path / "site")
    found = attributes((out / "dossiers.html").read_text())
    assert [re.sub(r"\?v=\w{12}$", "", link) for link in found.values()] == [
        "zoekindex-ouder.json",
        "zoektekst-ouder.json",
    ]
    assert all("?v=" in link for link in found.values())
    found = attributes((out / "tijdlijn.html").read_text())
    assert [link.partition("?")[0] for link in found.values()] == [
        "zoekindex-ouder.json",
        "tijdlijn-ouder.json",
    ]
    assert "ouder.json" not in (out / "mijn.html").read_text()


def test_zonder_oudere_dossiers_staat_er_niets_over(tmp_path, dataset):
    for name in OLD:
        del dataset.records[name]
    build(dataset, tmp_path / "site")
    assert not [path for path in (tmp_path / "site").rglob("*ouder*")]
    assert not [path for path in (tmp_path / "site").rglob("alle-dossiers-*")]
    for page in (tmp_path / "site").rglob("*.html"):
        html = page.read_text()
        assert not re.search(r"ouder=ja|\bouder\b|24 maanden|24 months|data-ouder", html), page


def test_alleen_oudere_begrotingswetten(tmp_path, dataset):
    """De tijdlijn toont die nooit, en heeft dan dus geen keuze die niets doet."""
    for name in OLD:
        if "36400" not in name:
            del dataset.records[name]
    build(dataset, tmp_path / "site")
    assert "ouder" not in (tmp_path / "site/tijdlijn.html").read_text()
    html = (tmp_path / "site/dossiers.html").read_text()
    assert 'data-dossiers="0" data-begrotingswetten="2"' in html


def listed(html):
    return set(re.findall(r'<li><a href="dossier/([^"]+)[.]html"', html))


@pytest.mark.parametrize("language", ["nl", "en"])
def test_alle_dossiers_met_een_pagina_per_ouder_jaar(tmp_path, dataset, language):
    build(dataset, tmp_path / "site")
    out = tmp_path / "site" / ("" if language == "nl" else "en")
    html = (out / "alle-dossiers.html").read_text()
    assert listed(html) == dataset.records.keys() - OLD
    note = {"nl": "waarin de laatste 24 maanden", "en": "in the past 24 months"}[language]
    assert note in html
    assert f"{len(dataset.records) - len(OLD)} dossiers," in html
    title = {"nl": "Oudere dossiers uit", "en": "Older dossiers from"}[language]
    links = re.findall(r'<a href="(alle-dossiers-\d+[.]html)">([^<]+)</a>', html)
    assert links == [(f"alle-dossiers-{year}.html", f"{title} {year}") for year in (2024, 2023)]
    assert {path.name for path in out.glob("alle-dossiers-*")} == {link for link, _ in links}

    years = {row["id"]: row["eerst"][:4] for row in read(out, "zoekindex-ouder.json")}
    for year in ("2024", "2023"):
        html = (out / f"alle-dossiers-{year}.html").read_text()
        assert listed(html) == {name for name in OLD if years[name] == year} != set()
        assert f"<h1>{title} {year}</h1>" in html and f"<title>{title} {year} –" in html
        assert note not in html
        assert f"{len(listed(html))} dossiers," in html
        assert {"nl": "Begrotingswetten: 1.", "en": "Budget Acts: 1."}[language] in html
    check_links(tmp_path / "site")


def test_aantal_op_de_sectorpagina_telt_oudere_dossiers_mee(tmp_path, dataset):
    records = dataset.records
    for item in records.values():
        item.update(subjects=[], eurovoc=[])
    records["nl-stb-2026-1"]["subjects"] = ["Verkeer | Weg"]
    records["nl-stb-2023-7"]["subjects"] = ["Verkeer | Weg"]
    records["nl-stb-2026-2"]["subjects"] = ["Zorg en gezondheid | Organisatie en beleid"]
    # Een begrotingswet telt niet mee en geeft dus ook geen `ouder=ja`.
    records["nl-36400-V"]["subjects"] = ["Zorg en gezondheid | Organisatie en beleid"]
    build(dataset, tmp_path / "site", (DUTCH,))
    html = (tmp_path / "site/sectoren.html").read_text()
    links = dict(re.findall(r'<a href="(dossiers[^"]+)">([^<]+)</a>', html))
    assert links["dossiers.html?sector=mobiliteit&amp;herkomst=nl&amp;ouder=ja"].startswith("2 ")
    assert links["dossiers.html?sector=zorg&amp;herkomst=nl"].startswith("1 ")
    assert "dossiers.html?sector=onbekend&amp;herkomst=nl&amp;ouder=ja" in links
    assert "dossiers.html?sector=onbekend&amp;herkomst=eu&amp;ouder=ja" in links


def test_dossierpagina_en_export_blijven_volledig(tmp_path, dataset, monkeypatch):
    def contents(name):
        build(dataset, tmp_path / name)
        kept = ("dossier/", "export/", "rss", "regeling/", "en/dossier/", "en/rss", "index.html")
        paths = {p.relative_to(tmp_path / name).as_posix(): p for p in (tmp_path / name).rglob("*")}
        return {n: p.read_text() for n, p in paths.items() if n.startswith(kept) and p.is_file()}

    split = contents("gesplitst")
    monkeypatch.setattr(figures, "older", lambda record, today: False)
    assert split == contents("heel")
    assert {f"dossier/{name}.html" for name in OLD} <= split.keys()
    assert all(name in split["export/dossiers.csv"] for name in OLD)


def test_meting_telt_oudere_bestanden_apart(tmp_path, dataset):
    build(dataset, tmp_path)
    opening = size.fetched(tmp_path, "dossiers.html")
    assert not [name for name in opening if "ouder" in name or "zoektekst" in name]
    everything = size.fetched(tmp_path, "dossiers.html", searching=True, older=True)
    assert everything - opening == {
        *("zoektekst.json", "zoekindex-ouder.json", "zoektekst-ouder.json")
    }
    assert size.fetched(tmp_path, "tijdlijn.html", older=True) - size.fetched(
        tmp_path, "tijdlijn.html"
    ) == {"zoekindex-ouder.json", "tijdlijn-ouder.json"}
    limits = {"other": 1000, "dossiers-ouder": 7, "tijdlijn-ouder": 8, "alle-dossiers": 9}
    lines = size.report(tmp_path, limits)
    for page in ("dossiers.html met zoeken en oudere", "tijdlijn.html met oudere"):
        for folder in ("", "en/"):
            (line,) = [x for x in lines if x.startswith(f"{folder}{page}")]
            assert f"(grens: {7 if 'zoeken' in page else 8} kB)" in line
    (line,) = [x for x in lines if x.startswith("alle-dossiers-2023.html")]
    assert "(grens: 9 kB)" in line
    assert not [x for x in lines if x.startswith("mijn.html met")]


def test_geen_vaste_tekst_vergeten(tmp_path, dataset):
    build(dataset, tmp_path / "site", PSEUDO)
    for name in ("alle-dossiers", "alle-dossiers-2023", "dossiers", "tijdlijn"):
        html = (tmp_path / f"site/{name}.html").read_text("utf-8")
        assert forgotten(html, data_of(dataset)) == set(), name


def test_volgorde_van_de_index_is_die_van_de_browser(dataset):
    """`dossiers.js` voegt de twee delen samen op datum en ID. Datums zijn even lang, of leeg."""
    rows = search.index(
        list(dataset.records.values()), TODAY, lambda r: "", {name: [] for name in dataset.records}
    )
    keys = [f"{row['laatst']} {row['id']}" for row in rows]
    assert keys == sorted(keys, reverse=True)
