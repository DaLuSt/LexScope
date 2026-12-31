"""De Engelse website naast de Nederlandse: dezelfde pagina's, dossiers en cijfers."""

import json
import re
from html import unescape
from html.parser import HTMLParser

import pytest

from lexscope.normalize.texts import UNOFFICIAL_TITLE
from lexscope.site import english, search, sectors
from lexscope.site.address import SITE_URL
from lexscope.site.build import DUTCH, ENGLISH, _thousands, build, environment
from lexscope.store import files
from tests.test_update import run

VOID = {"br", "hr", "img", "input", "link", "meta", "rect"}
SAME = (
    *("id", "herkomst", "type", "fase", "eerst", "volgend", "verwacht", "inwerking"),
    *("lijst", "laatst", "sector"),
)


class Reader(HTMLParser):
    """Elk stuk tekst in `main`, met de taal waarin een schermlezer het voorleest."""

    def __init__(self, html):
        super().__init__()
        self.open, self.found = [("", "")], []
        self.feed(html)

    def handle_starttag(self, tag, attributes):
        if tag not in VOID:
            self.open.append((tag, dict(attributes).get("lang", self.open[-1][1])))

    def handle_startendtag(self, tag, attributes):
        pass

    def handle_endtag(self, tag):
        while self.open.pop()[0] != tag:
            pass

    def handle_data(self, data):
        if "main" in {tag for tag, _ in self.open} and data.strip():
            self.found.append((" ".join(data.split()), self.open[-1][1]))


def relation(kind, target, note):
    source = "bwb" if target.startswith("BWB") else "eu-cellar"
    url = f"https://wetten.overheid.nl/{target}"
    return {"kind": kind, "target": target, "source": source, "url": url, "note": note}


@pytest.fixture
def dataset(tmp_path, raw):
    """De proefgegevens, met op veel plekken een tekst waarvan de bron geen Engels geeft."""
    run(tmp_path / "data", raw)
    found = files.read(tmp_path / "data")
    decree, other = found.records["nl-stb-2026-1"], found.records["nl-stb-2026-2"]
    decree["subjects"] = ["Verkeer | Weg"]
    decree["quality_notes"] = ["Een onbekende melding van 2026-12-01."]
    other.update(quality="tegenstrijdig", quality_notes=["Een onbekend verschil"])
    decree["status"]["uncertainty"] = "Een onbekende toelichting."
    decree["events"][0] |= {"label": "Onbekende stap", "note": "Een onbekende opmerking"}
    decree["documents"][0]["kind"] = "Onbekend soort stuk"
    decree["relations"] = [
        relation("wijzigt", "BWBR0002471", "Loonbelasting (redactionele titel)"),
        relation("vervalt-van-rechtswege", "BWBR0000056", "Regeling heffing"),
        relation("grondslag", "BWBR0000101", "Uitvoeringswet"),
        relation("genoemd-kamerstuk", "99999", "Een onbekende verwijzing"),
    ]
    other["relations"] = [relation("wijzigt", "BWBR0002471", "Loonbelasting (redactionele titel)")]
    directive = found.records["eu-2025-0001-cod"]
    directive.update(kind="richtlijn", subjects=["Vervoer"], eurovoc=["4654"])
    directive["identifiers"]["celex"] = ["32025L0001"]
    note = "Staatsblad, 449, 2025-12-23"
    directive["relations"] = [
        relation("nederlandse-omzetting", "72025L0001NLD_1", note),
        relation("wijzigt", "32019L0944", ""),
    ]
    amending = found.records["eu-2025-0002-cod"]
    amending["relations"] = [relation("wijzigt", "32019L0944", "")]
    start = {"kind": "in-werking", "date_status": "vastgesteld"}
    amending["events"] += [
        amending["events"][0]
        | start
        | {"id": day, "date": day, "label": f"Onbekend begin {day[-1]}"}
        for day in ("2026-12-01", "2026-12-02")
    ]
    cellar = found.raw["eu-cellar"]
    for number, item in (cellar["proposals"] | cellar["acts"]).items():
        item["titles"]["ENG"] = f"Regulation {number}"
    error = {"time": "2026-12-01T05:00:00+00:00", "message": "Onverwacht veld"}
    found.sources["bwb"]["last_error"] = error
    found.meta["replaced"] = {"nl-stb-2026-99": "nl-36932"}
    return found


@pytest.fixture
def site(tmp_path, dataset):
    build(dataset, tmp_path / "site")
    return tmp_path / "site"


def pages(folder):
    return {path.relative_to(folder).as_posix(): path for path in folder.rglob("*.html")}


def dutch_pages(site):
    return {name: path for name, path in pages(site).items() if not name.startswith("en/")}


def in_both(site, name):
    """Hetzelfde JSON-bestand in het Nederlands en in het Engels."""
    return [json.loads((site / folder / name).read_text()) for folder in ("", "en")]


def test_elke_pagina_bestaat_in_beide_talen_en_verwijst_ernaar(site):
    found = {"nl": dutch_pages(site), "en": pages(site / "en")}
    assert found["en"].keys() == found["nl"].keys() - {"404.html"}
    assert "dossier/nl-stb-2026-99.html" in found["en"]
    for name in found["en"]:
        address = name.removesuffix("index.html")  # Het dashboard heeft het korte adres.
        addresses = {"nl": f"{SITE_URL}{address}", "en": f"{SITE_URL}en/{address}"}
        addresses["x-default"] = addresses["nl"]
        for code, other in (("nl", "en"), ("en", "nl")):
            path = found[code][name]
            html = path.read_text()
            assert f'<html lang="{code}">' in html
            links = re.findall(r'<link rel="alternate" hreflang="(.+?)" href="(.+?)">', html)
            assert dict(links) == addresses
            choice = r'<a id="taal" href="(.+?)" lang="(.+?)" hreflang="(.+?)">'
            link, *languages = re.search(choice, html).groups()
            assert languages == [other, other]
            assert (path.parent / link).resolve() == found[other][name].resolve()


def test_nederlandse_pagina_verandert_niet_door_de_engelse(tmp_path, dataset, site):
    """Alleen de taalkeuze en de adressen voor zoekmachines komen erbij, en Engels op de 404."""
    build(dataset, tmp_path / "alleen", (DUTCH,))
    extra = re.compile(
        r'<link rel="alternate" hreflang=.*\n|<a id="taal".*\n|<div lang="en">(?s:.*?)</div>\n'
    )
    english = re.compile(rf"<url><loc>{re.escape(SITE_URL)}en/.*\n")
    alone = {
        path.relative_to(tmp_path / "alleen"): path for path in (tmp_path / "alleen").rglob("*")
    }
    for name, path in alone.items():
        if path.is_file():
            content = (site / name).read_bytes()
            if path.suffix == ".html":
                content = extra.sub("", content.decode()).encode()
            if path.name == "sitemap.xml":  # Noemt daarna ook de Engelse pagina's.
                content = english.sub("", content.decode()).encode()
            assert content == path.read_bytes(), name
    added = {path.relative_to(site) for path in site.rglob("*")} - alone.keys()
    assert {path.parts[0] for path in added} == {"en"}


def test_dezelfde_filters_geven_dezelfde_dossiers(site):
    dutch, translated = in_both(site, "zoekindex.json")
    assert [[row.get(key) for key in SAME] for row in dutch] == [
        [row.get(key) for key in SAME] for row in translated
    ]
    texts = in_both(site, "zoektekst.json")
    numbers = [{name: found for name, (found, _) in text.items()} for text in texts]
    assert numbers[0] == numbers[1] and numbers[0].keys() == {row["id"] for row in dutch}
    assert any(row.get("sector") for row in dutch)
    dates = [
        {(day, data["dossiers"][item], sure) for day, item, _, sure in data["gebeurtenissen"]}
        for data in in_both(site, "tijdlijn.json")
    ]
    assert dates[0] == dates[1]
    for name in ("dossiers.html", "tijdlijn.html", "mijn.html"):
        values = [
            re.findall(
                r'<(?:option|input)[^>]* value="([^"]*)"', (site / folder / name).read_text()
            )
            for folder in ("", "en")
        ]
        assert values[0] == values[1] and values[0]


def test_titel_is_engels_als_de_bron_die_heeft_en_anders_nederlands(site):
    rows = {row["id"]: row for row in in_both(site, "zoekindex.json")[1]}
    proposal, bill = rows["eu-2025-0002-cod"], rows["nl-36932"]
    assert proposal["titel"] == "Regulation 52025PC0002" and "taal" not in proposal
    assert bill["taal"] == "nl"
    note = english.translate("Titels en namen uit Nederlandse bronnen staan in het Nederlands.")
    html = (site / "en/dossier/nl-36932.html").read_text()
    assert '<h1 class="long" lang="nl">' in html and note in html
    for name in ("eu-2025-0001-cod", "eu-2025-0002-cod"):
        html = (site / f"en/dossier/{name}.html").read_text()
        assert '<h1 class="long">' in html
        assert note not in html
    assert not [name for name, path in dutch_pages(site).items() if note in path.read_text()]


def test_ontbrekende_nederlandse_titel_staat_alleen_op_de_nederlandse_site(site, dataset):
    dataset.records["eu-2025-0002-cod"].update(title="Proposal for a Regulation", language="en")
    build(dataset, site)
    text = "De bron heeft geen Nederlandse titel."
    told = {
        name
        for name, path in pages(site).items()
        if text in path.read_text() or english.translate(text) in path.read_text()
    }
    assert told == {"dossier/eu-2025-0002-cod.html"}


def test_nederlandse_tekst_op_een_engelse_pagina_heet_zo(site, dataset):
    """Alles wat `localize` in het Nederlands laat, staat in een element met `lang="nl"`."""
    shown, dutch = english.localize(dataset)
    records = shown.records.values()
    dutch |= {item["title"] for item in records if item["language"] == "nl"}
    dutch = {" ".join(text.replace(" | ", ": ").split()) for text in dutch}
    # Een regelingpagina schrijft de naam van een stap ook met een kleine letter.
    dutch |= {text.lower() for text in dutch}
    marked = set()
    for name, path in pages(site / "en").items():
        for text, language in Reader(path.read_text()).found:
            if text in dutch:
                assert language == "nl", (name, text)
                marked.add(text)
    assert {
        *("Onbekende stap", "Een onbekende opmerking", "Een onbekende toelichting."),
        *("Verkeer: Weg", "Onbekend soort stuk", "Regeling heffing", "Uitvoeringswet"),
        *("Onverwacht veld", "Een onbekend verschil", "Een onbekende verwijzing"),
        *("onbekend begin 1", "Onbekend begin 2"),
    } <= marked
    html = (site / "en/dossier/nl-stb-2026-1.html").read_text()
    assert '<span lang="nl">Een onbekende melding van 1 December 2026.</span>' in html
    html = (site / "en/dossier/eu-2025-0001-cod.html").read_text()
    assert '<span lang="nl">Staatsblad, 449, 23 December 2025</span>' in html
    html = (site / "en/regeling/32019L0944.html").read_text()
    assert '<span lang="nl">Onbekend begin 2</span>' in html


def test_redactionele_titel_heet_in_het_engels_ook_zo(site):
    mark = english.translate(UNOFFICIAL_TITLE).removeprefix("{title}")
    html = (site / "en/dossier/nl-stb-2026-1.html").read_text()
    assert f'<span lang="nl">Loonbelasting</span>{mark}</a>' in html
    html = (site / "en/regeling/BWBR0002471.html").read_text()
    assert f'<title lang="nl">Loonbelasting{mark} – LexScope</title>' in html
    assert f'<h1 class="long"><span lang="nl">Loonbelasting</span>{mark}</h1>' in html


def test_sector_volgt_ook_in_het_engels_uit_de_nederlandse_tabel(site, dataset):
    dataset.raw["eu-cellar"]["labels_en"] = {"eurovoc/4654": "motor vehicle"}
    build(dataset, site)
    text = " ".join(unescape((site / "en/dossier/eu-2025-0001-cod.html").read_text()).split())
    assert "the EuroVoc keyword “motor vehicle”" in text
    listed = (site / "en/sectoren.html").read_text()
    assert "<li>motor vehicle" in listed and '<li><span lang="nl">Verkeer: Weg</span>' in listed


def test_documenten_tonen_in_beide_talen_even_vaak_een_titel(site):
    for name, path in pages(site / "en/dossier").items():
        lists = [
            part.read_text().rpartition('class="documents"')[2]
            for part in (path, site / "dossier" / name)
        ]
        counts = [(html.count("<li>"), html.count('<p class="note"')) for html in lists]
        assert counts[0] == counts[1], name


def test_exports_staan_er_een_keer(site):
    assert not (site / "en/export").exists()
    for name in ("rss.xml", "zoekindex.json", "static/teksten-gedeeld.js"):
        assert (site / "en" / name).read_bytes() != (site / name).read_bytes()
    links = re.findall(r'href="([^"]*(?:export|rss)[^"]*)"', (site / "en/over.html").read_text())
    assert set(links) == {"../export/dossiers.csv", "../export/dossiers.json", "rss.xml"}


def test_foutpagina_helpt_ook_een_engelse_bezoeker(site):
    html = (site / "404.html").read_text()
    part = html.split('<div lang="en">')[1].split("</div>")[0]
    assert english.translate("Pagina niet gevonden") in part
    assert re.findall(r'href="([^"]+)"', part) == [
        "/LexScope/en/dossiers.html",
        "/LexScope/en/index.html",
    ]
    assert 'id="taal"' not in html and "hreflang" not in html


def test_getallen_volgen_de_taal():
    assert [_thousands(1312, language) for language in (DUTCH, ENGLISH)] == ["1.312", "1,312"]
    assert environment(ENGLISH).from_string("{{ 1312|duizendtallen }}").render() == "1,312"


def test_tijdlijn_zegt_welke_naam_nederlands_is():
    event = {"date": "2026-01-01", "date_status": "verwacht", "kind": "stap", "label": "Zitting"}
    record = {"id": "nl-1", "kind": "wet", "events": [event, event | {"label": "Debate"}]}
    assert search.timeline([record], frozenset({"Zitting"}))["nederlands"] == [0]
    assert "nederlands" not in search.timeline([record])


def english_name(dataset, table, code, dutch, name):
    dataset.raw["eu-cellar"]["labels"][f"{table}/{code}"] = dutch
    dataset.raw["eu-cellar"].setdefault("labels_en", {})[f"{table}/{code}"] = name


def test_onderwerp_met_een_engelse_naam_houdt_zijn_sector(site, dataset):
    """De sectortabel kent alleen de Nederlandse onderwerpen."""
    dataset.records["eu-2025-0001-cod"]["eurovoc"] = []
    english_name(dataset, "subject-matter", "TRAN", "Vervoer", "Transport")
    build(dataset, site)
    for rows in in_both(site, "zoekindex.json"):
        assert {row["id"]: row for row in rows}["eu-2025-0001-cod"]["sector"] == ["mobiliteit"]
    html = unescape((site / "en/dossier/eu-2025-0001-cod.html").read_text())
    assert "the subject “Transport”" in html


def test_onderwerpen_met_dezelfde_engelse_naam_staan_er_een_keer(site, dataset):
    record = dataset.records["eu-2025-0001-cod"]
    record.update(eurovoc=[], subjects=["Afval", "Afvalstoffen"])
    for code, name in enumerate(record["subjects"]):
        english_name(dataset, "subject-matter", code, name, "Waste")
    build(dataset, site)
    texts = [
        unescape((site / folder / "dossier/eu-2025-0001-cod.html").read_text())
        for folder in ("", "en")
    ]
    assert "“Afval”" in texts[0] and "“Afvalstoffen”" in texts[0]
    assert texts[1].count("the subject “Waste”") == 1


def test_vijandige_tekst_uit_een_bron_wordt_nergens_opmaak(site, dataset):
    """`Markup` slaat de automatische bescherming van een sjabloon over."""
    bad = "<script>kwaad</script>"
    english_name(dataset, "subject-matter", "TRAN", "Vervoer", bad + "en")
    english_name(dataset, "subject-matter", "AFV", "Afval", bad + "ook")
    for record in dataset.records.values():
        record["title"] = record["status"]["uncertainty"] = bad
        record["subjects"] = [*record["subjects"], bad, "Afval"]
        record["responsible"], record["institutions"] = [bad], [bad + "2"]
        record["quality_notes"] = [bad]
        for item in record["events"]:
            item.update(label=bad, note=bad)
        for item in record["documents"]:
            item.update(title=bad, kind=bad)
        for item in record["relations"]:
            item["note"] = bad
    dataset.sources["bwb"]["last_error"]["message"] = bad
    build(dataset, site)
    found = [path.read_text() for path in pages(site).values()]
    assert not [html for html in found if "<script>kwaad" in html]
    assert not [html for html in found if "&amp;lt;script" in html]
    html = (site / "en/dossier/eu-2025-0001-cod.html").read_text()
    assert "the subject “&lt;script&gt;kwaad&lt;/script&gt;en”" in html
    assert '<span lang="nl">&lt;script&gt;kwaad' in html


def test_elke_stap_en_elk_document_in_het_nederlands_heet_zo(site, dataset):
    """Ook op het dashboard, bovenin een dossier en bij een titel die uitklapt."""
    long = "Een lang opschrift " + "met veel woorden " * 12
    for record in dataset.records.values():
        if record["origin"] == "nl":
            for event in record["events"]:
                event["label"] = "Onbekende stap"
                event["date"] = dataset.meta["generated"][:10]  # Dan staat hij op het dashboard.
            for document in record["documents"]:
                document["title"] = long
    build(dataset, site)
    seen = {"Onbekende stap": set(), "Een lang opschrift": set()}
    for name, path in pages(site / "en").items():
        for text, language in Reader(path.read_text()).found:
            for part, where in seen.items():
                if part in text:
                    assert language == "nl", (name, text)
                    where.add(name)
    assert {"index.html", "nieuw.html", "dossier/nl-36932.html"} <= seen["Onbekende stap"]
    assert "dossier/nl-36932.html" in seen["Een lang opschrift"]


def test_paginas_met_nederlandse_titels_leggen_dat_uit(site, dataset):
    note = english.translate("Titels en namen uit Nederlandse bronnen staan in het Nederlands.")
    lists = ("index", "nieuw", "tijdlijn", "dossiers", "alle-dossiers", "mijn", "voorhang")
    for name in lists:
        assert note in (site / f"en/{name}.html").read_text(), name
    # Zonder Engelse titel komt de Nederlandse uit EUR-Lex. Dat is geen Nederlandse bron.
    for item in dataset.raw["eu-cellar"]["proposals"].values():
        item["titles"].pop("ENG", None)
    build(dataset, site)
    html = (site / "en/dossier/eu-2025-0002-cod.html").read_text()
    assert '<h1 class="long" lang="nl">' in html and note not in html


def test_titel_van_het_tabblad_noemt_zijn_taal(site):
    for name, language in (("dossier/nl-36932", "nl"), ("regeling/BWBR0002471", "nl")):
        assert f'<title lang="{language}">' in (site / f"en/{name}.html").read_text()
        assert "<title>" in (site / f"{name}.html").read_text()
    assert "<title>" in (site / "en/dossier/eu-2025-0002-cod.html").read_text()


def test_grote_aantallen_krijgen_het_teken_van_de_taal(site, dataset, monkeypatch):
    monkeypatch.setattr("lexscope.site.build._thousands", lambda value, language: f"~{value}")
    budget = dataset.records["nl-stb-2026-2"]
    budget["kind"] = "begrotingswet"
    build(dataset, site)
    for name in ("alle-dossiers", "nieuw", "voorhang", "uitvoeringsregels", "index"):
        text = " ".join(text for text, _ in Reader((site / f"en/{name}.html").read_text()).found)
        assert "~" in text, name
    assert "Budget Acts: ~1" in (site / "en/alle-dossiers.html").read_text()
    assert 'Developments, <span class="amount all">~' in (site / "en/nieuw.html").read_text()


def test_onderwerpen_staan_op_alfabet_van_de_getoonde_taal():
    table = sectors.load()
    records = [
        {"origin": "eu", "subjects": ["Aap", "Beer"], "eurovoc": []},
    ]
    names = {"Aap": "Monkey", "Beer": "Bear"}
    assert sectors.overview(records, table)["unmatched"]["eu"] == ["Aap", "Beer"]
    shown = sectors.overview(records, table, names.get)["unmatched"]["eu"]
    assert shown == ["Beer", "Aap"]


def test_engelse_paginas_leggen_uit_wat_nederlands_is(site, dataset):
    places = {
        "De downloads zijn in het Nederlands.": {"dossiers.html", "over.html"},
        "EU-titels doorzoek je in het Engels, Nederlandse titels in het Nederlands.": {
            "dossiers.html",
            "index.html",
        },
        "Foutmeldingen zijn in het Nederlands.": {"bronnen.html"},
    }

    def told(folder, text):
        return {name for name, path in pages(folder).items() if text in path.read_text()}

    for text, names in places.items():
        assert told(site / "en", english.translate(text)) == names
        assert not told(site, text)
    for source in dataset.sources.values():
        source["last_error"] = None
    build(dataset, site)
    assert not told(site / "en", english.translate("Foutmeldingen zijn in het Nederlands."))
