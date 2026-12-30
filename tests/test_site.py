import json
import re
from collections import Counter
from datetime import datetime, timedelta
from html import escape, unescape
from urllib.parse import quote, unquote, urlsplit
from xml.etree import ElementTree

import pytest

from lexscope.site import figures, search, sectors, texts
from lexscope.site.address import REPORT_URL
from lexscope.site.build import (
    DUTCH,
    HERE,
    _regulations,
    build,
    compact_style,
    document_title,
    dutch_date,
    short_title,
)
from lexscope.store import files
from lexscope.validate import schema
from tests.test_update import run


@pytest.fixture
def dataset(tmp_path, raw):
    run(tmp_path / "data", raw)
    return files.read(tmp_path / "data")


def page(dataset, out, name="index.html"):
    """Een Nederlandse pagina. Wat in het Engels anders is, test test_languages.py."""
    build(dataset, out, (DUTCH,))
    return (out / name).read_text()


def both(*names):
    """Dezelfde pagina's in beide talen."""
    return {f"{folder}{name}" for name in names for folder in ("", "en/")}


def record(kind="wet", phase="in werking", events=(), **changes):
    keys = ("kind", "date", "date_status")
    return {
        "id": "nl-1",
        "origin": "nl",
        "kind": kind,
        "status": {"phase": phase, "date": "2024-01-01"},
        "events": [{**dict(zip(keys, e, strict=True)), "label": e[0]} for e in events],
        "documents": [],
        "relations": [],
        "transposition_deadlines": [],
        **changes,
    }


DISCLAIMER = "geen officiële publicatie of juridisch advies"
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
        "In het parlement": 2,
        "Recent vastgesteld": 1,
        "Binnenkort van kracht": 1,
        "Met omzettingstermijn": 1,
    }


@pytest.mark.parametrize(
    ("phase", "expected"),
    [
        ("ingediend", {"actief", "parlement"}),
        ("in behandeling bij de Tweede Kamer", {"actief", "parlement"}),
        ("aangenomen door de Tweede Kamer", {"actief", "parlement"}),
        ("besluit Eerste Kamer genomen", {"actief"}),
        ("voorstel", {"actief"}),
        ("in behandeling bij Parlement en Raad", {"actief", "parlement"}),
        ("voorlopig akkoord", {"actief", "parlement"}),
        ("vastgesteld", {"actief"}),
        ("gepubliceerd", set()),
        ("verworpen", set()),
    ],
)
def test_kerncijfers_per_fase(phase, expected):
    assert set(figures.selections(record(phase=phase), TODAY)) == expected


def test_begrotingswetten_staan_buiten_cijfers_lijsten_en_tijdlijn():
    events = [
        ("ingediend", "2026-12-01", FIXED),
        ("gepubliceerd", "2026-12-20", FIXED),
        ("in-werking", "2027-01-01", FIXED),
    ]
    laws = [record(phase=phase, events=events) for phase in ("ingediend", "gepubliceerd")]
    budgets = [item | {"id": "nl-36800-XV", "kind": "begrotingswet"} for item in laws]
    for figure in (
        *(figures.key_figures, figures.recent, figures.new, figures.upcoming, figures.kinds),
        *(lambda records, today: figures.phases(records), lambda r, today: search.timeline(r)),
    ):
        assert figure(laws + budgets, TODAY) == figure(laws, TODAY) != figure([], TODAY)
    assert figures.selections(budgets[0], TODAY) == []


def test_begrotingswet_beweert_niet_dat_zij_nog_niet_geldt():
    """De bronnen geven haar ingangsdatum niet; meestal is die al bereikt."""
    published = record("begrotingswet", "gepubliceerd", [("gepubliceerd", "2025-03-04", FIXED)])
    assert figures.effect(published, TODAY) == ""
    assert "Hierna" not in dict(figures.steps(published, TODAY))
    assert figures.effect(published | {"status": {"phase": "ingediend"}}, TODAY) == "onbekend"


def test_begrotingswet_op_de_website(tmp_path, dataset):
    def contents(out):
        build(dataset, out)
        return {p.relative_to(out).as_posix(): p.read_text() for p in out.rglob("*.*ml")}

    before = contents(tmp_path / "voor")
    budget = dataset.records["nl-stb-2026-1"] | {"id": "nl-36800-XV", "kind": "begrotingswet"}
    dataset.records["nl-36800-XV"] = budget | {"identifiers": {}, "relations": []}
    after = contents(tmp_path / "na")
    changed = {name for name in after if after[name] != before.get(name)}
    pages = {"alle-dossiers.html", "dossiers.html", "tijdlijn.html", "mijn.html"}
    assert changed == {*both("dossier/nl-36800-XV.html", *pages), "sitemap.xml"}
    for name in ("tijdlijn.html", "mijn.html"):  # Alleen het adres van de zoekindex is anders.
        words = before[name].split()
        gone = Counter(words) - Counter(after[name].split())
        assert gone and gone == Counter(word for word in words if "zoekindex" in word)
        assert "begrotingswet" not in after[name]
    assert "<dd>Begrotingswet</dd>" in after["dossier/nl-36800-XV.html"]
    assert "Begrotingswetten: 1." in after["alle-dossiers.html"]
    assert '<option value="begrotingswet">Begrotingswet</option>' in after["dossiers.html"]
    rows = json.loads((tmp_path / "na/zoekindex.json").read_text())
    assert [row["lijst"] for row in rows if row["type"] == "begrotingswet"] == [[]]


def test_vergelijking_telt_publicaties_over_twaalf_maanden():
    days = ("2025-12-01", "2026-01-15", "2026-12-01")
    records = [record(events=[("gepubliceerd", day, FIXED)]) for day in days]
    row = figures.kinds(records, TODAY)[0]
    assert (row.label, row.new, row.published) == ("Wetten", 1, 2)


def test_begin_volgt_uit_de_procedure_en_niet_uit_een_ingangsdatum():
    """Een wet kan met terugwerkende kracht gelden, dus van voor het voorstel."""
    events = [("in-werking", "2023-10-17", FIXED), ("vastgesteld", "2026-06-01", FIXED)]
    item = record(events=events)
    assert figures.started(item) == "2026-06-01"
    assert [(label, step.day) for label, step in figures.steps(item, TODAY)] == [
        ("Meest recent", "2026-06-01")
    ]
    assert figures.started(record(events=events[:1])) == "2023-10-17"


@pytest.mark.parametrize(
    ("phase", "expected"),
    [
        ("in werking", "ja"),
        ("gedeeltelijk in werking", "deels"),
        ("niet meer geldig", "verlopen"),
        ("gepubliceerd", "onbekend"),
        ("ingediend", "onbekend"),
        ("verworpen", "nee"),
        ("ingetrokken", "nee"),
        ("beëindigd, reden onbekend", "nee"),
    ],
)
def test_inwerkingtreding_per_fase(phase, expected):
    assert figures.effect(record(phase=phase), TODAY) == expected
    assert expected in texts.EFFECTS


@pytest.mark.parametrize(
    ("title", "shown"),
    [
        ("Nota van wijziging", False),
        ("Tweede nota van wijziging", True),
        ("36001 Nota van wijziging inzake Regels over de warmtevoorziening (Warmtewet)", False),
        ("Nota van wijziging op verzoek van de commissie", True),
    ],
)
def test_documenttitel_alleen_als_die_iets_toevoegt(title, shown):
    item = {
        "title": "Regels over de warmtevoorziening (Warmtewet)",
        "alternative_titles": [],
        "identifiers": {"kamerstuk": ["36001"]},
        "kind": "wet",
    }
    found = document_title(item, {"kind": "Nota van wijziging", "title": title})
    assert found == (title if shown else "")


def test_recent_toont_geen_verwachte_of_toekomstige_datums():
    events = [
        ("a", "2026-12-20", FIXED),
        ("b", "2026-12-20", FIXED),
        ("c", "2026-12-23", FIXED),
        ("d", "2026-12-24", EXPECTED),
        ("e", "2027-01-01", FIXED),
        ("f", None, "onbekend"),
    ]
    (item,) = figures.recent([record(events=events)], TODAY)
    assert (item.day, item.labels) == ("2026-12-23", ["c"])
    assert item.earlier == [("2026-12-20", ["a", "b"])]


def test_recent_toont_elk_dossier_een_keer_en_geen_datum_minder():
    days = {"nl-1": ["2026-12-01", "2026-12-20"], "nl-2": ["2026-12-19", "2026-11-23"], "nl-3": []}
    records = [
        record(events=[("x", day, FIXED) for day in found]) | {"id": key}
        for key, found in days.items()
    ]
    items = figures.recent(records, TODAY)
    assert [(item.record["id"], item.day, item.size) for item in items] == [
        ("nl-1", "2026-12-20", 2),
        ("nl-2", "2026-12-19", 1),  # 23 november valt buiten de dertig dagen.
    ]
    assert items[0].earlier == [("2026-12-01", ["x"])]


def test_geen_link_naar_een_lege_lijst(tmp_path, dataset):
    build(dataset, tmp_path / "site", languages=(DUTCH,))
    html = (tmp_path / "site/index.html").read_text()
    today = dataset.meta["generated"][:10]
    records = list(dataset.records.values())
    for origin, rows in figures.phases(records):
        for phase, count in rows:
            assert (f'href="dossiers.html?fase={quote(phase)}"' in html) == bool(count), origin
    for figure in figures.key_figures(records, today):
        assert (f'href="dossiers.html?lijst={figure.key}"' in html) == bool(figure.value)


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


def test_beschrijving_noemt_eerste_recente_en_volgende_datum():
    events = [
        ("a", "2026-01-01", FIXED),
        ("b", "2026-06-01", FIXED),
        ("c", "2026-06-01", FIXED),
        ("d", "2027-03-01", FIXED),
        ("e", TODAY, EXPECTED),
        ("f", None, "onbekend"),
    ]
    found = figures.steps(record(events=events), TODAY)
    assert [(label, item.day, item.labels, item.date_status) for label, item in found] == [
        ("Eerste datum", "2026-01-01", ["a"], FIXED),
        ("Meest recent", "2026-06-01", ["b", "c"], FIXED),
        ("Hierna", TODAY, ["e"], EXPECTED),
    ]


def test_beschrijving_zegt_alleen_bij_lopende_dossiers_dat_de_volgende_datum_onbekend_is():
    events = [("ingediend", "2026-01-01", FIXED)]
    pending = figures.steps(record(phase="ingediend", events=events), TODAY)
    assert pending[-1] == ("Hierna", None)
    assert [label for label, _ in figures.steps(record(events=events), TODAY)] == ["Meest recent"]


def test_tijdlijn_bevat_mijlpalen_en_alles_met_een_verwachte_datum():
    events = [
        ("ingediend", "2026-01-01", FIXED),
        ("ingediend", "2026-01-01", FIXED),
        ("tk-vergadering", "2026-02-01", FIXED),
        ("tk-vergadering", "2027-01-15", EXPECTED),
        ("in-werking", None, "onbekend"),
    ]
    assert search.timeline([record(events=events)]) == {
        "dossiers": ["nl-1"],
        "namen": ["ingediend", "tk-vergadering"],
        "gebeurtenissen": [("2026-01-01", 0, 0, 0), ("2027-01-15", 0, 1, 1)],
    }


def test_lange_titel_is_ingekort_in_lijsten_maar_vindbaar(tmp_path, dataset):
    title = "Wijziging van " + "een heel lange naam en " * 20 + "slotwoord"
    dataset.records["nl-36777"].update(title=title, alternative_titles=["Trefwoord"])
    build(dataset, tmp_path / "site")
    rows = json.loads((tmp_path / "site/zoekindex.json").read_text())
    (row,) = [row for row in rows if row["id"] == "nl-36777"]
    assert len(row["titel"]) <= 180
    assert row["titel"].endswith(" …")
    assert "nummers" not in row and "ook" not in row
    text = json.loads((tmp_path / "site/zoektekst.json").read_text())
    assert text.keys() == {row["id"] for row in rows}
    numbers, (rest, other) = text["nl-36777"]
    assert "36777" in numbers and other == "Trefwoord"
    assert row["titel"].removesuffix(" …") + rest[0] == title
    assert title in (tmp_path / "site/dossier/nl-36777.html").read_text()


@pytest.mark.parametrize(
    ("listed", "titles", "kept"),
    [
        ("Wet A", ["Wet A"], []),
        ("Wet A en B …", ["Wet A en B, C"], [[", C"]]),
        ("Wet A en B …", ["Wet  A en\nB en C"], [[" en C"]]),
        # Een streepje op de grens hoort bij het woord dat volgt.
        ("Wet EU- …", ["Wet EU-regels"], [["regels"]]),
        # Al te vinden in de lijsttitel of in een andere titel.
        ("Wet A en B …", ["Wet A en B", "A en", "Wet A en B en C", "en B en C"], [[" en C"]]),
        (
            "Wet A en B …",
            ["Besluit D", "Wet A en B en C", "Besluit D (2)"],
            [[" en C"], "Besluit D (2)"],
        ),
        # Niet afgekapt: dan is er geen vervolg.
        ("Wet A", ["Wet A en B"], ["Wet A en B"]),
        ("…", ["Langwoord en B"], ["Langwoord en B"]),
    ],
)
def test_andere_titels_staan_er_een_keer(listed, titles, kept):
    assert search.other_titles(listed, titles) == kept


def open_lines(script):
    """Regels waar een tekst tussen backticks op een andere regel eindigt."""
    return [line for line in script.splitlines() if line.count("`") % 2]


def test_geen_script_heeft_een_tekst_over_meer_regels():
    """`COMMENT` kent die niet en kan er een regel uit weghalen."""
    assert open_lines("a = `een\n// twee`;\nb = `${c}`;") == ["a = `een", "// twee`;"]
    for path in (HERE / "static").glob("*.js"):
        assert open_lines(path.read_text()) == [], path.name


def test_stijlblad_verliest_alleen_witruimte_zonder_betekenis():
    text = """/* Uitleg: { niet } */
main :focus,
a:hover > b { margin: 0 auto; color: var(--a, red); }
@media (min-width: 40rem) and (hover: hover) {
  [data-x="a"] { font: 1rem/1.5 "Segoe UI", serif; margin: 0.5rem 10.5px -0.25em 0; }
}
"""
    assert compact_style(text) == (
        "main :focus,a:hover > b{margin:0 auto;color:var(--a,red)}"
        '@media (min-width:40rem) and (hover:hover){[data-x="a"]{font:1rem/1.5 "Segoe UI",serif;'
        "margin:.5rem 10.5px -.25em 0}}"
    )
    # Binnen aanhalingstekens betekent witruimte wel iets. Die teksten blijven dus gelijk.
    style = "\n".join(path.read_text() for path in sorted((HERE / "static").glob("*.css")))
    quoted = re.findall(r'"[^"]*"', style)
    assert quoted == re.findall(r'"[^"]*"', compact_style(style)) and quoted


def test_scripts_gaan_zonder_commentaar_naar_de_bezoeker(tmp_path, dataset):
    build(dataset, tmp_path / "site")
    for path in (HERE / "static").glob("*.js"):
        lines = [line.lstrip() for line in path.read_text().splitlines() if line.strip()]
        code = [line for line in lines if not line.strip().startswith(("//", "/**"))]
        sent = re.sub(r"[?]v=\w+", "", (tmp_path / "site/static" / path.name).read_text())
        assert [line for line in sent.splitlines() if line.strip()] == code, path.name
        assert len(code) < len(lines), path.name


def test_genoemd_kamerstuk_verwijst_naar_het_dossier(tmp_path, dataset):
    """Ook als dat een toevoeging heeft, zoals een rijkswet."""
    dataset.records["nl-36777"]["identifiers"]["kamerstuk"] = ["36777 (R2211)"]
    source = {"source": "eu-cellar", "url": "https://eur-lex.europa.eu/x"}
    dataset.records["nl-stb-2026-1"]["relations"] = [
        {"kind": "nederlandse-omzetting", "target": "72025L0001", "note": "", **source},
        {"kind": "genoemd-kamerstuk", "target": "36777", "note": "Geen bewijs.", **source},
    ]
    html = page(dataset, tmp_path / "site", "dossier/nl-stb-2026-1.html")
    assert re.search(r'Noemt Kamerstuk 36777: \s*<a href="../dossier/nl-36777.html"', html)
    assert "Geen bewijs." in html
    html = (tmp_path / "site/dossier/nl-36777.html").read_text()
    assert re.search(
        r'Genoemd bij de publicatie van \s*<a href="../dossier/nl-stb-2026-1.html"', html
    )
    assert "Geen bewijs." in html


def test_richtlijn_toont_omzetting_in_nederland(tmp_path, dataset):
    item = next(r for r in dataset.records.values() if r["origin"] == "eu")
    item["kind"] = "richtlijn"
    html = page(dataset, tmp_path / "site", f"dossier/{item['id']}.html")
    assert "De bron vermeldt geen uiterste datum." in html
    assert "geen Nederlandse regelgeving die bij deze richtlijn is gemeld" in html
    item["transposition_deadlines"] = ["2027-06-01"]
    item["relations"] = [
        {
            "kind": "nederlandse-omzetting",
            "target": "72025L0001",
            "source": "eu-cellar",
            "url": item["url"],
            "note": "Staatsblad, 449, 2025-12-23",
        }
    ]
    html = page(dataset, tmp_path / "site", f"dossier/{item['id']}.html")
    assert ">1 juni 2027</time>" in html
    assert "Staatsblad, 449, 23 december 2025" in html


def amends(target, title="", kind="wijzigt"):
    """Een relatie met een regeling: uit het BWB, of met een CELEX-nummer uit Cellar."""
    dutch = target.startswith("BWB")
    host = "wetten.overheid.nl" if dutch else "eur-lex.europa.eu"
    source = "bwb" if dutch else "eu-cellar"
    url = f"https://{host}/{target}"
    return {"kind": kind, "target": target, "source": source, "url": url, "note": title or target}


def section(html, name):
    """De tekst van één onderdeel van een dossier, met de links die erin staan."""
    part = html.split(f' aria-labelledby="{name}">')[1].split("</section>")[0]
    text = " ".join(re.sub(r"<[^>]+>", " ", part).split())
    return unescape(text), re.findall(r'href="([^"]+)"', part)


def test_dossier_toont_wat_het_wijzigt_en_intrekt(tmp_path, dataset):
    dataset.records["nl-stb-2026-1"]["relations"] = [
        amends("BWBR0002471", "Wet op de loonbelasting 1964"),
        amends("BWBR0030517", "Besluit <b>tarieven</b>", kind="trekt-in"),
        amends("BWBR0000901"),
    ]
    html = page(dataset, tmp_path / "site", "dossier/nl-stb-2026-1.html")
    text, links = section(html, "wijzigt")
    amended, repealed = text.split("Volgens het Basiswettenbestand trekt de publicatie in:")
    assert "Volgens het Basiswettenbestand wijzigt de publicatie:" in amended
    assert "Wet op de loonbelasting 1964 BWBR0002471" in amended
    assert "Besluit <b>tarieven</b> BWBR0030517" in repealed
    assert "hoeft nog niet te gelden" in text and "onvolledig" in text
    assert links == [
        "https://wetten.overheid.nl/BWBR0000901",
        "https://wetten.overheid.nl/BWBR0002471",
        "https://wetten.overheid.nl/BWBR0030517",
    ]
    # Zonder titel is het nummer de link, en staat het er niet twee keer.
    assert amended.count("BWBR0000901") == 1
    assert "<b>tarieven" not in html and 'id="verwant"' not in html


def test_gegevens_noemen_alleen_de_eigen_regeling(tmp_path, dataset):
    """Wat de publicatie wijzigt, staat al in de lijst. Zonder lijst blijven alle nummers staan."""
    item = dataset.records["nl-stb-2026-1"]
    item["identifiers"]["bwb"] = ["BWBR0002471", "BWBR0050714"]
    item["relations"] = []
    path = "dossier/nl-stb-2026-1.html"
    assert "<dd>BWBR0002471, BWBR0050714</dd>" in page(dataset, tmp_path / "zonder", path)
    item["relations"] = [amends("BWBR0002471", "Wet op de loonbelasting 1964")]
    assert "<dd>BWBR0050714</dd>" in page(dataset, tmp_path / "met", path)
    item["identifiers"]["bwb"] = ["BWBR0002471"]
    assert "Regeling in het Basiswettenbestand" not in page(dataset, tmp_path / "alleen", path)


def test_europese_wijziging_kan_ook_een_verbetering_zijn(tmp_path, dataset):
    title = "Verordening (EG) nr. 396/2005 " + "tot vaststelling van maximumgehalten " * 8
    dataset.records["eu-2025-0001-cod"]["relations"] = [amends("32005R0396", title.strip())]
    text, links = section(
        page(dataset, tmp_path / "site", "dossier/eu-2025-0001-cod.html"), "wijzigt"
    )
    assert "Volgens EUR-Lex wijzigt of verbetert de publicatie de tekst van:" in text
    assert "… 32005R0396" in text and title.strip() not in text
    assert links == ["https://eur-lex.europa.eu/32005R0396"]


def test_redactionele_titel_blijft_herkenbaar_als_hij_wordt_ingekort(tmp_path, dataset):
    mark = "(redactionele titel)"
    dataset.records["nl-stb-2026-1"]["relations"] = [
        amends("BWBR0000001", f"{'Aanpassingswet ' * 20}{mark}"),
        amends("BWBR0014195", f"Uitvoeringswet EU-richtlijn 1999/70/EG {mark}"),
    ]
    text, _ = section(page(dataset, tmp_path / "site", "dossier/nl-stb-2026-1.html"), "wijzigt")
    assert f"Aanpassingswet … {mark} BWBR0000001" in text
    assert f"Uitvoeringswet EU-richtlijn 1999/70/EG {mark} BWBR0014195" in text


def test_veel_wijzigingen_staan_niet_allemaal_open(tmp_path, dataset):
    item = dataset.records["nl-stb-2026-1"]
    for count, more in ((5, 0), (6, 1), (55, 50)):
        item["relations"] = [amends(f"BWBR9{n:06}", f"Wet {n:02}") for n in reversed(range(count))]
        html = page(dataset, tmp_path / "site", "dossier/nl-stb-2026-1.html")
        text, links = section(html, "wijzigt")
        assert len(links) == count
        shown, _, rest = text.partition(f"Nog {more} tonen")
        assert shown.count("BWBR") == 5 and rest.count("BWBR") == more
        assert shown.index("Wet 00") < shown.index("Wet 04")


def test_gewijzigd_door_volgt_uit_de_andere_dossiers(tmp_path, dataset):
    law, change = dataset.records["nl-stb-2026-1"], dataset.records["nl-stb-2026-2"]
    act, correction = dataset.records["eu-2025-0001-cod"], dataset.records["eu-2025-0002-cod"]
    law["identifiers"]["bwb"] = ["BWBR0050710", "BWBR0002471"]
    law["relations"] = [amends("BWBR0002471", "Wet op de loonbelasting 1964")]
    change["identifiers"]["bwb"] = ["BWBR0050710", "BWBR0002471"]
    change["relations"] = [
        amends("BWBR0050710", "Uitvoeringswet"),
        amends("BWBR0002471", "Wet op de loonbelasting 1964"),
    ]
    act["identifiers"]["celex"] = ["52025PC0001", "32025R0001"]
    correction["relations"] = [amends("32025R0001", "Verordening")]
    build(dataset, tmp_path / "site")

    def read(record):
        return (tmp_path / f"site/dossier/{record['id']}.html").read_text()

    text, links = section(read(law), "gewijzigd-door")
    assert text.startswith("Publicaties die dit wijzigen ")
    assert "Wijzigt Uitvoeringswet (BWBR0050710). Bron: Basiswettenbestand" in text
    assert links == ["../dossier/nl-stb-2026-2.html", "https://wetten.overheid.nl/BWBR0050710"]
    text, links = section(read(change), "wijzigt")
    assert "../dossier/nl-stb-2026-1.html" in links and "Dossier over BWBR0050710" in text
    # Een regeling die beide alleen wijzigen, is van geen van beide.
    assert "Dossier over BWBR0002471" not in text
    assert 'id="gewijzigd-door"' not in read(change)

    text, links = section(read(act), "gewijzigd-door")
    assert "Wijzigt of verbetert de tekst van 32025R0001. Bron: EUR-Lex" in text
    assert "../dossier/eu-2025-0001-cod.html" in section(read(correction), "wijzigt")[1]

    change["relations"][0]["kind"] = "trekt-in"
    build(dataset, tmp_path / "site")
    text, _ = section(read(law), "gewijzigd-door")
    assert text.startswith("Publicaties die dit wijzigen of intrekken ")
    assert "Trekt Uitvoeringswet (BWBR0050710) in. Bron: Basiswettenbestand" in text


def test_regeling_die_bij_twee_dossiers_hoort_krijgt_geen_link(tmp_path, dataset):
    """Een novelle kan een regeling mee invoeren. Dan is niet zeker welk dossier het is."""
    for name in ("nl-stb-2026-1", "nl-36777"):
        dataset.records[name]["identifiers"]["bwb"] = ["BWBR0052753"]
    dataset.records["nl-stb-2026-2"]["relations"] = [amends("BWBR0052753", "Wet regie")]
    html = page(dataset, tmp_path / "site", "dossier/nl-stb-2026-2.html")
    assert section(html, "wijzigt")[1] == ["https://wetten.overheid.nl/BWBR0052753"]
    assert 'id="gewijzigd-door"' not in (tmp_path / "site/dossier/nl-stb-2026-1.html").read_text()


def test_zonder_bekende_relatie_beweert_het_dossier_niets(tmp_path, dataset):
    for item in dataset.records.values():
        item["relations"] = []
    dataset.records["nl-stb-2026-1"]["relations"] = [
        amends("BWBR0002471", "Onbekende soort", kind="schort-op")
    ]
    build(dataset, tmp_path / "site")
    for path in (tmp_path / "site/dossier").glob("*.html"):
        html = path.read_text()
        assert 'id="wijzigt"' not in html and 'id="gewijzigd-door"' not in html
        assert "Onbekende soort" not in html


def test_amvb_toont_de_grondslag_en_de_wet_de_amvb(tmp_path, dataset):
    for item in dataset.records.values():
        item["relations"] = []
    decree, law = dataset.records["nl-stb-2026-1"], dataset.records["nl-36777"]
    decree["kind"] = "amvb"
    law["identifiers"]["bwb"] = ["BWBR0050714"]
    decree["relations"] = [
        amends("BWBR0004541", "Kadasterwet", kind="grondslag"),
        amends("BWBR0050714", "<b>Energiewet</b>", kind="grondslag"),
        amends("BWBR0000009", kind="grondslag"),
        amends("BWBR0050714", "Energiewet"),
    ]
    html = page(dataset, tmp_path / "site", "dossier/nl-stb-2026-1.html")
    text, links = section(html, "grondslag")
    assert text.startswith("Grondslag Volgens het Basiswettenbestand rust deze AMvB op:")
    assert "Kadasterwet BWBR0004541" in text and "<b>Energiewet</b> BWBR0050714" in text
    assert text.count("BWBR0000009") == 1 and "<b>Energie" not in html
    assert text.endswith("Dit is de grondslag bij de invoering. De lijst kan onvolledig zijn.")
    assert links == [
        "https://wetten.overheid.nl/BWBR0050714",
        "../dossier/nl-36777.html",
        "https://wetten.overheid.nl/BWBR0000009",
        "https://wetten.overheid.nl/BWBR0004541",
    ]
    assert html.index('id="grondslag"') < html.index('id="wijzigt"')

    other = (tmp_path / "site/dossier/nl-36777.html").read_text()
    text, links = section(other, "rust-hierop")
    assert text.startswith("AMvB's die hierop rusten ")
    assert "Rust op <b>Energiewet</b> (BWBR0050714). Bron: Basiswettenbestand" in text
    assert text.endswith("Er kunnen er meer zijn: niet van elke AMvB is de grondslag bekend.")
    assert links == ["../dossier/nl-stb-2026-1.html", "https://wetten.overheid.nl/BWBR0050714"]
    # Wijzigen en rusten op zijn twee verschillende dingen.
    assert "Wijzigt Energiewet (BWBR0050714)" in section(other, "gewijzigd-door")[0]
    assert "Kadasterwet" not in section(html, "wijzigt")[0]


def test_grondslag_bepaalt_niet_wie_een_regeling_invoert(tmp_path, dataset):
    """Ook niet als de AMvB dezelfde regeling wijzigt, en die dus bij haar nummers staat."""
    for item in dataset.records.values():
        item["relations"], item["identifiers"]["bwb"] = [], ["BWBR0000099"]
    law, decree = dataset.records["nl-36777"], dataset.records["nl-stb-2026-1"]
    law["identifiers"]["bwb"] = ["BWBR0050714"]
    decree["identifiers"]["bwb"] = ["BWBR0060000"]
    before = _regulations(list(dataset.records.values()))
    assert before == {"BWBR0050714": law, "BWBR0060000": decree} | {
        number: item
        for item in dataset.records.values()
        for number in item["identifiers"].get("celex", [])
    }
    ground = amends("BWBR0050714", "Energiewet", kind="grondslag")
    decree["relations"] = [ground]
    assert _regulations(list(dataset.records.values())) == before
    decree["identifiers"]["bwb"].append("BWBR0050714")
    decree["relations"] = [ground, amends("BWBR0050714", "Energiewet")]
    assert _regulations(list(dataset.records.values())) == before
    # Voeren twee dossiers de wet in, dan is niet zeker welk dossier het is.
    dataset.records["nl-stb-2026-2"]["identifiers"]["bwb"] = ["BWBR0050714"]
    html = page(dataset, tmp_path / "site", "dossier/nl-stb-2026-1.html")
    assert section(html, "grondslag")[1] == ["https://wetten.overheid.nl/BWBR0050714"]
    assert 'id="rust-hierop"' not in (tmp_path / "site/dossier/nl-36777.html").read_text()


def test_amvb_zonder_grondslag_zegt_er_niets_over(tmp_path, dataset):
    dataset.records["nl-stb-2026-1"].update(kind="amvb", relations=[])
    html = page(dataset, tmp_path / "site", "dossier/nl-stb-2026-1.html")
    assert "grondslag" not in html and "rust" not in main_part(html).lower()


def facts(html):
    """De tekst onder Gegevens op een dossierpagina."""
    return section(html, "gegevens")[0]


def sector_part(html, key):
    """De tekst en links van één sector op sectoren.html."""
    part = html.split(f'<h3 id="{key}">')[1].split("<h3")[0].split("</section>")[0]
    text = " ".join(re.sub(r"<[^>]+>", " ", part).split())
    return unescape(text), re.findall(r'href="([^"]+)"', part)


def test_dossier_zegt_waaruit_een_sector_volgt(tmp_path, dataset):
    dataset.records["nl-stb-2026-1"]["subjects"] = [
        "Natuur en milieu | Energie",
        "Werk | Werkgelegenheid",
        "Recht | <b>",
    ]
    act = dataset.records["eu-2025-0001-cod"]
    act["subjects"] = ["Informatica", "Interne markt - Beginselen"]
    act["eurovoc"] = ["3030", "5188", "3027"]
    out = tmp_path / "site"
    html = page(dataset, out, "dossier/nl-stb-2026-1.html")
    check_links(out)
    text = facts(html)
    assert "Energie en nutsvoorzieningen volgens het onderwerp “Natuur en milieu: Energie”" in text
    assert "Arbeid en sociale zekerheid volgens het onderwerp “Werk: Werkgelegenheid”" in text
    assert "Natuur en milieu: Energie Werk: Werkgelegenheid Recht: <b>" in text
    assert "../sectoren.html" in section(html, "gegevens")[1]
    assert "Geen sector bekend" not in html
    text = facts((out / "dossier/eu-2025-0001-cod.html").read_text())
    assert (
        "ICT en software volgens het onderwerp “Informatica”, het EuroVoc-trefwoord "
        "“kunstmatige intelligentie” en het EuroVoc-trefwoord “informatietechnologie”"
    ) in text
    assert "Cybersecurity volgens het EuroVoc-trefwoord “computercriminaliteit”" in text


def test_dossier_zonder_sector_zegt_waarom(tmp_path, dataset):
    """Het ene onderwerp past nergens bij, de andere dossiers hebben er geen."""
    dataset.records["nl-stb-2026-1"]["subjects"] = ["Financiën | Belasting"]
    out = tmp_path / "site"
    text = facts(page(dataset, out, "dossier/nl-stb-2026-1.html"))
    assert "Geen sector bekend" in text and "Het onderwerp van dit dossier past bij geen" in text
    text = facts((out / "dossier/nl-stb-2026-2.html").read_text())
    assert "De bron gaf geen onderwerp." in text and "voorstel" not in text
    text = facts((out / "dossier/nl-36777.html").read_text())
    assert "LexScope vond daar geen publicatie van dit voorstel" in text
    dataset.records["nl-stb-2026-1"]["subjects"].append("Recht | Strafrecht")
    text = facts(page(dataset, out, "dossier/nl-stb-2026-1.html"))
    assert "De onderwerpen van dit dossier passen bij geen sector" in text


def test_sectorpagina_noemt_aantallen_onderwerpen_en_wat_ontbreekt(tmp_path, dataset):
    records = dataset.records
    for item in records.values():
        item.update(subjects=[], eurovoc=[])
    records["nl-stb-2026-1"]["subjects"] = ["Verkeer | Weg", "Recht | <i>Strafrecht</i>"]
    records["nl-stb-2026-2"]["subjects"] = ["Verkeer | Spoor"]
    records["eu-2025-0001-cod"]["eurovoc"] = ["4654"]
    out = tmp_path / "site"
    html = page(dataset, out, "sectoren.html")
    check_links(out)
    text, links = sector_part(html, "mobiliteit")
    assert "2 Nederlandse dossiers" in text
    assert "dossiers.html?sector=mobiliteit&amp;herkomst=nl" in links
    assert "Verkeer: Spoor" in text and "Verkeer: Weg" in text
    assert "Geen Europese dossiers: LexScope vond daarbij in EUR-Lex geen onderwerp of tref" in text
    text, links = sector_part(html, "automotive")
    assert "1 Europees dossier" in text and "motorvoertuig (EuroVoc-trefwoord)" in text
    assert (
        "Geen Nederlandse dossiers: LexScope vond daarbij in het Staatsblad geen onderwerp" in text
    )
    assert links == ["dossiers.html?sector=automotive&amp;herkomst=eu", "rss/automotive.xml"]
    assert "Dat betekent niet dat er niets speelt" in sector_part(html, "zorg")[0]
    assert sector_part(html, "zorg")[1] == []
    text, _ = section(html, "zonder-sector")
    assert "Recht: <i>Strafrecht</i>" in text
    totals = Counter(item["origin"] for item in records.values())
    missing = f"{totals['nl'] - 2} van de {totals['nl']} Nederlandse"
    text, links = section(html, "ontbreekt")
    assert missing in text and f"{totals['eu'] - 1} van de {totals['eu']} Europese" in text
    assert "dossiers.html?sector=onbekend&amp;herkomst=nl" in links
    assert missing in (out / "dossiers.html").read_text()
    assert 'href="sectoren.html"' in (out / "over.html").read_text()
    # Zonder JavaScript werkt het filter niet; dan is de sector hier te vinden.
    assert (out / "alle-dossiers.html").read_text().count(", Mobiliteit en transport</span>") == 2


def test_onbekend_is_geen_sleutel_van_een_sector():
    """Het filter op Dossiers gebruikt die waarde voor dossiers zonder sector."""
    assert "onbekend" not in sectors.load().names


def test_sectorpagina_linkt_naar_precies_de_feeds_die_bestaan(tmp_path, dataset):
    dataset.records["nl-stb-2026-1"]["subjects"] = ["Verkeer | Weg", "Werk | Werkgelegenheid"]
    out = tmp_path / "site"
    html = page(dataset, out, "sectoren.html")
    feeds = re.findall(r'<a href="(rss/[^"]+)">([^<]+)</a>', html)
    assert {link for link, _ in feeds} == {f"rss/{path.name}" for path in (out / "rss").iterdir()}
    names = [name for _, name in feeds]
    assert "RSS-feed Mobiliteit en transport" in names and len(set(names)) == len(names) == 2
    text, links = section(html, "volgen")
    assert "Zo'n feed is niet volledig" in text and "rss.xml" in links
    assert html.count("feed is niet volledig") == 1


@pytest.mark.parametrize("kind", ["wijzigt", "grondslag"])
def test_regelingrelaties_veranderen_alleen_dossierpagina_en_volledige_export(
    tmp_path, dataset, kind
):
    for item in dataset.records.values():
        item["relations"] = []

    def contents(out):
        build(dataset, out)
        return {
            path.relative_to(out).as_posix(): path.read_bytes()
            for path in out.rglob("*")
            if path.is_file()
        }

    before = contents(tmp_path / "voor")
    dataset.records["nl-stb-2026-1"]["relations"] = [
        amends("BWBR0002471", "Loonbelasting", kind=kind)
    ]
    after = contents(tmp_path / "na")
    changed = {name for name in before | after if before.get(name) != after.get(name)}
    assert changed == {*both("dossier/nl-stb-2026-1.html"), "export/dossiers.json"}


def test_dossier_toont_wat_vanzelf_vervalt(tmp_path, dataset):
    lapses = {
        "BWBR0000901": ("Regeling heffing", "2026-07-17"),
        "BWBR0000902": ("Regeling <b>warmte</b> (redactionele titel)", "2027-01-01"),
        "BWBR0000903": ("", None),
        "BWBR0000904": ("Regeling vandaag", TODAY),
    }
    dataset.records["nl-stb-2026-1"]["relations"] = [
        amends(number, title, kind="vervalt-van-rechtswege") | ({"date": day} if day else {})
        for number, (title, day) in lapses.items()
    ]
    html = page(dataset, tmp_path / "site", "dossier/nl-stb-2026-1.html")
    text, links = section(html, "vervalt")
    assert sorted(links) == [f"https://wetten.overheid.nl/{number}" for number in lapses]
    assert "Regeling heffing BWBR0000901 Vervallen op 17 juli 2026" in text
    assert (
        "Regeling <b>warmte</b> (redactionele titel) BWBR0000902 Vervalt op 1 januari 2027" in text
    )
    assert "BWBR0000903 De dag is niet bekend" in text
    assert "Regeling vandaag BWBR0000904 Vervalt op" in text
    assert "Een dag in de toekomst kan nog veranderen." in text
    assert "De lijst kan onvolledig zijn." in text
    assert not re.search("trekt in|ingetrokken|wijzig", text, re.IGNORECASE)
    assert 'id="wijzigt"' not in html

    dataset.records["nl-stb-2026-1"]["relations"].pop(1)
    dataset.records["nl-stb-2026-1"]["relations"].pop()
    text, _ = section(page(dataset, tmp_path / "site", "dossier/nl-stb-2026-1.html"), "vervalt")
    assert "toekomst" not in text
    dataset.records["nl-stb-2026-1"]["relations"] = []
    assert 'id="vervalt"' not in page(dataset, tmp_path / "site", "dossier/nl-stb-2026-1.html")


def test_verval_van_rechtswege_telt_nergens_als_wijziging(tmp_path, dataset):
    """Geen pagina per regeling, geen "gewijzigd door" en geen ander dossier dat haar invoerde."""
    for item in dataset.records.values():
        item["relations"] = []
    keys = ("nl-stb-2026-1", "nl-stb-2026-2")
    dataset.records["nl-36777"]["identifiers"]["bwb"] = ["BWBR0002471"]
    owners = _regulations(list(dataset.records.values()))

    def contents(out):
        build(dataset, out)
        found = {path.relative_to(out).as_posix(): path for path in out.rglob("*")}
        return {name: path.read_bytes() for name, path in found.items() if path.is_file()}

    before = contents(tmp_path / "voor")
    for key in keys:
        lapse = amends("BWBR0002471", "Loonbelasting", kind="vervalt-van-rechtswege")
        dataset.records[key]["relations"] = [{**lapse, "date": "2028-01-01"}]
    assert _regulations(list(dataset.records.values())) == owners
    after = contents(tmp_path / "na")
    changed = {name for name in before | after if before.get(name) != after.get(name)}
    assert changed <= {"export/dossiers.json", *both(*(f"dossier/{key}.html" for key in keys))}


def takes_effect(number, day, *others):
    """De gebeurtenis waarmee het BWB zegt wanneer een publicatie een regeling wijzigt."""
    label = "Inwerkingtreding" if day else "Inwerkingtreding, datum nog niet bekend"
    status = "vastgesteld" if day else "onbekend"
    return {
        **{"kind": "in-werking", "label": label, "date": day, "date_status": status},
        **{"source": "bwb", "url": "https://wetten.overheid.nl/" + number, "discovered": TODAY},
        "note": f"Betreft {', '.join([number, *others])}",
    }


def changing(dataset, *days, number="BWBR0005537", title="Algemene wet bestuursrecht"):
    """Evenveel wetten als er reeksen datums zijn, die allemaal dezelfde regeling wijzigen."""
    base = dataset.records["nl-stb-2026-1"]
    for item in dataset.records.values():
        item["relations"] = []
    for index, dates in enumerate(days, 1):
        key = f"nl-stb-2026-{800 + index}"
        dataset.records[key] = {
            **base,
            "id": key,
            "title": f"Wet {index}",
            "alternative_titles": [],
            "identifiers": {},
            "relations": [amends(number, title)],
            "events": [takes_effect(number, day) for day in dates],
        }


def test_regeling_ordent_wijzigingen_op_de_datum_voor_die_regeling(tmp_path, dataset):
    changing(
        dataset,
        ["2025-01-01"],
        ["2026-01-01", "2027-07-01"],
        ["2027-01-01"],
        ["2025-07-01", None],
        ["2024-01-01", "2026-07-01"],
        [],
    )
    # Een datum voor een andere regeling telt niet mee.
    dataset.records["nl-stb-2026-801"]["events"].append(takes_effect("BWBR00055370", "2028-01-01"))
    html = page(dataset, tmp_path / "site", "regeling/BWBR0005537.html")
    check_links(tmp_path / "site")
    assert "<h1" in html and "Algemene wet bestuursrecht</h1>" in html
    assert "2028" not in main_part(html)

    text, links = section(html, "komt")
    assert links == ["../dossier/nl-stb-2026-803.html", "../dossier/nl-stb-2026-802.html"]
    assert "1 juli 2027 vastgestelde datum Wet 2" in text
    assert "Wijzigt deze regeling · Ook genoemd: 1 januari 2026" in text
    text, links = section(html, "onbekend")
    assert links == ["../dossier/nl-stb-2026-804.html", "../dossier/nl-stb-2026-806.html"]
    assert "Ook genoemd: 1 juli 2025" in text
    text, links = section(html, "voorbij")
    assert links == ["../dossier/nl-stb-2026-805.html", "../dossier/nl-stb-2026-801.html"]
    assert "1 juli 2026 Wet 5" in text and "Ook genoemd: 1 januari 2024" in text
    for name, count in (("komt", 2), ("onbekend", 2), ("voorbij", 2)):
        assert re.search(rf'href="#{name}">[^<]+, {count}<', html)
    assert "zegt niet dat ze bij elkaar horen" in html


def test_regeling_krijgt_pas_een_pagina_bij_twee_dossiers(tmp_path, dataset):
    changing(dataset, ["2027-01-01"])
    html = page(dataset, tmp_path / "een", "dossier/nl-stb-2026-801.html")
    assert not list(tmp_path.glob("een/regeling/*")) and "regeling/" not in html
    changing(dataset, ["2027-01-01"], [None])
    html = page(dataset, tmp_path / "twee", "dossier/nl-stb-2026-801.html")
    assert [path.name for path in tmp_path.glob("twee/regeling/*")] == ["BWBR0005537.html"]
    text, links = section(html, "wijzigt")
    assert "Bekijk BWBR0005537 in 2 dossiers" in text
    assert "../regeling/BWBR0005537.html" in links


def test_regeling_toont_soort_grondslag_en_eigen_dossier(tmp_path, dataset):
    changing(dataset, ["2027-01-01"], ["2027-02-01"], [], title="")
    records = dataset.records
    records["nl-stb-2026-802"]["relations"] = [amends("BWBR0005537", kind="trekt-in")]
    records["nl-stb-2026-803"].update(
        kind="amvb", relations=[amends("BWBR0005537", "Awb <i>", kind="grondslag")]
    )
    records["nl-stb-2026-2"]["identifiers"]["bwb"] = ["BWBR0005537"]
    out = tmp_path / "site"
    html = page(dataset, out, "regeling/BWBR0005537.html")
    check_links(out)
    assert "Awb &lt;i&gt;</h1>" in html  # Het nummer is geen naam als een andere relatie die geeft.
    assert 'href="../dossier/nl-stb-2026-2.html">Dossier over BWBR0005537<' in html
    assert "Trekt deze regeling in" in section(html, "komt")[0]
    text, links = section(html, "rust-hierop")
    assert links == ["../dossier/nl-stb-2026-803.html"]
    assert "onbekend" not in re.findall(r'aria-labelledby="([^"]+)"', html)
    own = (out / "dossier/nl-stb-2026-2.html").read_text()
    assert "../regeling/BWBR0005537.html" in section(own, "gewijzigd-door")[1]


def test_regeling_met_alleen_grondslagen_noemt_geen_datum(tmp_path, dataset):
    changing(dataset, [], [])
    for key in ("nl-stb-2026-801", "nl-stb-2026-802"):
        dataset.records[key]["relations"] = [amends("BWBR0005537", "Awb", kind="grondslag")]
    html = page(dataset, tmp_path / "site", "regeling/BWBR0005537.html")
    assert len(section(html, "rust-hierop")[1]) == 2 and "datum" not in main_part(html).lower()


def test_eu_regeling_zegt_dat_de_datum_voor_de_hele_publicatie_geldt(tmp_path, dataset):
    changing(dataset, [], [], number="32005R0396", title="Verordening (EG) nr. 396/2005")
    for key in ("nl-stb-2026-801", "nl-stb-2026-802"):
        start = {**takes_effect("x", "2025-02-19"), "source": "eu-cellar", "note": ""}
        later = {**start, "kind": "toepassing", "label": "Van toepassing", "date": "2027-08-19"}
        dataset.records[key].update(origin="eu", kind="verordening", events=[start, later])
    html = page(dataset, tmp_path / "site", "regeling/32005R0396.html")
    text, _ = section(html, "komt")
    assert "19 augustus 2027 vastgestelde datum" in text
    assert "Van toepassing · Wijzigt of verbetert de tekst van deze regeling" in text
    assert "Ook genoemd: 19 februari 2025 (inwerkingtreding)" in text
    assert "geldt voor de hele publicatie" in section(html, "uitleg")[0]


def test_regeling_met_een_vreemd_nummer_krijgt_geen_pagina(tmp_path, dataset):
    changing(dataset, [], [], number="../../BWB")
    build(dataset, tmp_path / "site")
    assert not list(tmp_path.glob("site/regeling/*"))
    assert "regeling/" not in (tmp_path / "site/dossier/nl-stb-2026-801.html").read_text()


def directive(dataset, deadlines=(), notes=()):
    """Maak van een EU-dossier een vastgestelde richtlijn met Nederlandse meldingen."""
    item = dataset.records["eu-2025-0001-cod"]
    item.update(kind="richtlijn", title="Richtlijn (EU) 2025/1", language="nl")
    item["identifiers"]["celex"] = ["32025L0001"]
    item["transposition_deadlines"] = list(deadlines)
    item["relations"] = [
        {
            "kind": "nederlandse-omzetting",
            "target": f"72025L0001NLD_{number}",
            "source": "eu-cellar",
            "url": "https://eur-lex.europa.eu/legal-content/NL/TXT/?uri=CELEX:32025L0001",
            "note": note,
        }
        for number, note in enumerate(notes, 1)
    ]
    return item


def test_omzetting_ordent_vastgestelde_richtlijnen_op_uiterste_datum():
    def item(name, *days, celex="32025L0001", kind="richtlijn"):
        identifiers = {"celex": ["52024PC0001", celex]}
        return record(kind, transposition_deadlines=list(days), identifiers=identifiers, id=name)

    records = [
        item("later", "2028-01-01"),
        item("deels voorbij", "2026-01-01", "2027-01-01", "2029-01-01"),
        item("vandaag", TODAY),
        item("lang voorbij", "2025-01-01"),
        item("net voorbij", "2025-06-01", "2026-12-23"),
        item("onbekend"),
        item("voorstel", celex="52025PC0001"),
        item("verordening", kind="verordening"),
    ]
    found = figures.transposition(records, TODAY)
    assert {name: [(item["id"], day) for item, day in rows] for name, rows in found.items()} == {
        "komt": [("vandaag", TODAY), ("deels voorbij", "2027-01-01"), ("later", "2028-01-01")],
        "voorbij": [("net voorbij", "2026-12-23"), ("lang voorbij", "2025-01-01")],
        "onbekend": [("onbekend", "")],
    }


def test_omzetting_toont_elke_melding_met_haar_bron(tmp_path, dataset):
    notes = ["Staatsblad, 449, 2025-12-23", "Staatsblad, stb-2025-449", "Staatscourant, 1"]
    item = directive(dataset, ["2025-12-31"], notes)
    html = page(dataset, tmp_path / "site", "omzetting.html")
    assert "Staatsblad, 449, 23 december 2025" in html
    for relation in item["relations"]:
        assert re.search(
            rf'melding {relation["target"]}, bron: <a href="{re.escape(escape(relation["url"]))}">',
            html,
        )
    assert "Geen melding van Nederland in de bron." not in html


@pytest.mark.parametrize("deadlines", [["2025-12-31"], ["2027-12-31"], []])
def test_omzetting_zonder_melding_is_neutraal(tmp_path, dataset, deadlines):
    directive(dataset, deadlines)
    html = page(dataset, tmp_path / "site", "omzetting.html")
    assert "Geen melding van Nederland in de bron." in html
    assert "Geen melding betekent niet dat er geen omzetting is." in html
    main = html[html.index("<main") : html.index("</main>")].lower()
    assert not re.search(r"te laat|\blaat\b|in gebreke|overtred|verzuim|achterstand", main)


@pytest.mark.parametrize(
    ("note", "linked"),
    [
        ("Staatsblad, 2026, 1, {day}", True),
        ("Staatsblad, stb-2026-1, {day}", True),
        ("Staatsblad, 1, {day}", False),  # Jaar ontbreekt
        ("Staatsblad, stb-2026-1", False),  # Datum ontbreekt
        ("Staatsblad, 2026, 1, 2020-01-01", False),
        ("Staatscourant, 2026, 1, {day}", False),
        ("Publicatieblad niet vermeld, 2026, 1, {day}", False),
        ("Staatsblad, 2026, 99999, {day}", False),
    ],
)
def test_melding_linkt_alleen_bij_jaar_nummer_en_datum(tmp_path, dataset, note, linked):
    decree = dataset.records["nl-stb-2026-1"]
    day = figures.published(decree)
    item = directive(dataset, ["2027-06-01"], [note.format(day=day)])
    link = "dossier/nl-stb-2026-1.html"
    main = page(dataset, tmp_path / "site", "omzetting.html").partition("<main")[2]
    assert (f'href="{link}"' in main) == linked
    own = (tmp_path / f"site/dossier/{item['id']}.html").read_text()
    assert (f'href="../{link}"' in own) == linked
    check_links(tmp_path / "site")


def letter(number, end_date, day="2026-01-01", **changes):
    item = {
        "id": f"2026Z{number:05}",
        "subject": f"Ontwerp {number}",
        "article": "Artikel 1 van de Wet (lichte voorhang)",
        "date": day,
        "end_date": end_date,
        "url": f"https://www.tweedekamer.nl/kamerstukken/detail?id=2026D{number:05}&did=1",
    }
    return item | changes


def voorhang(*items, **changes):
    moment = "2026-12-24T04:00:00+00:00"
    state = {"status": "in orde", "last_attempt": moment, "data_from": moment, "last_error": None}
    return state | {"items": list(items)} | changes


def main_part(html):
    return html[html.index("<main") : html.index("</main>")]


def test_voorhang_ordent_op_einddatum():
    items = [
        letter(1, "2026-12-23"),
        letter(2, "2027-02-01"),
        letter(3, None, "2026-02-01"),
        letter(4, TODAY),
        letter(5, "2025-01-01"),
        letter(6, None, "2026-03-01"),
    ]
    found = figures.consultations(items, TODAY)
    assert {name: [int(item["id"][-1]) for item in rows] for name, rows in found.items()} == {
        "loopt": [4, 2],
        "onbekend": [6, 3],
        "voorbij": [1, 5],
    }


def test_voorhang_toont_de_zaken_met_hun_eigen_datum(tmp_path, dataset):
    dataset.voorhang = voorhang(
        letter(1, "2026-12-25"),
        letter(2, None),
        letter(3, "2026-12-24", subject="<b>Titel</b>", article="<i>Artikel</i>"),
        data_from="2026-12-24T23:30:00+00:00",  # In Nederland al 25 december.
    )
    html = main_part(page(dataset, tmp_path / "site", "voorhang.html"))
    assert "25 december 2026, 00:30 uur" in html
    running, unknown, past = re.split(r'<h2 id="(?:onbekend|voorbij)"', html)
    assert "Ontwerp 1" in running
    assert "Ontwerp 2" in unknown and "De bron noemt geen einddatum." in unknown
    assert "&lt;b&gt;Titel&lt;/b&gt;" in past and "&lt;i&gt;Artikel&lt;/i&gt;" in past
    assert "<b>" not in html and "<i>" not in html
    assert 'href="https://www.tweedekamer.nl/kamerstukken/detail?id=2026D00001&amp;did=1"' in html
    assert "dossier/" not in html
    assert "De bron zegt niet of" in html
    assert "Is een termijn verlengd, dan staat dat misschien niet in de bron." in html
    assert "bijgewerkt" not in html
    for name in ("index.html", "over.html"):
        assert 'href="voorhang.html"' in (tmp_path / "site" / name).read_text()
    check_links(tmp_path / "site")


@pytest.mark.parametrize("state", [{}, {"data_from": None, "status": "storing", "items": []}])
def test_voorhang_nog_nooit_opgehaald(tmp_path, dataset, state):
    dataset.voorhang = voorhang(**state) if state else {}
    html = page(dataset, tmp_path / "site", "voorhang.html")
    assert "Deze lijst is nog niet beschikbaar." in html
    assert "<ol" not in main_part(html)
    linking = [
        path.name
        for path in (tmp_path / "site").rglob("*.html")
        if path.name != "voorhang.html" and 'voorhang.html"' in path.read_text()
    ]
    assert linking == []


@pytest.mark.parametrize("status", ["storing", "afwijking"])
def test_voorhang_na_een_mislukte_controle(tmp_path, dataset, status):
    attempt = "2026-12-25T04:00:00+00:00"
    error = {"time": attempt, "kind": status, "message": "<img src=x onerror=alert(1)>"}
    state = {"status": status, "last_attempt": attempt, "last_error": error}
    dataset.voorhang = voorhang(letter(1, "2026-12-24"), **state)
    html = main_part(page(dataset, tmp_path / "site", "voorhang.html"))
    assert "Op 25 december 2026, 05:00 uur lukte het bijwerken niet." in html
    assert "Je ziet de lijst van 24 december 2026, 05:00 uur." in html
    assert "<img" not in html
    # De termijn wordt vergeleken met de dag van de lijst, niet met die van de poging.
    assert html.index("Ontwerp 1") < html.index('<h2 id="voorbij"')


def test_voorhang_zonder_lopende_termijn(tmp_path, dataset):
    dataset.voorhang = voorhang(letter(1, "2026-01-01"))
    html = main_part(page(dataset, tmp_path / "site", "voorhang.html"))
    assert "Op de dag van deze lijst was er geen zaak met een einddatum die nog komt." in html
    assert 'id="onbekend"' not in html


def test_datum():
    assert dutch_date("2027-01-01") == "1 januari 2027"


def test_elke_pagina_heeft_beveiligingsbeleid_en_voorbehoud(tmp_path, dataset):
    build(dataset, tmp_path / "site")
    paths = [
        path for path in (tmp_path / "site").rglob("*.html") if "refresh" not in path.read_text()
    ]
    assert len(paths) > 30
    for path in paths:
        html = path.read_text()
        policy = re.search(r'http-equiv="Content-Security-Policy" content="([^"]+)"', html)[1]
        rules = dict(rule.strip().split(" ", 1) for rule in policy.split(";"))
        assert rules["default-src"] == "'none'", path
        assert rules["script-src"] == rules["style-src"] == "'self'", path
        english = path.is_relative_to(tmp_path / "site/en")
        assert ("not an official publication" if english else DISCLAIMER) in html, path


def test_dossier_meldt_twijfel_en_linkt_naar_de_officiele_bron(tmp_path, dataset):
    bill = dataset.records["nl-36777"]
    bill["status"]["uncertainty"] = "De bron vermeldt de uitkomst niet."
    bill.update(quality="tegenstrijdig", quality_notes=["Twee uitkomsten."], missing_checks=1)
    html = page(dataset, tmp_path / "site", "dossier/nl-36777.html")
    assert "<p>De bron vermeldt de uitkomst niet.</p>" in html
    assert "De bron spreekt zichzelf tegen." in html
    assert "<p>Twee uitkomsten.</p>" in html
    assert "Dit dossier ontbrak bij de laatste controle in de bron." in html
    assert f'<a href="{escape(bill["url"])}">Bekijk bij de officiële bron</a>' in html
    documents = html[html.index('<h2 id="documenten">') :]
    links = re.findall(r'<li><a href="([^"]+)">.*?, (\S+)</span>', documents)
    assert len(links) > 1
    assert {(number, unescape(url)) for url, number in links} == {
        (document["id"], document["url"]) for document in bill["documents"]
    }


@pytest.mark.parametrize("name", ["index.html", "dossier/nl-36777.html"])
def test_verwachte_datum_heet_zo_in_vaste_lijsten(tmp_path, dataset, name):
    for item in dataset.records.values():
        item["events"] = [
            {**item["events"][0], "kind": "in-werking", "date": day, "date_status": status}
            for day, status in (("2026-12-28", EXPECTED), ("2026-12-29", FIXED))
        ]
    html = page(dataset, tmp_path / "site", name)
    assert re.search(r"28 december 2026</time>[^\n]*verwachte datum", html)
    assert not re.search(r"28 december 2026</time>[^\n]*vastgestelde datum", html)


def test_externe_tekst_wordt_niet_uitgevoerd(tmp_path, dataset):
    for item in dataset.records.values():
        item["title"] = '<script>alert("x")</script>'
        item["alternative_titles"] = []
    html = page(dataset, tmp_path / "site")
    assert "<script>alert" not in html
    assert "&lt;script&gt;" in html
    assert not re.search(r"<script(?![^>]* src=)|\son\w+=|\sstyle=", html)


def test_storing_staat_op_het_dashboard(tmp_path, raw):
    run(tmp_path / "data", raw)
    html = page(files.read(tmp_path / "data"), tmp_path / "site")
    # Alleen de verborgen melding die bronnen.js na 48 uur toont.
    assert re.findall(r'<\w+[^>]*class="notice"[^>]*>', html) == re.findall(
        r"<p[^>]* hidden>", html
    )
    run(tmp_path / "data", raw, days=1, failing=["bwb"])
    html = page(files.read(tmp_path / "data"), tmp_path / "site")
    assert "Basiswettenbestand: storing." in html
    assert "24 december 2026" in html


def details(html, name):
    """De gegevens van één bron op de statuspagina, als term en waarde."""
    part = html[html.index(f">{name}</a>") :].partition("</section>")[0]
    pairs = re.findall(r"<dt>(.*?)</dt>\s*<dd>(.*?)</dd>", part, re.DOTALL)
    return {term: re.sub(r"<[^>]+>", "", value).strip() for term, value in pairs}


def test_statuspagina_bij_een_goede_run(tmp_path, dataset):
    html = page(dataset, tmp_path / "site", "bronnen.html")
    assert "niet verwerkt" not in html
    assert details(html, "Tweede Kamer") == {
        "Status": "In orde. Het laatste antwoord was bruikbaar.",
        "Laatste poging": "24 december 2026, 05:00 uur",
        "Laatste succes": "24 december 2026, 05:00 uur",
        "Gebruikte gegevens van": "24 december 2026, 05:00 uur",
        "Structuur laatst goed": "24 december 2026, 05:00 uur",
        "Aantal records": "2",
    }
    assert "niet verwerkt" not in (tmp_path / "site/index.html").read_text()


def test_statuspagina_bij_storing_en_herstel(tmp_path, raw):
    data, out = tmp_path / "data", tmp_path / "site"
    run(data, raw)
    run(data, raw, days=1, failing=["bwb"])
    found = details(page(files.read(data), out, "bronnen.html"), "Basiswettenbestand")
    assert found["Status"].startswith("Storing. ")
    assert found["Laatste poging"].startswith("25 december")
    assert found["Gebruikte gegevens van"].startswith("24 december")
    assert found["Fout"] == "25 december 2026, 05:00 uur: HTTP 503"
    run(data, raw, days=2)
    found = details(page(files.read(data), out, "bronnen.html"), "Basiswettenbestand")
    assert found["Status"].startswith("In orde. ")
    assert "Fout" not in found
    assert found["Laatste storing"].startswith("25 december")


def test_lopend_dossier_meldt_een_publicatie_die_het_noemt(tmp_path, dataset):
    """Zo'n voorstel telt als actief, terwijl de wet al gepubliceerd kan zijn."""
    note = "Een publicatie in het Staatsblad noemt dit dossier."
    bill = dataset.records["nl-36777"]
    decree = dataset.records["nl-stb-2026-1"]
    source = {"source": "officiele-publicaties", "url": decree["url"]}
    decree["relations"] = [
        {"kind": "genoemd-kamerstuk", "target": "36777", "note": "Geen bewijs.", **source}
    ]
    assert note not in page(dataset, tmp_path / "site", "dossier/nl-36777.html")
    bill["status"]["phase"] = "besluit Eerste Kamer genomen"
    assert note in page(dataset, tmp_path / "site", "dossier/nl-36777.html")


def test_geblokkeerde_run_meldt_dat_de_vorige_versie_zichtbaar_blijft(tmp_path, raw):
    data, out = tmp_path / "data", tmp_path / "site"
    run(data, raw)
    # Eén foute bron houdt de andere niet tegen; twee wel.
    raw["officiele-publicaties"][0]["url"] = "javascript:alert(1)"
    raw["tweede-kamer"][0]["Kamerstukdossier"] = []
    assert not run(data, raw, days=1).published
    dataset = files.read(data)
    for name in ("index.html", "bronnen.html"):
        html = page(dataset, out, name)
        assert "De laatste controle, op 25 december 2026, 05:00 uur, is niet verwerkt." in html
        assert "Je ziet de vorige versie, van 24 december 2026, 05:00 uur." in html
    # Een nieuwere datum dan de dossiers zelf kan niet kloppen.
    dataset.sources["bwb"].pop("data_from", None)
    found = details(page(dataset, out, "bronnen.html"), "Basiswettenbestand")
    assert found["Gebruikte gegevens van"] == "Onbekend"
    dataset.sources["bwb"]["data_from"] = "2026-12-24T04:00:00+00:00"
    found = details(page(dataset, out, "bronnen.html"), "Basiswettenbestand")
    assert found["Gebruikte gegevens van"].startswith("24 december")


def test_overgeslagen_bron_en_vijandige_foutmelding(tmp_path, dataset):
    dataset.sources["bwb"].update(
        status="overgeslagen",
        last_success=None,
        last_structure_check=None,
        last_error={
            "time": "2026-12-24T04:00:00+00:00",
            "kind": "overgeslagen",
            "message": "<img src=x onerror=alert(1)>",
        },
    )
    dataset.sources["bwb"]["data_from"] = None
    html = page(dataset, tmp_path / "site", "bronnen.html")
    found = details(html, "Basiswettenbestand")
    assert found["Status"].startswith("Overgeslagen. ")
    assert found["Laatste succes"] == "Nog niet"
    assert found["Gebruikte gegevens van"] == "Onbekend"
    assert "&lt;img src=x" in found["Fout"]
    assert "<img" not in html
    index = (tmp_path / "site/index.html").read_text()
    assert "Basiswettenbestand: overgeslagen." in index


def check_links(out):
    """Elke interne link moet in deze build bestaan, ook op dossierpagina's en met een `?`."""
    pages = {path.resolve(): path.read_text() for path in out.rglob("*.html")}
    for path, html in pages.items():
        for link in re.findall(r'(?:href|src)="([^"]*)"', html):
            if link.startswith("https://"):
                continue
            url = urlsplit(unescape(link))
            # Alleen 404.html heeft links met het basispad, omdat die op elk adres verschijnt.
            absolute = path.name == "404.html" and url.path.startswith("/LexScope/")
            start = out if absolute else path.parent
            local = url.path.removeprefix("/LexScope/") if absolute else url.path
            target = (start / unquote(local)).resolve() if url.path else path
            assert target.is_file(), f"{path.name}: {link}"
            assert target.is_relative_to(out.resolve()), f"{path.name}: {link}"
            if url.fragment:
                assert f'id="{url.fragment}"' in pages[target], f"{path.name}: {link}"


def test_interne_links_bestaan(tmp_path, dataset):
    dataset.meta["replaced"] = {"nl-stb-2026-99": "nl-36932"}
    build(dataset, tmp_path / "site")
    check_links(tmp_path / "site")
    assert "nl-36932.html" in (tmp_path / "site/dossier/nl-stb-2026-99.html").read_text()


def test_foutpagina_werkt_op_elk_adres(tmp_path, dataset):
    html = page(dataset, tmp_path / "site", "404.html")
    links = re.findall(r'(?:href|src)="([^"]*)"', html)
    assert [link for link in links if not link.startswith(("/LexScope/", "#"))] == []
    assert '<meta name="robots" content="noindex">' in html
    assert "404.html" not in (tmp_path / "site/index.html").read_text()


def test_verwijzing_overschrijft_nooit_een_dossier(tmp_path, dataset):
    dataset.meta["replaced"] = {"nl-36777": "nl-36932"}
    html = page(dataset, tmp_path / "site", "dossier/nl-36777.html")
    assert "Dossier verplaatst" not in html
    assert "36777" in html


def test_document_en_gebeurtenis_zonder_datum(tmp_path, dataset):
    """Het schema staat een onbekende datum toe, ook naast een bekende."""
    item = dataset.records["nl-36777"]
    item["documents"].append({**item["documents"][0], "id": "zonder-datum", "date": None})
    undated = dataset.records["nl-stb-2026-1"]
    for part in (*undated["events"], *undated["documents"]):
        part["date"] = None
    for event in undated["events"]:
        event["date_status"] = "onbekend"
    assert not schema.errors(item) + schema.errors(undated)

    html = page(dataset, tmp_path / "site", "dossier/nl-36777.html")
    listed = re.findall(r'<span class="note">(.*?)</span>', html[html.index('id="documenten"') :])
    assert "zonder-datum" in listed[-1]
    assert "datum onbekend" in listed[-1]
    assert "Datum onbekend" in (tmp_path / "site/dossier/nl-stb-2026-1.html").read_text()
    assert "<option></option>" not in (tmp_path / "site/dossiers.html").read_text()


def test_oude_paginas_verdwijnen(tmp_path, dataset):
    (tmp_path / "site").mkdir()
    (tmp_path / "site" / "oud.html").write_text("oud")
    build(dataset, tmp_path / "site")
    assert not (tmp_path / "site" / "oud.html").exists()


def test_elke_gebeurtenis_linkt_naar_haar_bron(tmp_path, dataset):
    build(dataset, tmp_path / "site")
    for key, item in dataset.records.items():
        timeline = page(dataset, tmp_path / "site", f"dossier/{key}.html").split("<section")[1]
        linked = [unescape(link) for link in re.findall(r'<a href="(https:[^"]+)"', timeline)]
        assert linked == [event["url"] for event in item["events"]]


def test_exports_staan_op_de_website_en_zijn_vindbaar(tmp_path, dataset):
    build(dataset, tmp_path / "site")
    for name in ("rss.xml", "export/dossiers.json", "export/dossiers.csv"):
        assert (tmp_path / "site" / name).stat().st_size
        assert f'href="{name}"' in (tmp_path / "site/over.html").read_text()
    assert 'href="rss.xml">RSS-feed' in (tmp_path / "site/nieuw.html").read_text()


def test_elk_dossier_heeft_een_eigen_omschrijving(tmp_path, dataset):
    build(dataset, tmp_path / "site")
    for folder in ("", "en/"):
        found = {}
        for key in dataset.records:
            html = (tmp_path / f"site/{folder}dossier/{key}.html").read_text()
            (found[key],) = re.findall(r'<meta name="description" content="([^"]*)">', html)
            assert f'<meta property="og:description" content="{found[key]}">' in html
            assert "&lt;" not in found[key]
            title = re.search(r'<meta property="og:title" content="([^"]*)">', html)[1]
            assert title and f">{title} – LexScope</title>" in html
        assert len(set(found.values())) == len(found)
    html = (tmp_path / "site/dossier/nl-36777.html").read_text()
    text = re.search(r'name="description" content="([^"]*)"', html)[1]
    status = dataset.records["nl-36777"]["status"]
    assert text.startswith("Wet, Kamerstuk 36777. ") and str(status["phase"]) in text.lower()
    assert dutch_date(status["date"]) in text and "Bijgewerkt op " in text


def test_sitemap_noemt_precies_de_paginas_die_bestaan(tmp_path, dataset):
    dataset.meta["replaced"] = {"nl-oud": "nl-36777"}
    build(dataset, tmp_path / "site")
    site = tmp_path / "site"
    root = ElementTree.fromstring((site / "sitemap.xml").read_text())
    name = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
    found = {url.findtext(f"{name}loc"): url.findtext(f"{name}lastmod") for url in root}
    assert len(found) == len(root)
    own = {}
    for path in site.rglob("*.html"):
        page, html = path.relative_to(site).as_posix(), path.read_text()
        canonical = re.findall(r'<link rel="canonical" href="([^"]*)">', html)
        if page == "404.html" or path.stem == "nl-oud":
            assert canonical == [] and 'content="noindex"' in html
        else:
            (own[page],) = canonical
    assert set(own.values()) == set(found) and len(set(own.values())) == len(own)
    assert own["index.html"] == "https://dalust.github.io/LexScope/"
    assert own["en/index.html"] == "https://dalust.github.io/LexScope/en/"
    for page, address in own.items():
        key = page.partition("dossier/")[2].removesuffix(".html")
        assert found[address] == (dataset.records[key]["last_changed"] if key else None)


def test_tijdlijn_vat_alleen_gelijke_gewone_stappen_samen():
    def step(kind, day, status=FIXED, **changes):
        event = {"kind": kind, "label": kind, "date": day, "date_status": status, "source": "a"}
        return event | changes

    days = ("2026-01-01", "2026-01-02", "2026-01-03", "2026-01-04")
    first, second, third, fourth = days

    def sizes(*events):
        found = figures.grouped(list(events), TODAY)
        assert [event for group in found for event in group] == list(events)
        return [len(group) for group in found]

    assert sizes(*(step("x", day) for day in days)) == [4]
    assert sizes(step("x", first), step("x", second)) == [1, 1]
    # Iets anders ertussen, of een andere bron, begint een nieuwe groep.
    assert sizes(*(step("x", first) for _ in range(3)), step("y", second), step("x", third)) == [
        *(3, 1, 1)
    ]
    assert sizes(*(step("x", first) for _ in range(3)), step("x", third, source="b")) == [3, 1]
    # Dezelfde naam met een andere code is voor de lezer dezelfde stap.
    assert sizes(*(step(kind, first, label="Beraad") for kind in "xyz")) == [3]
    # Een mijlpaal, een verwachte, komende of onbekende datum staat altijd los.
    for kind in figures.MILESTONES:
        assert sizes(*(step(kind, day) for day in days)) == [1] * 4
    assert sizes(*(step("x", fourth, EXPECTED) for _ in range(3))) == [1] * 3
    assert sizes(*(step("x", "2027-01-01") for _ in range(3))) == [1] * 3
    assert sizes(*(step("x", None, "onbekend") for _ in range(3))) == [1] * 3


def test_samengevatte_stappen_staan_met_datum_en_bron_op_de_pagina(tmp_path, dataset):
    record = dataset.records["eu-2025-0001-cod"]
    source = {"source": "eu-cellar", "discovered": "2026-01-01"}
    record["events"] = [
        {
            "kind": "DELIB_WP_byCONSIL",
            "label": "Beraadslagingen in een werkgroep van de Raad",
            "date": f"2026-02-0{number}",
            "date_status": FIXED,
            "url": f"https://eur-lex.europa.eu/{number}",
            "note": f"Notitie {number}",
            **source,
        }
        for number in range(1, 6)
    ]
    build(dataset, tmp_path / "site", languages=(DUTCH,))
    html = (tmp_path / "site/dossier/eu-2025-0001-cod.html").read_text()
    timeline = html.partition('<h2 id="tijdlijn">')[2].partition("</section>")[0]
    assert timeline.count("<h3>") == 1 and "5× " in timeline
    inside = timeline.partition("<details")[2].partition("</details>")[0]
    for number in range(1, 6):
        assert f'<time datetime="2026-02-0{number}">{number} februari 2026</time>' in inside
        assert f'href="https://eur-lex.europa.eu/{number}"' in inside
        assert f"Notitie {number}" in inside
    # Boven de groep staan de eerste en de laatste datum.
    above = re.findall(r'datetime="([^"]*)"', timeline.partition("<details")[0])
    assert above == ["2026-02-01", "2026-02-05"]


def test_index_heeft_de_datums_waarop_een_lijst_te_sorteren_is():
    def dates(*events):
        item = record(events=[("ingediend", "2024-03-01", FIXED), *events])
        item |= {"language": "nl"}
        (row,) = search.index([item], TODAY, lambda _: "", {item["id"]: []})
        return row["eerst"], row["laatst"], row.get("volgend"), row.get("verwacht")

    start = "2024-03-01"
    assert dates() == (start, start, None, None)
    assert dates(("in-werking", "2027-01-01", FIXED), ("toepassing", "2028-01-01", EXPECTED)) == (
        *(start, start, "2027-01-01", None),
    )
    assert dates(("in-werking", "2027-01-01", EXPECTED)) == (start, start, "2027-01-01", 1)
    # Is iets op die dag wel vastgesteld, dan staat de datum vast.
    both = [("in-werking", "2027-01-01", EXPECTED), ("toepassing", "2027-01-01", FIXED)]
    assert dates(*both) == (start, start, "2027-01-01", None)
    assert dates(("in-werking", None, "onbekend")) == (start, start, None, None)


def test_elke_recente_datum_van_een_dossier_staat_op_de_pagina(tmp_path, dataset):
    today = datetime.fromisoformat(dataset.meta["generated"]).date()
    record = dataset.records["nl-36777"]
    first, *_ = record["events"]
    dates = [(today - timedelta(days=days)).isoformat() for days in (1, 2, 3)]
    record["events"] = [{**first, "date": date, "date_status": FIXED} for date in dates]
    build(dataset, tmp_path / "site", languages=(DUTCH,))
    for name in ("index", "nieuw"):
        html = (tmp_path / f"site/{name}.html").read_text()
        (item,) = [
            part
            for part in re.findall(r"<li>(.*?)</li>", html, re.S)
            if 'href="dossier/nl-36777.html"' in part and dates[0] in part and "<h3>" in part
        ][:1]
        assert re.findall(r'datetime="([^"]*)"', item) == dates, name


def test_een_fout_melden_kan_vanaf_elk_dossier_met_het_juiste_nummer(tmp_path, dataset):
    form = (HERE.parents[2] / ".github/ISSUE_TEMPLATE/fout-melden.yml").read_text("utf-8")
    address, _, query = REPORT_URL.partition("?")
    assert address == "https://github.com/DaLuSt/LexScope/issues/new"
    assert query == "template=fout-melden.yml" and "    id: dossier\n" in form
    build(dataset, tmp_path / "site")
    for folder in ("", "en/"):
        site = tmp_path / "site" / folder
        assert f'href="{escape(REPORT_URL)}"' in (site / "over.html").read_text()
        for key in dataset.records:
            html = (site / f"dossier/{key}.html").read_text()
            assert f'href="{escape(f"{REPORT_URL}&dossier={key}")}"' in html
