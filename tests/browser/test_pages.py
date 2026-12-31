"""De website in een echte browser. Draai met: pytest -m browser

Een andere browser: BROWSER=firefox pytest -m browser, of webkit.

Een lokale webserver biedt de site aan onder /LexScope/, net als GitHub Pages.
"""

import csv
import gzip
import hashlib
import io
import json
import os
import re
import shutil
import threading
from datetime import date, timedelta
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote

import pytest

from lexscope.site import figures, size
from lexscope.site.build import HERE, build, compact_style, dutch_date, list_title
from lexscope.store import files
from lexscope.validate import schema
from tests.test_older import OLD, add_older
from tests.test_texts import PSEUDO, data_of, forgotten
from tests.test_update import run

pytest.importorskip("playwright", reason="installeer .[browser]")
from axe_playwright_python.sync_playwright import Axe  # noqa: E402
from playwright.sync_api import expect, sync_playwright  # noqa: E402

pytestmark = pytest.mark.browser
PAGES = (
    "index.html",
    "nieuw.html",
    "tijdlijn.html",
    "tijdlijn.html?periode=alles",
    "tijdlijn.html?periode=2027-01",
    "dossiers.html",
    "dossiers.html?q=bestaat-niet",
    "dossiers.html?sector=automotive",
    "mijn.html",
    "alle-dossiers.html",
    "omzetting.html",
    "voorhang.html",
    "uitvoeringsregels.html",
    "sectoren.html",
    "bronnen.html",
    "over.html",
    "404.html",
    "dossier/nl-36777.html",
    "dossier/nl-stb-2026-1.html",
    "dossier/nl-stb-2026-2.html",
    "dossier/eu-2025-0001-cod.html",
    "dossier/eu-2025-0002-cod.html",
    "regeling/BWBR0000001.html",
    "regeling/BWBR0000100.html",
)
# Een Engelse pagina heeft dezelfde opmaak met andere tekst: langere woorden en titels in twee
# talen. De tests hieronder kiezen de pagina's waar dat iets kan uitmaken.
ENGLISH_PAGES = tuple(
    f"en/{name}"
    for name in PAGES
    if name != "404.html" and "periode" not in name and "stb-2026-2" not in name
)
# Alleen de grafiek mag schuiven. Verborgen tekst is voor schermlezers.
SKIP = "svg, select, .columns-chart, .visually-hidden, .skip"
# Firefox kort de tekst in een bestandsveld zelf in, maar telt de volle breedte mee in scrollWidth.
FILE_FIELD = 'item.type === "file" && CSS.supports("-moz-appearance", "none")'
OVERFLOWING = f"""() => [...document.body.querySelectorAll("*")]
  .filter((item) => item.clientWidth && !item.closest("{SKIP}"))
  .filter((item) => !/auto|scroll/.test(getComputedStyle(item).overflowX))
  .filter((item) => item.scrollWidth > item.clientWidth + 1 && !({FILE_FIELD}))
  .map((item) => item.tagName + "." + item.className + " " + item.textContent.slice(0, 60))"""
# De eisen van WCAG 1.4.12 en 1.4.4. Met 320 pixels breed is 1280 pixels op 400% ook gedekt.
READING = {
    "tekstafstand": (
        320,
        "* { line-height: 1.5 !important; letter-spacing: 0.12em !important;"
        " word-spacing: 0.16em !important } p { margin-bottom: 2em !important }",
    ),
    "tekst 200%": (375, "html { font-size: 200% }"),
    # Niet elke computer heeft hetzelfde lettertype. Dit is breder dan de meeste.
    "tekst 200% breed": (
        375,
        "html { font-size: 200% } * { font-family: 'DejaVu Sans', Verdana !important }",
    ),
}
SCRIPTED = ("dossiers", "tijdlijn", "mijn")  # Hier zet een script de inhoud neer.
HOSTILE = '<img src="x" onerror="alert(1)"><b>vet</b>'
# Hoeveel kB een bezoeker hoogstens ophaalt voordat een pagina klaar is, gecomprimeerd zoals
# GitHub Pages doet. Dit is de enige plek met deze grenzen. Ze gelden voor de proefgegevens en
# bewaken dus de code en opmaak; hoe de echte gegevens groeien, ziet deze test niet.
BUDGET = {
    "index.html": 10,
    "dossiers.html": 16,
    "dossiers.html?q=wet": 16,
    "tijdlijn.html": 17,
    "mijn.html": 18,
    "omzetting.html": 8,
    "dossier/nl-36777.html": 9,
}
SIZES = {"mobiel": (320, 700), "desktop": (1280, 900)}
# Alleen Firefox meldt dat het pictogram van het tabblad is opgehaald. De meting telt het niet mee.
ICON = {"static/icoon.svg", "en/static/icoon.svg"}
# Firefox waarschuwt zo als een test verdergaat terwijl een pagina nog laadt.
TOO_EARLY = "Layout was forced before the page was fully loaded"


class Server(SimpleHTTPRequestHandler):
    """Geeft bij een onbekend adres 404.html, net als GitHub Pages.

    Ook de bewaartijd is die van GitHub Pages, behalve bij de pagina's zelf. Zo krijgt een test een
    nieuwe pagina naast oude bestanden.
    """

    def send_head(self):
        # Python vergelijkt hele seconden en ziet een pagina uit dezelfde seconde als ongewijzigd.
        del self.headers["If-Modified-Since"]
        return super().send_head()

    def end_headers(self):
        kept = re.search(r"[.](json|js|css)\b", self.path)
        self.send_header("Cache-Control", "max-age=600" if kept else "no-cache")
        super().end_headers()

    def send_error(self, code, message=None, explain=None):
        if code != 404:
            return super().send_error(code, message, explain)
        body = (Path(self.directory) / "LexScope/404.html").read_bytes()
        self.send_response(404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as playwright:
        browser = getattr(playwright, os.environ.get("BROWSER", "chromium")).launch()
        yield browser
        browser.close()


@pytest.fixture
def dataset(tmp_path, raw):
    """De proefgegevens, met een verwachte datum, een tegenspraak en een Engelse titel."""
    run(tmp_path / "data", raw)
    dataset = files.read(tmp_path / "data")
    bill = dataset.records["nl-36777"]
    debate = {**bill["events"][0], "kind": "tk-vergadering", "label": "Plenair debat"}
    bill["alternative_titles"].append("Regels voor bbb’s")
    bill["events"] += [
        {**debate, "date": "2027-01-20", "date_status": "verwacht"},
        {**debate, "date": None, "date_status": "onbekend"},
    ]
    proposal = dataset.records["eu-2025-0002-cod"]
    proposal["identifiers"]["com"] = ["COM(2025) 2"]
    proposal.update(
        title="Proposal for a Regulation",
        language="en",
        quality="tegenstrijdig",
        quality_notes=[f"De bron noemt twee procedures: {'2025/0002/COD+' * 6}."],
    )
    directive = dataset.records["eu-2025-0001-cod"]
    directive.update(kind="richtlijn", transposition_deadlines=["2026-01-01", "2028-01-01"])
    directive["identifiers"]["celex"] = ["32025L0001"]
    source = {"source": "eu-cellar", "url": "https://eur-lex.europa.eu/"}
    directive["relations"] = [
        {
            "kind": "nederlandse-omzetting",
            "target": f"72025L0001NLD_20260000{number}",
            "note": "Staatsblad, 449, 2025-12-23",
            **source,
        }
        for number in range(2)
    ]
    letter = {"article": "Artikel 1 (lichte voorhang)", "date": "2026-01-01"}
    letter["url"] = "https://www.tweedekamer.nl/kamerstukken/detail?id=2026D1&did=2026D1"
    dataset.voorhang["items"] = [
        {**letter, "id": "2026Z00001", "subject": HOSTILE, "end_date": "2027-02-01"},
        {**letter, "id": "2026Z00002", "subject": "Kwaliteitsregeling" * 6, "end_date": None},
        {**letter, "id": "2026Z00003", "subject": "Ontwerpbesluit", "end_date": "2026-02-01"},
    ]
    (rule,) = dataset.eu_rules["items"]
    dates = [{"date": f"20{n}-01-01", "kind": "application", "partly": True} for n in range(27, 33)]
    dataset.eu_rules["items"] = [
        {**rule, "titles": {"nl": HOSTILE}, "dates": dates},
        {**rule, "id": "32026R0901", "titles": {"en": "Kwaliteitsregeling" * 6}},
        {**rule, "id": "32026R0902", "dates": dates[1:]},
    ]
    dataset.records["nl-stb-2026-2"]["title"] = HOSTILE
    dataset.records["nl-stb-2026-2"]["alternative_titles"] = []
    add_amendments(dataset.records)
    dataset.records["nl-stb-2026-1"]["subjects"] = ["Verkeer | Weg", f"Recht | {HOSTILE}"]
    dataset.records["nl-stb-2026-2"]["subjects"] = ["Verkeer | Spoor", "Bestuur | Gemeenten"]
    directive.update(subjects=["Vervoer", "Interne markt - Beginselen"], eurovoc=["4654"])
    assert not [error for record in dataset.records.values() for error in schema.errors(record)]
    return dataset


def add_amendments(records):
    """55 relaties bij een besluit, en een EU-handeling die een ander dossier wijzigt."""

    def amends(target, title, kind="wijzigt", source="bwb", host="wetten.overheid.nl"):
        url = f"https://{host}/{target}"
        return {"kind": kind, "target": target, "source": source, "url": url, "note": title}

    decree, law = records["nl-stb-2026-1"], records["nl-stb-2026-2"]
    law["identifiers"]["bwb"] = ["BWBR0000100"]
    decree["kind"] = "amvb"
    decree["relations"] = [
        amends("BWBR0000100", HOSTILE, kind="grondslag"),
        amends("BWBR0000101", "Uitvoeringswet" * 6, kind="grondslag"),
        amends("BWBR0000100", HOSTILE),
        amends("BWBR0000002", "Arbeidsomstandighedenbesluit" * 4 + " (redactionele titel)"),
        *(amends(f"BWBR{number:07}", f"BWBR{number:07}") for number in range(3, 55)),
        amends("BWBR0000055", "Besluit tarieven", kind="trekt-in"),
        amends("BWBR0000056", HOSTILE, kind="vervalt-van-rechtswege") | {"date": "2027-01-01"},
    ]
    records["nl-stb-2026-3"]["relations"].append(amends("BWBR0000100", HOSTILE))
    title = "Richtlijn van het Europees Parlement en de Raad betreffende " + "de markt " * 25
    records["eu-2025-0002-cod"]["relations"] = [
        amends("32025L0001", title.strip(), source="eu-cellar", host="eur-lex.europa.eu")
    ]


@pytest.fixture
def site(tmp_path, dataset):
    build(dataset, tmp_path / "www/LexScope")
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Server, directory=tmp_path / "www"))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/LexScope"
    server.shutdown()
    server.server_close()


@pytest.fixture
def open_page(browser, site):
    errors, contexts = [], []

    def open_page(name="index.html", size="desktop", scheme="light", **options):
        width, height = SIZES[size]
        context = browser.new_context(
            viewport={"width": width, "height": height}, color_scheme=scheme, **options
        )
        contexts.append(context)
        page = context.new_page()
        page.on(
            "console",
            lambda message: TOO_EARLY in message.text or errors.append(message.text),
        )
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{site}/{name}")
        if name.removeprefix("en/").startswith(SCRIPTED) and options.get(
            "java_script_enabled", True
        ):
            expect(page.locator("#aantal")).not_to_be_empty()
        return page

    yield open_page
    for context in contexts:
        context.close()
    assert errors == []


def open_filters(page):
    page.locator(".filters summary").click()


def folded_and_open(page):
    """Geeft de beurt een keer zoals de pagina is, en nog eens met ingeklapte filters open."""
    yield
    if page.locator(".filters > details:not([open])").count():
        open_filters(page)
        yield
        open_filters(page)  # Klapt ze weer in.


def check_page(page):
    """Geen toegankelijkheidsfouten en geen horizontaal schuiven."""
    for _ in folded_and_open(page):
        check_state(page)


def check_state(page):
    tags = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]
    # Zonder preload haalt axe zelf geen stylesheets op; dat blokkeert ons beveiligingsbeleid.
    results = Axe().run(page, options={"runOnly": tags, "preload": False})
    assert results.violations_count == 0, results.generate_report()
    check_fit(page)


def check_fit(page):
    """Niets steekt buiten zijn vak, ook niet als het vak de rest afknipt en de pagina past."""
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert page.evaluate(OVERFLOWING) == []


def plain(url, site):
    """Het bestand achter een adres, zonder het kenmerk van de inhoud."""
    return url.removeprefix(f"{site}/").partition("?")[0]


def settled(page):
    """Wacht tot de zoektekst er is. Tot dan staat de vorige lijst er nog."""
    page.locator("#resultaten[aria-busy]").wait_for(state="detached")


def found(page):
    """Het aantal gevonden dossiers volgens de pagina."""
    settled(page)
    text = page.locator("#aantal").inner_text()
    return 0 if text.startswith(("Geen", "No ")) else int(re.sub("[.,]", "", text.split()[0]))


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("name", PAGES)
def test_toegankelijk_en_passend(open_page, name, size, scheme):
    check_page(open_page(name, size, scheme))


# Kleuren verschillen niet per taal en breedte niet per thema. Elk komt dus één keer aan de beurt.
@pytest.mark.parametrize(("size", "scheme"), [("mobiel", "dark"), ("desktop", "light")])
@pytest.mark.parametrize("name", ENGLISH_PAGES)
def test_engels_is_toegankelijk_en_past(open_page, name, size, scheme):
    check_page(open_page(name, size, scheme))


@pytest.mark.parametrize("reading", READING)
def test_past_ook_met_aangepaste_tekst(browser, site, reading):
    width, style = READING[reading]
    page = browser.new_page(viewport={"width": width, "height": 800}, bypass_csp=True)
    for name in (*PAGES, *ENGLISH_PAGES):
        page.goto(f"{site}/{name}")
        if name.removeprefix("en/").startswith(SCRIPTED):
            expect(page.locator("#aantal")).not_to_be_empty()
        page.add_style_tag(content=style)
        for _ in folded_and_open(page):
            assert page.evaluate(OVERFLOWING) == [], name
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), name
    page.close()


@pytest.mark.parametrize(
    "address", ["bestaat-niet", "dossier/nl-0.html", "a/b/c/", "en/bestaat-niet"]
)
def test_onbekend_adres_toont_de_foutpagina(browser, site, address):
    page = browser.new_page()
    failed = []
    page.on("response", lambda response: response.ok or failed.append(response.url))
    links = (
        *(("Naar het dashboard", "Dashboard"), ("Zoek een dossier", "Dossiers")),
        *(("Go to the dashboard", "Dashboard"), ("Find a dossier", "Dossiers")),
    )
    for link, heading in links:
        assert page.goto(f"{site}/{address}").status == 404
        expect(page.get_by_role("heading", level=1)).to_have_text("Pagina niet gevonden")
        assert page.evaluate("getComputedStyle(document.querySelector('.wrap')).maxWidth") != "none"
        assert page.get_by_role("button", name="thema").is_visible()
        page.locator("main").get_by_role("link", name=link).click()
        expect(page.get_by_role("heading", level=1)).to_have_text(heading)
    # Alleen het adres zelf ontbreekt, niet de opmaak of een script.
    assert set(failed) == {f"{site}/{address}"}
    page.close()


@pytest.mark.parametrize(
    ("folder", "chosen"), [("", "Filters, 2 gekozen"), ("en/", "Filters, 2 selected")]
)
def test_filters_zijn_op_een_telefoon_ingeklapt(browser, site, folder, chosen):
    page = browser.new_page(viewport={"width": 390, "height": 844})
    page.goto(f"{site}/{folder}dossiers.html")
    results = page.locator("#resultaten li")
    # Ook zonder schuiven staat er een heel resultaat in beeld.
    expect(results.first).to_be_in_viewport(ratio=1)
    summary, origin = page.locator(".filters summary"), page.locator("#herkomst")
    expect(summary).to_have_text("Filters")
    expect(origin).to_be_hidden()
    expect(page.locator("#q")).to_be_visible()

    # Ingeklapt is te zien dat de lijst gefilterd is. Een zoekvraag staat al in beeld.
    page.goto(f"{site}/{folder}dossiers.html?herkomst=eu&type=richtlijn&q=e")
    expect(summary).to_have_text(chosen)
    expect(origin).to_be_hidden()

    summary.focus()
    page.keyboard.press("Enter")
    expect(origin).to_be_visible()
    origin.select_option("")
    page.locator("#type").select_option("")
    expect(summary).to_have_text("Filters")
    expect(origin).to_be_visible()

    # Op een breed scherm staat alles er altijd, zonder knop.
    page.keyboard.press("Escape")
    summary.click()
    page.set_viewport_size({"width": 1280, "height": 844})
    expect(origin).to_be_visible()
    expect(summary).to_be_hidden()
    page.set_viewport_size({"width": 390, "height": 844})
    expect(origin).to_be_hidden()

    page.goto(f"{site}/{folder}tijdlijn.html?herkomst=eu&periode=2026")
    expect(summary).to_have_text(chosen)
    expect(origin).to_be_hidden()
    page.close()


@pytest.mark.parametrize("folder", ["", "en/"])
def test_volgorde_klopt_met_de_datums_van_de_dossiers(open_page, dataset, folder):
    page = open_page(f"{folder}dossiers.html")
    today = page.locator("#exporteer").get_attribute("data-peildatum")
    items = [item for item in dataset.records.values() if item["kind"] != "begrotingswet"]

    def ahead(item):
        dates = [event["date"] for event in item["events"] if figures.is_ahead(event, today)]
        return min(dates, default="")

    def last(item):
        events = [event for event in item["events"] if event["date"]]
        return max((e["date"] for e in events if not figures.is_ahead(e, today)), default="")

    orders = {"laatst": last, "eerst": figures.started, "volgend": ahead}
    note = page.locator("#zonder-datum")
    newest = shown(page)
    dated = sorted((item for item in items if last(item)), key=lambda i: (last(i), i["id"]))
    assert newest[: len(dated)] == [item["id"] for item in reversed(dated)]
    expect(note).to_be_hidden()
    for name, date_of in orders.items():
        page.locator("#volgorde").select_option(name)
        expect(page).to_have_url(re.compile(rf"\?volgorde={name}$"))
        with_date = sorted((i for i in items if date_of(i)), key=lambda i: (date_of(i), i["id"]))
        found_items = shown(page)
        assert found_items[: len(with_date)] == [item["id"] for item in with_date], name
        assert sorted(found_items) == sorted(newest)
        assert note.is_visible() == (len(with_date) < len(items)), name
        # Een gedeelde link geeft dezelfde volgorde.
        assert shown(open_page(f"{folder}dossiers.html?volgorde={name}")) == found_items
    # Een andere volgorde is geen filter.
    expect(page.locator(".filters summary")).to_have_text("Filters")


def test_lijst_toont_de_datum_waarop_zij_staat(open_page):
    page = open_page("dossiers.html?volgorde=volgend")
    row = page.locator("#resultaten li", has=page.locator('a[href="dossier/nl-36777.html"]'))
    expect(row.locator(".when")).to_contain_text("Volgende datum: 20 januari 2027")
    expect(row.locator(".when .expected")).to_have_text("verwachte datum")
    # Wat geen volgende datum heeft, toont wat er altijd staat.
    expect(page.locator("#resultaten li").last.locator(".when")).not_to_contain_text("Volgende")
    page = open_page("dossiers.html?volgorde=eerst")
    expect(page.locator("#resultaten .when").first).to_contain_text("Eerste datum: ")
    assert not page.locator("#resultaten .expected, #resultaten .fixed").count()


def test_volgorde_geldt_ook_voor_zoeken_download_en_terug(open_page):
    page = open_page("dossiers.html?volgorde=eerst&herkomst=eu")
    rows = shown(page)
    assert [row["id"] for row in table(exported(page)[1])] == rows and len(rows) > 1
    page.locator("#volgorde").select_option("")
    expect(page).to_have_url(re.compile(r"\?herkomst=eu$"))
    page.go_back()
    expect(page.locator("#volgorde")).to_have_value("eerst")
    assert shown(page) == rows
    # Het exacte nummer staat bij elke volgorde bovenaan.
    for order in ("", "laatst", "eerst", "volgend"):
        assert (
            shown(open_page(f"dossiers.html?q=stb-2026-1&volgorde={order}"))[0] == "nl-stb-2026-1"
        )
    page = open_page("dossiers.html?volgorde=bestaat-niet")
    expect(page.locator("#onbekend")).to_contain_text("bij Volgorde: “bestaat-niet”")


def test_titels_worden_nooit_html(open_page):
    for name in ("dossiers.html?q=onerror", "tijdlijn.html?periode=alles", "alle-dossiers.html"):
        page = open_page(name)
        if name.startswith("tijdlijn"):
            page.get_by_label("Type").select_option("amvb")
            while page.get_by_role("button", name="Toon meer").count():
                page.get_by_role("button", name="Toon meer").first.click()
        link = page.locator('main a[href="dossier/nl-stb-2026-2.html"]').first
        expect(link).to_have_text(HOSTILE)
        assert page.locator("main img, main b").count() == 0


def test_focus_huidige_pagina_en_resultaat_zijn_waarneembaar(open_page):
    page = open_page("dossiers.html", forced_colors="active")
    border = "item => getComputedStyle(item).borderBottomColor"
    menu = page.get_by_role("navigation")
    current = menu.locator("[aria-current=page]")
    assert current.inner_text() == "Dossiers"
    others = {item.evaluate(border) for item in menu.locator("a:not([aria-current])").all()}
    assert current.evaluate(border) not in others
    expect(page.get_by_role("status").first).to_contain_text("dossiers")
    expect(open_page("tijdlijn.html").get_by_role("status")).to_contain_text("datums")

    page.keyboard.press("Tab")
    for _ in range(12):
        page.keyboard.press("Tab")
        style = page.evaluate(
            "(({outlineStyle, outlineWidth}) => [outlineStyle, parseFloat(outlineWidth)])"
            "(getComputedStyle(document.activeElement))"
        )
        assert style[0] == "solid" and style[1] >= 2


@pytest.mark.parametrize("name", ["stijl", "nieuw", "mijn", "tijdlijn", "afdruk"])
def test_compact_stijlblad_betekent_voor_de_browser_hetzelfde(open_page, name):
    script = """(text) => {
      const sheet = new CSSStyleSheet();
      sheet.replaceSync(text);
      return [...sheet.cssRules].map((rule) => rule.cssText);
    }"""
    page = open_page()
    text = (HERE / f"static/{name}.css").read_text()
    rules = page.evaluate(script, text)
    assert len(rules) > (100 if name == "stijl" else 3)
    assert page.evaluate(script, compact_style(text)) == rules


@pytest.mark.parametrize("name", BUDGET)
def test_pagina_blijft_binnen_het_budget(browser, site, name):
    page = browser.new_page()
    responses = []
    page.on("response", lambda response: responses.append(response))
    page.goto(f"{site}/{name}")
    if name.startswith(SCRIPTED):
        expect(page.locator("#aantal")).not_to_be_empty()
    sizes = {
        f"/{plain(response.url, site)}": len(gzip.compress(response.body(), mtime=0))
        for response in responses
        if plain(response.url, site) not in ICON
    }
    page.close()
    assert {f"/{plain(name, site)}", "/static/stijl.css", "/static/thema.js"} <= set(sizes)
    assert ("/zoekindex.json" in sizes) == name.startswith(SCRIPTED)
    assert ("/zoektekst.json" in sizes) == ("?q=" in name)
    assert sum(sizes.values()) <= BUDGET[name] * 1000, sizes


@pytest.mark.parametrize(
    "name",
    [
        *(name for name in PAGES if "?" not in name),
        *("en/dossiers.html", "en/dossier/nl-36777.html"),
        *("dossiers.html?q=wet", "en/dossiers.html?q=wet"),
    ],
)
def test_meting_van_de_omvang_telt_wat_de_browser_ophaalt(browser, site, tmp_path, name):
    page = browser.new_page()
    loaded = set()
    page.on("response", lambda response: loaded.add(plain(response.url, site)))
    page.goto(f"{site}/{name}", wait_until="networkidle")
    page.close()
    loaded -= ICON
    name, _, query = name.partition("?")
    assert loaded == size.fetched(tmp_path / "www/LexScope", name, searching=bool(query))


@pytest.mark.parametrize("folder", ["", "en/"])
@pytest.mark.parametrize(
    "name", ["dossiers.html", "dossiers.html?q=wet", "tijdlijn.html", "mijn.html"]
)
def test_alles_komt_tegelijk_en_maar_een_keer(browser, site, folder, name):
    """Geen browser mag een bestand twee keer ophalen, ook niet als de kop het al noemt."""
    page = browser.new_page()
    loaded, warnings = [], []
    # Zonder het kenmerk: met en zonder `?v=` is het voor de browser een ander bestand.
    page.on("request", lambda request: loaded.append(request.url.partition("?")[0]))
    page.on("console", lambda message: warnings.append(message.text))
    page.goto(f"{site}/{folder}{name}", wait_until="networkidle")
    early = page.eval_on_selector_all(
        "link[rel=modulepreload]", "links => links.map((link) => link.href)"
    )
    page.wait_for_timeout(500)
    page.close()
    assert len(early) >= 3 and all("?v=" in link for link in early)
    assert [link for link in set(loaded) if loaded.count(link) > 1] == []
    assert [text for text in warnings if "preload" in text.lower()] == []


def test_themakeuze_blijft_bewaard(open_page):
    page = open_page(scheme="light")
    background = "getComputedStyle(document.body).backgroundColor"
    light = page.evaluate(background)
    page.get_by_role("button", name="Donker thema").click()
    assert page.evaluate(background) != light
    page.get_by_role("link", name="Over LexScope").click()
    expect(page.get_by_role("heading", level=1)).to_have_text("Over LexScope")
    assert page.evaluate("document.documentElement.dataset.theme") == "dark"
    page.get_by_role("button", name="Licht thema").click()
    assert page.evaluate(background) == light


def test_zonder_javascript(open_page):
    page = open_page(scheme="dark", java_script_enabled=False)
    assert page.get_by_role("heading", name="Recente ontwikkelingen").is_visible()
    assert not page.locator("#thema").is_visible()
    # Zoeken kan niet zonder JavaScript, maar loopt ook niet dood.
    page.get_by_role("button", name="Zoek").click()
    assert not page.locator("#filters").is_visible()
    page.get_by_role("link", name="alle dossiers").click()
    page.get_by_role("link", name="Wet vrij en veilig onderwijs").click()
    expect(page.get_by_role("heading", level=1)).to_have_text("Wet vrij en veilig onderwijs")
    page = open_page("voorhang.html", java_script_enabled=False)
    assert page.locator("main li h3").count() == 3
    page = open_page("tijdlijn.html", java_script_enabled=False)
    assert not page.get_by_role("button").count()
    assert page.get_by_role("link", name="recente ontwikkelingen").is_visible()


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("size", SIZES)
def test_dossier_met_55_relaties(open_page, size, scheme):
    page = open_page("dossier/nl-stb-2026-1.html", size, scheme)
    part = page.get_by_role("region", name="Wijzigt andere regels")
    assert part.get_by_role("listitem").count() == 6
    page.keyboard.press("Tab")
    part.locator("summary").focus()
    page.keyboard.press("Enter")
    assert part.get_by_role("listitem").count() == 55
    expect(part.get_by_role("link", name=HOSTILE)).to_be_visible()
    check_page(page)


def test_wijzigingsrelaties_werken_zonder_javascript(open_page):
    page = open_page("dossier/nl-stb-2026-1.html", "mobiel", java_script_enabled=False)
    part = page.get_by_role("region", name="Wijzigt andere regels")
    last = part.get_by_role("link", name="BWBR0000054")
    expect(last).to_be_hidden()
    part.get_by_text("Nog 49 tonen").click()
    expect(last).to_be_visible()
    # Naar het andere dossier en weer terug.
    part.get_by_role("link", name="Dossier over BWBR0000100").click()
    expect(page.get_by_role("heading", level=1)).to_have_text(HOSTILE)
    other = page.get_by_role("region", name="Publicaties die dit wijzigen")
    other.get_by_role("link").first.click()
    expect(page).to_have_url(re.compile("nl-stb-2026-1"))


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("size", SIZES)
def test_grondslag_heen_en_terug_zonder_javascript(open_page, size, scheme):
    page = open_page("dossier/nl-stb-2026-1.html", size, scheme, java_script_enabled=False)
    part = page.get_by_role("region", name="Grondslag")
    expect(part.get_by_role("link", name=HOSTILE)).to_be_visible()
    part.get_by_role("link", name="Dossier over BWBR0000100").click()
    expect(page.get_by_role("heading", level=1)).to_have_text(HOSTILE)
    part = page.get_by_role("region", name="AMvB's die hierop rusten")
    expect(part).to_contain_text(f"Rust op {HOSTILE} (BWBR0000100).")
    part.get_by_role("link").first.click()
    expect(page).to_have_url(re.compile("nl-stb-2026-1"))
    assert page.locator("main img, main b").count() == 0


@pytest.mark.parametrize("size", SIZES)
def test_van_dossier_via_regeling_naar_ander_dossier(open_page, size):
    """Twee stappen, met alleen het toetsenbord en zonder JavaScript."""
    page = open_page("dossier/nl-stb-2026-3.html", size, java_script_enabled=False)
    page.get_by_role("link", name="Bekijk BWBR0000100 in 2 dossiers").focus()
    page.keyboard.press("Enter")
    expect(page.get_by_role("heading", level=1)).to_have_text(HOSTILE)
    assert page.locator("main img, main b").count() == 0
    page.get_by_role("link", name="Datum nog niet bekend, 2").focus()
    page.keyboard.press("Enter")
    expect(page).to_have_url(re.compile("#onbekend$"))
    page.keyboard.press("Tab")
    page.keyboard.press("Enter")
    expect(page).to_have_url(re.compile("dossier/nl-stb-2026-1.html"))


def test_regeling_met_veel_dossiers_toont_ze_allemaal(open_page):
    page = open_page("regeling/BWBR0000001.html", "mobiel", java_script_enabled=False)
    count = int(page.locator(".lead").inner_text().split()[0])
    part = page.get_by_role("region", name="Datum komt nog")
    assert count > 20 and part.get_by_role("listitem").count() == count


def test_toetsenbord(open_page):
    page = open_page()
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.textContent") == "Naar de inhoud"
    page.keyboard.press("Enter")
    assert page.evaluate("document.activeElement.id") == "inhoud"


EXPORT = "www/LexScope/export/dossiers.csv"


def exporter(page):
    return page.get_by_role("button", name=re.compile("^Download"))


def exported(page):
    """Druk op de knop met het toetsenbord en lees het bestand."""
    exporter(page).focus()
    with page.expect_download() as download:
        page.keyboard.press("Enter")
    return download.value.suggested_filename, Path(download.value.path()).read_bytes()


def table(content):
    text = io.StringIO(content.decode("utf-8-sig"), newline="")
    return list(csv.DictReader(text, delimiter=";"))


def shown(page):
    """De dossiers in de lijst, van boven naar beneden, nadat alles is uitgeklapt."""
    settled(page)
    more = page.locator("#resultaten > button")
    while more.is_visible():
        more.click()
    links = page.locator("#resultaten h3 a")
    return links.evaluate_all("all => all.map(a => a.pathname.match(/([^/]+)[.]html$/)[1])")


@pytest.mark.parametrize("query", ["", "?herkomst=eu", "?q=lang", "?type=amvb"])
def test_export_bevat_precies_de_getoonde_selectie(open_page, dataset, tmp_path, query):
    decree = dataset.records["nl-stb-2026-1"]
    for number in range(60):  # Meer dan er op één scherm passen.
        name = f"nl-stb-2027-{number}"
        dataset.records[name] = {**decree, "id": name}
    decree.update(title='=HYPERLINK("x";"Klik")', alternative_titles=[])
    dataset.records["nl-36777"].update(title="Lang; " * 50, alternative_titles=[])
    build(dataset, tmp_path / "www/LexScope")
    page = open_page(f"dossiers.html{query}")
    page.clock.set_fixed_time("2031-01-01")  # De klok van de bezoeker telt niet mee.
    total = found(page)
    amount = "1 dossier" if total == 1 else f"{total} dossiers"
    expect(exporter(page)).to_have_text(f"Download {amount} (CSV)")
    name, content = exported(page)
    rows = table(content)
    assert [row["id"] for row in rows] == shown(page) and len(rows) == total > 0

    # Elke regel is gelijk aan die in de volledige export, met de peildatum erachter.
    day = dataset.meta["generated"][:10]
    assert name == f"lexscope-selectie-{day}.csv"
    header, *lines = (tmp_path / EXPORT).read_bytes().split(b"\r\n")[:-1]
    original = {line.partition(b";")[0].decode(): line for line in lines}
    expected = [header + b";peildatum"]
    expected += [original[row["id"]] + f";{day}".encode() for row in rows]
    assert content == b"\r\n".join(expected) + b"\r\n"
    expect(page.locator("#export-melding")).to_have_text(
        f"Het bestand bevat {amount}, met de gegevens van {dutch_date(day)}."
    )


def replace_export(site, content):
    """Zet een ander bestand klaar, alsof het bij deze pagina hoort."""
    old, new = (
        hashlib.sha256(data).hexdigest()[:12]
        for data in ((site / "export/dossiers.csv").read_bytes(), content)
    )
    (site / "export/dossiers.csv").write_bytes(content)
    html = (site / "dossiers.html").read_text()
    assert old in html
    (site / "dossiers.html").write_text(html.replace(old, new))


def test_export_houdt_regels_met_lastige_tekens_heel(open_page, tmp_path):
    rows = table((tmp_path / EXPORT).read_bytes())
    rows[0]["titel"] = 'Een ";" en een\r\nnl-36777;"regel";\n\n;"'
    rows[1]["titel"] = '"'
    text = io.StringIO(newline="")
    writer = csv.DictWriter(text, rows[0], delimiter=";", lineterminator="\r\n")
    writer.writeheader()
    writer.writerows(rows)
    replace_export(tmp_path / "www/LexScope", text.getvalue().encode("utf-8-sig"))
    page = open_page("dossiers.html")
    result = table(exported(page)[1])
    day = page.locator("#exporteer").get_attribute("data-peildatum")
    by_id = {row["id"]: {**row, "peildatum": day} for row in rows}
    assert result == [by_id[name] for name in shown(page)] and len(result) == len(rows)


def test_export_volgt_de_filters(open_page):
    page = open_page("dossiers.html", "mobiel", "dark")
    open_filters(page)
    notice = page.locator("#export-melding")
    page.get_by_label("Herkomst").select_option("eu")
    expect(exporter(page)).to_have_text(f"Download {found(page)} dossiers (CSV)")
    page.get_by_label("Zoek op titel").fill("COM(2025) 2")
    expect(exporter(page)).to_have_text("Download 1 dossier (CSV)")
    assert [row["id"] for row in table(exported(page)[1])] == ["eu-2025-0002-cod"]
    expect(notice).to_contain_text("bevat 1 dossier,")
    check_page(page)
    # De melding hoort bij de vorige selectie en verdwijnt dus.
    page.get_by_label("Zoek op titel").fill("bestaat-niet")
    expect(page.locator("#exporteer")).to_be_hidden()
    expect(notice).to_be_empty()


def test_export_begint_niet_twee_keer_en_houdt_de_focus(open_page):
    page = open_page("dossiers.html", "mobiel")
    open_filters(page)
    waiting, downloads = [], []
    page.route("**/dossiers.csv", lambda route: waiting.append(route))
    page.on("download", lambda download: downloads.append(download))
    button, notice = exporter(page), page.locator("#export-melding")
    top = "item => item.getBoundingClientRect().top + scrollY"
    place, label = button.evaluate(top), button.inner_text()
    button.focus()
    page.keyboard.press("Enter")
    expect(notice).to_have_text("Het bestand wordt gemaakt …")
    page.keyboard.press("Enter")
    button.click(force=True)  # Playwright wacht anders tot de knop weer mag.
    expect(button).to_have_attribute("aria-disabled", "true")
    check_page(page)
    # Een andere selectie tijdens het laden verandert het bestand niet.
    page.get_by_label("Herkomst").select_option("eu")
    expect(button).not_to_have_text(label)
    button.focus()
    assert len(waiting) == 1
    waiting[0].continue_()
    expect(notice).to_contain_text(f"bevat {label.removeprefix('Download ').partition(' (')[0]},")
    expect(button).to_be_focused()
    expect(button).not_to_have_attribute("aria-disabled", "true")
    assert (button.evaluate(top), len(downloads)) == (place, 1)


@pytest.fixture
def lone_page(browser, site):
    """Een pagina waarop een mislukte aanvraag geen fout in de test is."""
    page = browser.new_page()
    page.goto(f"{site}/dossiers.html?herkomst=eu")
    expect(exporter(page)).to_be_visible()
    page.on("download", lambda download: pytest.fail("er kwam toch een bestand"))
    yield page
    page.close()


def test_export_meldt_een_storing_en_kan_opnieuw(browser, site):
    page = browser.new_page()
    page.goto(f"{site}/dossiers.html")
    page.route("**/dossiers.csv", lambda route: route.abort())
    exporter(page).focus()
    page.keyboard.press("Enter")
    notice = page.locator("#export-melding")
    expect(notice).to_have_text("Het bestand kon niet worden gemaakt. Probeer het opnieuw.")
    expect(exporter(page)).to_be_focused()
    check_page(page)
    page.unroute("**/dossiers.csv")
    assert len(table(exported(page)[1])) == found(page)
    page.close()


def test_export_uit_een_andere_publicatie_geeft_geen_bestand(lone_page, tmp_path):
    """De pagina is ouder of nieuwer dan het bestand, dus de peildatum zou niet kloppen."""
    path = tmp_path / EXPORT
    original = path.read_bytes()
    path.write_bytes(original.replace(b"nl-36777", b"nl-36778"))
    exporter(lone_page).click()
    notice = lone_page.locator("#export-melding")
    expect(notice).to_contain_text("Er is geen bestand gemaakt.")
    check_page(lone_page)
    path.write_bytes(original)
    notice.get_by_role("button", name="Laad de pagina opnieuw").click()
    expect(notice).to_be_empty()
    # Het filter blijft staan.
    expect(lone_page.get_by_label("Herkomst")).to_have_value("eu")


def test_export_mist_nooit_stil_een_dossier(browser, site, tmp_path):
    """De zoekindex komt uit de cache en noemt een dossier dat het bestand niet heeft."""
    path = tmp_path / "www/LexScope/zoekindex.json"
    current = path.read_text()
    path.write_text(current.replace('"nl-36777"', '"nl-99999"'))
    page = browser.new_page()
    downloads, fresh = [], []
    page.on("download", lambda download: downloads.append(download))
    page.goto(f"{site}/dossiers.html")
    exporter(page).click()
    notice = page.locator("#export-melding")
    expect(notice).to_contain_text("Er is geen bestand gemaakt.")
    assert downloads == []
    path.write_text(current)
    page.on("request", lambda request: fresh.append(request.url))
    notice.get_by_role("button", name="Laad de pagina opnieuw").click()
    expect(notice).to_be_empty()
    assert "nl-36777" in {row["id"] for row in table(exported(page)[1])}
    # Eerst een verse zoekindex, dan pas de pagina. Anders komt de oude weer uit de cache.
    assert [plain(url, site) for url in fresh[:2]] == ["zoekindex.json", "dossiers.html"]
    page.close()


def test_export_met_een_oude_zoekindex_geeft_geen_bestand(browser, site, tmp_path):
    """De pagina en het bestand zijn nieuw, maar er is gefilterd op een fase van gisteren."""
    path = tmp_path / "www/LexScope/zoekindex.json"
    current = path.read_text()
    rows = json.loads(current)
    row = next(row for row in rows if row["id"] == "nl-36777")
    phase, row["fase"] = row["fase"], "aangenomen door de Eerste Kamer"
    assert row["fase"] != phase
    path.write_text(json.dumps(rows, ensure_ascii=False, separators=(",", ":")))
    page = browser.new_page()
    downloads = []
    page.on("download", lambda download: downloads.append(download))
    page.goto(f"{site}/dossiers.html?fase=aangenomen+door+de+Eerste+Kamer")
    assert "nl-36777" in shown(page)
    exporter(page).click()
    notice = page.locator("#export-melding")
    expect(notice).to_contain_text("Er is geen bestand gemaakt.")
    assert downloads == []
    path.write_text(current)
    notice.get_by_role("button", name="Laad de pagina opnieuw").click()
    expect(notice).to_be_empty()
    expect(page.locator("#aantal")).not_to_be_empty()
    assert "nl-36777" not in shown(page)
    page.close()


def test_export_ontbreekt_zonder_javascript(open_page):
    page = open_page("dossiers.html", java_script_enabled=False)
    assert not page.locator("#exporteer").is_visible()
    assert not page.get_by_role("button").count()


def test_elk_cijfer_op_het_dashboard_klopt_met_de_lijst(open_page):
    page = open_page()
    choices = {
        select: {
            option.inner_text().lower(): option.get_attribute("value")
            for option in open_page("dossiers.html").locator(f"#{select} option").all()
        }
        for select in ("lijst", "fase")
    }
    items = [
        ("lijst", f"{item.locator('dt').inner_text()}: {item.locator('.note').inner_text()}", item)
        for item in page.locator(".figures > div").all()
    ]
    rows = page.locator("section[aria-labelledby=behandeling] tbody tr")
    items += [("fase", row.locator("th").inner_text(), row) for row in rows.all()]
    links = []
    for select, name, item in items:
        value = int(item.locator(".value, td").inner_text())
        link = f"dossiers.html?{select}={quote(choices[select][name.lower()])}"
        links.append((link, value))
        # Een aantal linkt naar zijn lijst, behalve als die leeg is.
        shown_links = [anchor.get_attribute("href") for anchor in item.locator("a").all()]
        assert shown_links == ([link] if value else []), link
    assert {bool(value) for _, value in links} == {True, False}
    assert len(links) == 15
    assert sum(value for _, value in links) > 0
    for link, value in links:
        assert found(open_page(link)) == value, link


def test_elk_aantal_op_de_sectorpagina_klopt_met_de_lijst(open_page):
    page = open_page("sectoren.html")
    links = [
        (link.get_attribute("href"), int(re.match(r"\d+", link.inner_text())[0]))
        for link in page.locator("main a[href*='sector=']").all()
    ]
    # Overheid en mobiliteit (nl), mobiliteit en automotive (eu), en twee keer zonder sector.
    assert sorted(value for _, value in links)[:4] == [1, 1, 1, 1] and len(links) == 6
    page = open_page("dossiers.html")
    for link, value in links:
        page.goto(page.url.partition("?")[0].replace("dossiers.html", link))
        expect(page.locator("#aantal")).not_to_be_empty()
        assert found(page) == value, link


def test_sectorfilter_zegt_dat_de_lijst_niet_volledig_is(open_page):
    page = open_page("dossiers.html", "mobiel")
    open_filters(page)
    note = page.locator("#sector-uitleg")
    assert note.inner_text().strip() == ""
    page.get_by_label("Sector").select_option("Automotive en voertuigindustrie")
    expect(page).to_have_url(re.compile(r"\?sector=automotive$"))
    assert found(page) == 1
    expect(note).to_contain_text("Deze lijst is niet volledig.", use_inner_text=True)
    expect(note).to_contain_text("Geen Nederlandse dossiers", use_inner_text=True)
    expect(note).not_to_contain_text("Geen Europese dossiers", use_inner_text=True)
    check_page(page)
    # Bij een lege lijst staat meteen waarom die leeg is.
    page.get_by_label("Herkomst").select_option("nl")
    expect(page.locator("#aantal")).to_contain_text("Geen dossiers gevonden")
    expect(note).to_contain_text("Dat betekent niet dat er niets speelt.", use_inner_text=True)
    page.get_by_label("Herkomst").select_option("eu")
    expect(note).not_to_contain_text("Geen Nederlandse dossiers", use_inner_text=True)
    page.get_by_label("Sector").select_option("Geen sector bekend")
    expect(note).to_contain_text("kunnen wel een sector raken", use_inner_text=True)
    expect(note).not_to_contain_text("niet volledig", use_inner_text=True)
    page.get_by_label("Herkomst").select_option("")
    assert found(page) == 31
    page.go_back()
    page.go_back()
    expect(page.get_by_label("Sector")).to_have_value("automotive")
    expect(note).to_contain_text("Deze lijst is niet volledig.", use_inner_text=True)
    page.get_by_role("button", name="Wis filters").click()
    expect(note).to_have_text(re.compile(r"^\s*$"), use_inner_text=True)


def test_uitleg_bij_een_sector_wordt_niet_herhaald(open_page):
    """Een schermlezer leest alleen wat erbij komt, en niet nog eens na elk ander filter."""
    page = open_page("dossiers.html?sector=automotive")
    note = page.locator("#sector-uitleg")
    expect(note).to_have_attribute("role", "status")
    expect(note).to_have_attribute("aria-atomic", "false")
    assert note.inner_text().count("niet volledig") == 1
    assert "volledig" not in page.locator("#aantal").inner_text()
    note.evaluate(
        """item => {
          window.changed = [];
          new MutationObserver((all) => changed.push(...all.map(({ target }) => target.innerText)))
            .observe(item, { subtree: true, childList: true, attributes: true });
        }"""
    )
    page.get_by_label("Zoek op titel").fill("richtlijn")
    expect(page).to_have_url(re.compile("q=richtlijn"))
    page.get_by_label("Type").select_option("richtlijn")
    assert page.evaluate("changed") == []
    page.get_by_label("Herkomst").select_option("eu")
    assert len(page.evaluate("changed")) == 1


@pytest.mark.parametrize("query", ["?sector=", "?sector=bestaat-niet", "?herkomst=nl"])
def test_zonder_geldige_sector_staat_er_geen_uitleg(open_page, query):
    page = open_page(f"dossiers.html{query}")
    expect(page.locator("#aantal")).to_contain_text("dossiers")
    assert page.locator("#sector-uitleg").inner_text().strip() == ""
    expect(page.get_by_label("Sector")).to_have_value("")
    assert page.locator("#onbekend").is_visible() == ("bestaat-niet" in query)
    page.get_by_label("Sector").select_option("zorg")
    expect(page.locator("#onbekend")).to_be_hidden()
    assert "niet volledig" in page.locator("#sector-uitleg").inner_text()


@pytest.mark.parametrize(
    ("query", "record"),
    [
        ("vrij en VEILIG onderwijs", "nl-36777"),
        ("36 777", "nl-36777"),
        ("2025Z13580", "nl-36777"),
        ("Stb. 2026, 30", "nl-stb-2026-30"),
        ("52025PC0002", "eu-2025-0002-cod"),
        ("COM(2025) 2 final", "eu-2025-0002-cod"),
        ("com(2025)0002", "eu-2025-0002-cod"),
        ("2025/0002(COD)", "eu-2025-0002-cod"),
        ("propósal for a regulation", "eu-2025-0002-cod"),
        ("Kamerstuk 36777", "nl-36777"),
        ("Kamerstukken II 2025/26, 36 777, nr. 3", "nl-36777"),
        ("36777-3", "nl-36777"),
        ("Zaak 2025Z13580", "nl-36777"),
        ("Staatsblad 2026, 30", "nl-stb-2026-30"),
        ("Stb. 2026, nr. 30.", "nl-stb-2026-30"),
        ("CELEX:52025PC0002", "eu-2025-0002-cod"),
        ("CELEX 52025PC0002", "eu-2025-0002-cod"),
        ("“vrij en veilig onderwijs”,", "nl-36777"),
        ("bbb's", "nl-36777"),
    ],
)
def test_zoeken(open_page, site, query, record):
    page = open_page()
    page.get_by_role("searchbox").fill(query)
    page.get_by_role("button", name="Zoek").click()
    expect(page.locator("#aantal")).to_have_text("1 dossier")
    link = page.locator("#resultaten li a")
    assert link.get_attribute("href") == f"dossier/{record}.html"
    link.click()
    expect(page).to_have_url(f"{site}/dossier/{record}.html")


def test_zoeken_op_documentnummer(open_page, dataset):
    number = dataset.records["nl-36777"]["documents"][0]["id"]
    page = open_page(f"dossiers.html?q={number}")
    assert found(page) == 1
    assert page.locator("#resultaten a").get_attribute("href") == "dossier/nl-36777.html"


@pytest.mark.parametrize(
    "query", ["32026R1380", "CELEX 32026R1380", "36777 (R2211)", "36777 R2211"]
)
def test_verordening_is_geen_rijkswet(open_page, dataset, tmp_path, query):
    """Het CELEX-nummer 32026R1380 lijkt op Kamerstuk 32026 (R1380)."""
    dataset.records["nl-36777"]["identifiers"]["kamerstuk"] = ["36777 (R2211)"]
    source = dataset.records["nl-stb-2026-1"]
    for number in ("32026R1380", "32026R1381"):
        record = {**source, "id": f"eu-{number}", "identifiers": {"celex": [number]}}
        dataset.records[record["id"]] = record
    build(dataset, tmp_path / "www/LexScope")
    page = open_page(f"dossiers.html?q={query}")
    assert shown(page) == ["eu-32026R1380" if "32026" in query else "nl-36777"]


def test_het_exacte_nummer_staat_bovenaan(open_page):
    page = open_page("dossiers.html?q=stb-2026-3")
    links = [item.get_attribute("href") for item in page.locator("#resultaten li a").all()]
    assert links == ["dossier/nl-stb-2026-3.html", "dossier/nl-stb-2026-30.html"]


TEXT = "**/zoektekst.json*"


@pytest.fixture
def searching(browser, site):
    """Een pagina Dossiers waarop een test bepaalt wanneer en of de zoektekst er komt.

    Met `still` staat de klok van de pagina stil, tot de test haar vooruit zet.
    """
    contexts, errors = [], []

    def searching(name="dossiers.html", hold=True, still=False):
        context = browser.new_context(viewport={"width": 1280, "height": 900})
        contexts.append(context)
        page = context.new_page()
        waiting = []
        if hold:
            page.route(TEXT, lambda route: waiting.append(route))
        page.on("pageerror", lambda error: errors.append(str(error)))
        if still:
            page.clock.install(time=0)
            page.clock.pause_at(1000)
        page.goto(f"{site}/{name}")
        expect(page.locator("#filters")).to_be_visible()
        return page, waiting

    yield searching
    for context in contexts:
        context.close()
    assert errors == []


def search_for(page, query):
    """Typ een zoekvraag op een pagina waarvan de klok stilstaat, tot en met de pauze erna."""
    page.get_by_role("searchbox").fill(query)
    page.clock.run_for(150)


def listing(page):
    """Alles wat bij de lijst hoort en dus samen verschijnt en verdwijnt."""
    parts = [page.locator(name) for name in ("#aantal", "#begrotingen", "#sector-uitleg")]
    texts = [part.inner_text().strip() for part in parts]
    buttons = page.locator("#resultaten button").filter(visible=True).all_inner_texts()
    return texts, buttons, page.locator("#resultaten h3 a").all_inner_texts()


NOTHING = (["", "", ""], [], [])


def released(page, waiting):
    """Laat wat er wacht door. Een tweede aanvraag hoort er niet te zijn."""
    expect(page.locator("#resultaten")).to_have_attribute("aria-busy", "true")
    while not waiting:
        page.wait_for_timeout(20)
    (route,) = waiting
    route.continue_()
    settled(page)


@pytest.mark.parametrize("folder", ["", "en/"])
def test_zoektekst_komt_pas_als_iemand_zoekt(open_page, site, folder):
    page = open_page(f"{folder}dossiers.html")
    loaded = []
    page.on("request", lambda request: loaded.append(plain(request.url, site)))
    text = f"{folder}zoektekst.json"
    for name in ("tijdlijn.html", "mijn.html", "dossiers.html?herkomst=eu"):
        page.goto(f"{site}/{folder}{name}", wait_until="networkidle")
    assert f"{folder}zoekindex.json" in loaded
    field = page.get_by_role("searchbox")
    page.locator("#type").select_option("verordening")
    field.focus()
    field.press_sequentially("  ")
    page.wait_for_timeout(300)
    assert text not in loaded and page.locator("[aria-busy]").count() == 0

    field.fill("52025PC0002")
    expect(page.locator("#aantal")).to_have_text("1 dossier")
    field.fill("2025")
    expect(page).to_have_url(re.compile("q=2025&"))
    assert loaded.count(text) == 1
    page.goto(f"{site}/{folder}dossiers.html?q=36777")
    assert shown(page) == ["nl-36777"]


def test_zoekvraag_in_het_adres_haalt_beide_bestanden_tegelijk(browser, site):
    page = browser.new_page()
    waiting = []
    page.route("**/zoekindex.json*", lambda route: waiting.append(route))
    with page.expect_response(TEXT):
        page.goto(f"{site}/dossiers.html?q=36777")
    assert page.locator("#aantal").inner_text() == ""
    waiting[0].continue_()
    expect(page.locator("#aantal")).to_have_text("1 dossier")
    page.close()


def test_op_een_snelle_verbinding_blijft_de_vorige_lijst_heel(searching):
    page, waiting = searching("dossiers.html?herkomst=eu", still=True)
    before = listing(page)
    search_for(page, "COM(2025) 2")
    expect(page).to_have_url(re.compile("q=COM"))
    expect(page.locator("#resultaten")).to_have_attribute("aria-busy", "true")
    page.clock.run_for(299)
    assert listing(page) == before and len(before[2]) > 1
    # De download is die van de lijst die er staat.
    assert len(table(exported(page)[1])) == len(before[2])
    released(page, waiting)
    expect(page.locator("#aantal")).to_have_text("1 dossier")
    assert shown(page) == ["eu-2025-0002-cod"]
    assert [row["id"] for row in table(exported(page)[1])] == ["eu-2025-0002-cod"]
    # Wat op tijd kwam, wordt daarna niet alsnog leeggemaakt.
    page.clock.run_for(1000)
    assert shown(page) == ["eu-2025-0002-cod"]


def test_bij_traag_laden_staat_er_geen_oud_aantal(searching):
    page, waiting = searching("dossiers.html?sector=automotive", still=True)
    before = listing(page)
    assert before[0][2] and before[1] and before[2]
    status = page.locator("#aantal").element_handle()
    search_for(page, "52025PC0001")
    page.clock.run_for(100)
    # Wie doortypt, begint niet opnieuw: het laden duurt al even.
    search_for(page, "52025PC0002")
    assert listing(page) == before
    page.clock.run_for(50)
    assert listing(page) == NOTHING
    assert page.locator("#resultaten").get_attribute("aria-busy") == "true"
    assert status.evaluate("item => item.isConnected && item.role === 'status'")

    # Zonder zoekvraag staat de lijst er weer, ook met de terugknop.
    search_for(page, "")
    assert listing(page) == before
    expect(page.locator("#resultaten[aria-busy]")).to_have_count(0)
    page.locator("#herkomst").select_option("eu")
    search_for(page, "52025PC0002")
    page.clock.run_for(300)
    assert listing(page) == NOTHING
    page.go_back()
    expect(page.locator("#resultaten[aria-busy]")).to_have_count(0)
    assert listing(page) == before
    page.go_forward()
    page.clock.run_for(300)
    assert listing(page) == NOTHING
    released(page, waiting)
    expect(page.locator("#aantal")).to_contain_text("Geen dossiers gevonden")


@pytest.mark.parametrize("name", ["dossiers.html", "dossiers.html?q=36777"])
def test_zoektekst_die_blijft_hangen_wordt_gemeld(browser, site, name):
    """De grens is dertig seconden. In deze test gaat de klok daarvoor honderd keer zo snel."""
    page = browser.new_page()
    page.add_init_script(
        """window.limits = [];
        const timeout = AbortSignal.timeout.bind(AbortSignal);
        AbortSignal.timeout = (time) => { limits.push(time); return timeout(time / 100); };"""
    )
    waiting = []
    page.route(TEXT, lambda route: waiting.append(route))
    page.goto(f"{site}/{name}")
    page.get_by_role("searchbox").fill("36777")
    expect(page.locator("#aantal")).to_contain_text("konden niet worden geladen")
    settled(page)
    assert set(page.evaluate("limits")) == {30_000}
    assert not page.locator("#resultaten li").count() and not exporter(page).count()
    page.unroute(TEXT)
    page.get_by_role("searchbox").fill("36777 ")
    page.get_by_role("searchbox").press("Enter")
    expect(page.locator("#aantal")).to_have_text("1 dossier")
    page.close()


@pytest.mark.parametrize("name", ["dossiers.html", "dossiers.html?q=36777"])
def test_zoeken_werkt_in_een_browser_zonder_tijdslimiet(browser, site, name):
    """Safari 15 kent `AbortSignal.timeout` niet. Dan vervalt alleen de limiet."""
    page = browser.new_page()
    page.add_init_script("delete AbortSignal.timeout")
    page.goto(f"{site}/{name}")
    if "?" in name:
        expect(page.locator("#aantal")).to_have_text("1 dossier")
    page.get_by_role("searchbox").fill("52025PC0002")
    expect(page).to_have_url(re.compile("q=52025PC0002"))
    expect(page.locator("#aantal")).to_have_text("1 dossier")
    assert shown(page) == ["eu-2025-0002-cod"]
    page.close()


def test_tijdlijn_en_download_werken_in_safari_15(older, browser, site):
    page = browser.new_page()
    page.add_init_script(
        "delete AbortSignal.timeout; delete Array.prototype.at; delete Array.prototype.toReversed"
    )
    page.goto(f"{site}/tijdlijn.html?periode=alles&ouder=ja")
    expect(page.locator("#aantal")).to_contain_text("datums")
    assert page.locator("#jaar option").all_inner_texts()[-1] == "2023"
    page.goto(f"{site}/dossiers.html")
    assert table(exported(page)[1])
    page.close()


def test_na_een_fout_vraagt_niet_elke_toets_het_bestand_op(searching):
    page, _ = searching(hold=False, still=True)
    asked = []

    def fail(route):
        asked.append(route)
        route.abort()

    page.route(TEXT, fail)
    message = page.locator("#aantal").get_by_text("konden niet worden geladen")
    search_for(page, "a")
    expect(message).to_be_visible()
    settled(page)
    before = len(asked)
    assert before <= 2
    field = page.get_by_role("searchbox")
    field.focus()
    for letter in "bestaat niet yz":
        field.press_sequentially(letter)
        page.clock.run_for(20)
    page.wait_for_timeout(100)
    assert len(asked) == before
    page.clock.run_for(150)
    expect(page).to_have_url(re.compile("niet"))
    settled(page)
    expect(message).to_be_visible()
    assert len(asked) == before + 1


def test_zonder_vorige_lijst_staat_er_geen_aantal(searching):
    page, waiting = searching("dossiers.html?q=36777")
    expect(page.locator("#resultaten")).to_have_attribute("aria-busy", "true")
    assert page.locator("#aantal").inner_text() == ""
    assert not exporter(page).count() and not page.locator("#resultaten li").count()
    released(page, waiting)
    assert shown(page) == ["nl-36777"]


def test_alleen_de_laatste_toestand_telt(searching):
    page, waiting = searching(still=True)
    everything = page.locator("#aantal").inner_text()
    search_for(page, "36777")
    expect(page).to_have_url(re.compile("q=36777"))
    page.locator("#herkomst").select_option("nl")
    assert page.locator("#aantal").inner_text() == everything
    # Wie de zoekvraag wist, ziet de lijst meteen.
    search_for(page, "")
    expect(page.locator("#resultaten[aria-busy]")).to_have_count(0)
    dutch = page.locator("#aantal").inner_text()
    assert dutch != everything
    search_for(page, "36777")
    search_for(page, "stb-2026-3")
    expect(page).to_have_url(re.compile("q=stb-2026-3&"))
    assert page.locator("#aantal").inner_text() == dutch
    page.evaluate(
        """() => {
          window.counts = [];
          new MutationObserver(() => counts.push(document.getElementById("aantal").textContent))
            .observe(document.getElementById("aantal"), { childList: true });
        }"""
    )
    released(page, waiting)
    assert shown(page) == ["nl-stb-2026-3", "nl-stb-2026-30"]
    assert page.evaluate("counts") == ["2 dossiers"]


def test_gewiste_zoekvraag_verandert_niet_meer_als_de_zoektekst_komt(searching):
    page, waiting = searching()
    everything = page.locator("#aantal").inner_text()
    field = page.get_by_role("searchbox")
    field.fill("36777")
    expect(page).to_have_url(re.compile("q=36777"))
    page.get_by_role("button", name="Wis filters").click()
    expect(page).to_have_url(re.compile("dossiers.html$"))
    with page.expect_response(TEXT):
        waiting[0].continue_()
    page.wait_for_timeout(200)
    assert page.locator("#aantal").inner_text() == everything


def broken_text(kind, content):
    """Hoe de zoektekst kan ontbreken: niet te halen, of met een dossier te weinig."""
    if kind == "storing":
        return {"status": 503}
    text = json.loads(content)
    del text["nl-36777"]
    return {"json": text}


@pytest.mark.parametrize("folder", ["", "en/"])
@pytest.mark.parametrize("kind", ["storing", "dossier ontbreekt"])
def test_zonder_volledige_zoektekst_geen_lijst(searching, tmp_path, kind, folder):
    content = (tmp_path / f"www/LexScope/{folder}zoektekst.json").read_text()
    answer = broken_text(kind, content)
    page, _ = searching(f"{folder}dossiers.html?sector=automotive", hold=False)
    page.route(TEXT, lambda route: route.fulfill(**answer))
    field = page.get_by_role("searchbox")
    everything = page.locator("#aantal").inner_text()
    message = "could not be loaded" if folder else "konden niet worden geladen"
    # Ook een zoekvraag die het ontbrekende dossier niet raakt, geeft geen aantal.
    for _ in range(2):
        field.fill("52025PC0001")
        expect(page.locator("#aantal")).to_contain_text(message)
        settled(page)
        assert not page.locator("#resultaten li").count()
        assert not page.locator("#resultaten button").filter(visible=True).count()
        assert page.locator("#sector-uitleg").inner_text().strip() == ""
        check_page(page)
        field.fill("")
        expect(page.locator("#aantal")).to_have_text(everything)
    page.unroute(TEXT)
    field.fill("2025/0001/COD")
    expect(page.locator("#aantal")).to_have_text("1 dossier")


@pytest.mark.parametrize("kind", ["storing", "dossier ontbreekt"])
def test_gedeelde_zoekvraag_zonder_volledige_zoektekst(browser, site, tmp_path, kind):
    content = (tmp_path / "www/LexScope/zoektekst.json").read_text()
    answer = broken_text(kind, content)
    page = browser.new_page()
    page.route(TEXT, lambda route: route.fulfill(**answer))
    page.goto(f"{site}/dossiers.html?q=52025PC0002")
    expect(page.locator("#aantal")).to_contain_text("konden niet worden geladen")
    assert not page.locator("#resultaten li").count() and not exporter(page).count()
    page.unroute(TEXT)
    page.get_by_role("searchbox").fill("52025PC0002 ")
    expect(page.locator("#aantal")).to_have_text("1 dossier")
    page.close()


def test_terugknop_tijdens_het_laden(searching, dataset, tmp_path):
    for number in range(100, 230):
        copy = {**dataset.records["nl-stb-2026-1"], "id": f"nl-stb-2026-{number}"}
        dataset.records[copy["id"]] = copy
    build(dataset, tmp_path / "www/LexScope")
    page, waiting = searching("dossiers.html?herkomst=nl")
    items = page.locator("#resultaten li")
    everything = page.locator("#aantal").inner_text()
    page.locator("#type").select_option("amvb")
    page.get_by_role("searchbox").fill("stb-2026-3")
    expect(page).to_have_url(re.compile("q=stb-2026-3"))
    expect(page.locator("#aantal")).to_be_empty()
    # Terug naar een lijst zonder zoekvraag: die staat er meteen.
    page.go_back()
    expect(page.locator("#aantal")).to_have_text(everything)
    expect(page.locator("#resultaten[aria-busy]")).to_have_count(0)
    page.go_forward()
    expect(page.locator("#resultaten")).to_have_attribute("aria-busy", "true")
    released(page, waiting)
    assert shown(page) == ["nl-stb-2026-3", "nl-stb-2026-30"]
    # Met een zoekvraag komt ook de plek terug, zodra de lijst er staat.
    waiting.clear()
    page.goto(page.url.partition("?")[0] + "?q=stb-2026")
    released(page, waiting)
    assert items.count() == 50
    page.get_by_role("button", name="Toon meer").click()
    link = items.nth(80).locator("a")
    link.scroll_into_view_if_needed()
    position = page.evaluate("scrollY")
    assert position > 1000
    waiting.clear()
    link.click()
    expect(page).to_have_url(re.compile("/dossier/"))
    page.go_back()
    released(page, waiting)
    expect(items).to_have_count(100)
    assert page.evaluate("scrollY") == pytest.approx(position, abs=2)


def test_link_tijdens_het_laden_onthoudt_geen_verkeerde_plek(searching):
    click = """link => {
      link.addEventListener("click", (event) => event.preventDefault());
      link.click();
    }"""
    page, waiting = searching()
    page.get_by_role("searchbox").fill("36777")
    expect(page).to_have_url(re.compile("q=36777"))
    page.locator("#resultaten li a").first.evaluate(click)
    assert page.evaluate("history.state") is None
    released(page, waiting)
    page.locator("#resultaten li a").first.evaluate(click)
    assert page.evaluate("history.state.rows") == 1


def test_export_met_een_oude_zoektekst_geeft_geen_bestand(searching, tmp_path):
    """De index is nieuw, maar er is gezocht in een titel van gisteren."""
    path = tmp_path / "www/LexScope/zoektekst.json"
    current = path.read_text()
    text = json.loads(current)
    text["nl-36777"][1].append("Oude naam")
    path.write_text(json.dumps(text, ensure_ascii=False, separators=(",", ":")))
    page, _ = searching("dossiers.html?q=oude+naam", hold=False)
    page.on("download", lambda download: pytest.fail("er kwam toch een bestand"))
    assert shown(page) == ["nl-36777"]
    exporter(page).click()
    notice = page.locator("#export-melding")
    expect(notice).to_contain_text("Er is geen bestand gemaakt.")
    path.write_text(current)
    notice.get_by_role("button", name="Laad de pagina opnieuw").click()
    expect(page.locator("#aantal")).to_have_text(re.compile("^Geen dossiers"))


def test_zoeken_rond_de_plek_waar_een_titel_is_afgekapt(open_page, dataset, site, tmp_path):
    start = "Wijziging van " + "de wet " * 21
    title = f"{start}en EU-regelgeving over slotwoorden in verband met het milieu"
    dataset.records["nl-36777"].update(title=title, alternative_titles=[])
    build(dataset, tmp_path / "www/LexScope")
    page = open_page("dossiers.html?q=36777")
    listed = page.locator("#resultaten h3 a").inner_text()
    assert listed.endswith(" …") and title.startswith(listed[:-2])
    cut = len(listed) - 2
    for query in (title[cut - 9 : cut + 9], title[cut : cut + 12], "EU-regelgeving", title):
        page.goto(f"{site}/dossiers.html")
        page.get_by_role("searchbox").fill(query)
        page.get_by_role("button", name="Zoek").or_(page.get_by_role("searchbox")).first.press(
            "Enter"
        )
        expect(page.locator("#aantal")).to_have_text("1 dossier")
        assert shown(page) == ["nl-36777"], query


def test_zoeken_vindt_een_woord_dat_bij_het_streepje_is_afgekapt(
    open_page, dataset, site, tmp_path
):
    title = "Wijziging van " + "de wet " * 22 + "Zuid-Indische Oceaan" + " en het milieu" * 3
    record = dataset.records["nl-36777"]
    record.update(title=title, alternative_titles=[])
    assert list_title(record).endswith("Zuid- …")
    build(dataset, tmp_path / "www/LexScope")
    page = open_page("dossiers.html?q=Zuid-Indische Oceaan")
    expect(page.locator("#aantal")).to_have_text("1 dossier")
    assert shown(page) == ["nl-36777"]


@pytest.mark.parametrize("subject", ["tot wijziging van de regels", "inzake " + "de markt " * 30])
def test_zoeken_vindt_ook_de_aanhef_die_niet_in_de_lijst_staat(
    open_page, dataset, site, tmp_path, subject
):
    opening = "Verordening (EU) 2026/2817 van de Raad van 16 december 2026"
    dataset.records["eu-2025-0001-cod"].update(title=f"{opening} {subject}slot", language="nl")
    build(dataset, tmp_path / "www/LexScope")
    page = open_page("dossiers.html")
    for query in (opening, "raad 16 december 2817", f"2026/2817 {subject[:12]}", "2817 slot"):
        page.goto(f"{site}/dossiers.html?q={query}")
        expect(page.locator("#aantal")).to_have_text("1 dossier")
        assert shown(page) == ["eu-2025-0001-cod"], query
    assert page.locator("#resultaten h3 a").inner_text().startswith(f"{opening[:26]} {subject[:9]}")


def test_filters_staan_in_de_url(open_page, site):
    page = open_page("dossiers.html")
    everything = found(page)
    page.get_by_label("Herkomst").select_option("nl")
    dutch = found(page)
    page.get_by_label("Type").select_option("AMvB")
    decrees = found(page)
    assert everything > dutch > decrees == 30
    page.get_by_role("searchbox").fill("stb-2026-7")
    expect(page.locator("#aantal")).to_have_text("1 dossier")
    expect(page).to_have_url(f"{site}/dossiers.html?q=stb-2026-7&herkomst=nl&type=amvb")

    page.reload()
    expect(page.locator("#aantal")).to_have_text("1 dossier")
    assert page.get_by_label("Type").input_value() == "amvb"

    page.go_back()
    expect(page.locator("#aantal")).to_have_text(f"{dutch} dossiers")
    assert page.get_by_label("Type").input_value() == ""
    page.go_forward()
    expect(page.locator("#aantal")).to_have_text("1 dossier")
    page.get_by_role("button", name="Wis filters").click()
    expect(page.locator("#aantal")).to_have_text(f"{everything} dossiers")
    expect(page).to_have_url(f"{site}/dossiers.html")


@pytest.mark.parametrize(
    ("query", "count"),
    [("fase=verworpen", 1), ("jaar=2025", 3), ("inwerking=toekomst", 30), ("fase=ingediend", 0)],
)
def test_filter_uit_een_gedeelde_link(open_page, query, count):
    assert found(open_page(f"dossiers.html?{query}")) == count


def test_onbekend_filter_uit_een_link_wordt_gemeld(open_page):
    page = open_page("dossiers.html?type=onzin&herkomst=nl")
    notice = page.locator("#onbekend")
    expect(notice).to_have_text(
        "De link bevat een onbekende waarde bij Type: “onzin”. Dat filter is niet toegepast."
    )
    page.get_by_label("Type").select_option("wet")
    expect(notice).to_be_hidden()
    page = open_page("tijdlijn.html?periode=1900")
    expect(page.locator("#onbekend")).to_contain_text("bij Periode: “1900”")
    page.get_by_role("button", name=re.compile("^2026: ")).click()
    expect(page.locator("#onbekend")).to_be_hidden()


def test_begrotingswetten_alleen_als_iemand_erom_vraagt(open_page, dataset, site, tmp_path):
    before = found(open_page("dossiers.html"))
    budget = dataset.records["nl-stb-2026-1"] | {"id": "nl-36800-XV", "kind": "begrotingswet"}
    dataset.records["nl-36800-XV"] = budget | {"identifiers": {"kamerstuk": ["36800-XV"]}}
    build(dataset, tmp_path / "www/LexScope")
    page = open_page("dossiers.html")
    assert found(page) == before
    chosen = page.get_by_label("Type", exact=True)
    assert chosen.locator("option:checked").text_content() == "Alle typen, zonder begrotingswetten"
    chosen.select_option("Begrotingswet")
    assert found(page) == 1
    link = page.locator("#resultaten li a")
    assert link.get_attribute("href") == "dossier/nl-36800-XV.html"
    assert found(open_page("dossiers.html?type=begrotingswet&q=36800+XV")) == 1


@pytest.fixture
def with_budgets(dataset, site, tmp_path):
    """Drie begrotingswetten: twee uit 2026 met de sector Zorg, en één uit 2025 zonder sector."""
    for suffix, year, subjects in (
        ("XV", "2026", ["Zorg en gezondheid | Organisatie en beleid"]),
        ("XVI", "2026", ["Zorg en gezondheid | Organisatie en beleid"]),
        ("V", "2025", ["Financiën | Begroting"]),
    ):
        budget = dataset.records["nl-stb-2026-1"] | {"id": f"nl-36800-{suffix}"}
        budget |= {"kind": "begrotingswet", "title": f"Begrotingsstaat {suffix}"}
        budget |= {"identifiers": {"kamerstuk": [f"36800-{suffix}"]}, "subjects": subjects}
        budget |= {"alternative_titles": [], "documents": [], "relations": []}
        budget["events"] = [budget["events"][0] | {"date": f"{year}-10-19"}]
        dataset.records[budget["id"]] = budget
    build(dataset, tmp_path / "www/LexScope")


SHOW_BUDGETS = "Toon begrotingswetten"


@pytest.mark.parametrize("size", SIZES)
def test_zoeken_meldt_begrotingswetten_die_niet_in_de_lijst_staan(
    open_page, with_budgets, site, size
):
    page = open_page("dossiers.html?herkomst=nl", size)
    note = page.locator("#begrotingen")
    expect(note).to_have_attribute("role", "status")
    expect(note).to_be_empty()
    page.get_by_role("searchbox").fill("36800 XV")
    expect(note).to_contain_text("Wel 2 begrotingswetten gevonden.")
    assert found(page) == 0
    check_page(page)
    page.get_by_role("searchbox").fill("begrotingsstaat XVI")
    expect(note).to_contain_text("Wel 1 begrotingswet gevonden.")
    expect(page).to_have_url(re.compile("XVI"))

    button = page.get_by_role("button", name=SHOW_BUDGETS)
    button.focus()
    page.keyboard.press("Enter")
    expect(page).to_have_url(
        f"{site}/dossiers.html?q=begrotingsstaat+XVI&herkomst=nl&type=begrotingswet"
    )
    assert found(page) == 1
    expect(note).to_be_empty()
    link = page.locator("#resultaten li a")
    expect(link).to_be_focused()
    assert link.get_attribute("href") == "dossier/nl-36800-XVI.html"
    page.go_back()
    expect(note).to_contain_text("Wel 1 begrotingswet gevonden.")
    expect(page.get_by_label("Type", exact=True)).to_have_value("")


@pytest.mark.parametrize(
    ("query", "text"),
    [
        ("", ""),
        ("?jaar=2025", ""),
        ("?q=36777", ""),
        ("?q=36800&type=wet", ""),
        ("?q=36800&type=begrotingswet", ""),
        ("?q=36800&herkomst=eu", ""),
        ("?q=36800&lijst=actief", ""),
        ("?q=36800&jaar=2025", "Wel 1 begrotingswet"),
        ("?q=36800&sector=zorg", "Wel 2 begrotingswetten"),
        ("?q=36+800+XV,+nr.+2", "Wel 2 begrotingswetten"),
        ("?q=Kamerstukken+II+2025/26,+36800-V-1", "Wel 1 begrotingswet"),
        ("?q=begrotingsstaat", "Wel 3 begrotingswetten"),
    ],
)
def test_melding_over_begrotingswetten_volgt_de_filters(open_page, with_budgets, query, text):
    page = open_page(f"dossiers.html{query}")
    note = page.locator("#begrotingen").inner_text()
    assert note.replace("\n", " ").strip() == (f"{text} gevonden. {SHOW_BUDGETS}" if text else "")


@pytest.mark.parametrize("reading", READING)
def test_melding_over_begrotingswetten_past(browser, with_budgets, site, reading):
    width, style = READING[reading]
    page = browser.new_page(viewport={"width": width, "height": 800}, bypass_csp=True)
    page.goto(f"{site}/dossiers.html?q=36800")
    page.add_style_tag(content=style)
    expect(page.get_by_role("button", name=SHOW_BUDGETS)).to_be_visible()
    assert page.evaluate(OVERFLOWING) == []
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.close()


def test_melding_over_begrotingswetten_naast_andere_treffers(open_page, with_budgets):
    page = open_page("dossiers.html?q=nl")
    page.get_by_role("searchbox").fill("e")
    note = page.locator("#begrotingen")
    expect(note).to_contain_text("Ook 3 begrotingswetten gevonden.")
    assert found(page) > 0
    # Een schermlezer hoort dezelfde melding niet nog eens als alleen de lijst verandert.
    note.evaluate(
        """item => {
          window.changed = 0;
          new MutationObserver((all) => { changed += all.length; })
            .observe(item, { subtree: true, childList: true, characterData: true });
        }"""
    )
    page.get_by_role("searchbox").fill("s")
    expect(page).to_have_url(re.compile("q=s$"))
    page.get_by_label("Herkomst").select_option("nl")
    assert page.evaluate("changed") == 0


def test_sector_van_een_begrotingswet(open_page, with_budgets, dataset):
    """De aantallen per sector gaan over de andere dossiers, en de lijst zonder type ook."""
    page = open_page("sectoren.html")
    assert "Begrotingswetten tellen hierbij niet mee" in page.locator("main").inner_text()
    assert page.locator('main a[href="dossiers.html?sector=zorg&herkomst=nl"]').count() == 0
    page = open_page("dossiers.html?sector=zorg&herkomst=nl")
    assert found(page) == 0
    note = page.locator("#sector-uitleg")
    expect(note).to_contain_text("Geen Nederlandse dossiers", use_inner_text=True)
    page.get_by_label("Type", exact=True).select_option("begrotingswet")
    assert found(page) == 2
    expect(note).not_to_contain_text("Geen Nederlandse dossiers", use_inner_text=True)
    expect(note).to_contain_text("Begrotingswetten tellen hierbij niet mee", use_inner_text=True)


def test_toon_meer(open_page, dataset, site, tmp_path):
    for number in range(100, 130):
        copy = {**dataset.records["nl-stb-2026-1"], "id": f"nl-stb-2026-{number}"}
        dataset.records[copy["id"]] = copy
    build(dataset, tmp_path / "www/LexScope")
    page = open_page("dossiers.html")
    items = page.locator("#resultaten li")
    assert (found(page), items.count()) == (64, 50)
    more = page.get_by_role("button", name="Toon meer")
    more.click()
    assert items.count() == 64
    assert not more.is_visible()
    assert items.nth(50).locator("a").evaluate("link => link === document.activeElement")


def test_terug_van_een_dossier_naar_dezelfde_plek(open_page, dataset, site, tmp_path):
    for number in range(100, 230):
        copy = {**dataset.records["nl-stb-2026-1"], "id": f"nl-stb-2026-{number}"}
        dataset.records[copy["id"]] = copy
    build(dataset, tmp_path / "www/LexScope")
    page = open_page("dossiers.html?herkomst=nl")
    items = page.locator("#resultaten li")
    page.get_by_role("button", name="Toon meer").click()
    link = items.nth(80).locator("a")
    link.scroll_into_view_if_needed()
    position = page.evaluate("scrollY")
    assert position > 1000
    link.click()
    expect(page).to_have_url(re.compile("/dossier/"))
    page.go_back()
    expect(items).to_have_count(100)
    expect(page).to_have_url(f"{site}/dossiers.html?herkomst=nl")
    assert page.evaluate("scrollY") == pytest.approx(position, abs=2)
    expect(link).to_be_in_viewport()
    # Een andere keuze begint weer bovenaan de lijst, en terug toont weer honderd rijen.
    page.get_by_label("Type").select_option("amvb")
    expect(items).to_have_count(50)
    page.go_back()
    expect(items).to_have_count(100)


def test_tijdlijn_in_en_uitzoomen(open_page, site):
    page = open_page("tijdlijn.html")
    heading = page.locator("#periode")
    expect(heading).to_have_text("2026")
    page.get_by_role("button", name="Zoom uit").click()
    expect(heading).to_have_text("Alle jaren")
    page.get_by_role("button", name=re.compile("^2027: ")).click()
    expect(heading).to_have_text("2027")
    assert page.get_by_label("Jaar").input_value() == "2027"
    page.get_by_role("button", name=re.compile("^januari 2027: ")).click()
    expect(heading).to_have_text("januari 2027")
    expect(page).to_have_url(f"{site}/tijdlijn.html?periode=2027-01")
    assert found(page) == 31

    page.get_by_label("Herkomst").select_option("eu")
    assert found(page) == 0
    page.go_back()
    expect(page.locator("#aantal")).to_have_text(
        "31 datums: 0 geweest, 31 nog te komen, waarvan 1 verwacht"
    )
    page.go_back()
    expect(heading).to_have_text("2027")
    page.get_by_label("Huidige fase").select_option("verworpen")
    item = page.locator("#toekomst li")
    expect(item).to_have_count(1)
    item.get_by_role("link").click()
    expect(page).to_have_url(f"{site}/dossier/nl-36777.html")


@pytest.mark.parametrize("period", ["alles", "2026", "2027-01"])
def test_staven_tellen_op_tot_het_aantal_datums(open_page, period):
    page = open_page(f"tijdlijn.html?periode={period}")
    names = page.locator("#staven > * > .visually-hidden").all_inner_texts()
    parts = [[int(n) for n in re.findall(r"(?:: |Nederland |Unie )(\d+)", name)] for name in names]
    assert sum(total for total, _, _ in parts) == found(page) > 0
    assert all(total == dutch + european for total, dutch, european in parts)
    # De hoogste staaf vult de grafiek; de andere staan in verhouding.
    heights = page.locator("#staven .stack").evaluate_all(
        "stacks => stacks.map(s => [...s.querySelectorAll('.part')]"
        ".reduce((sum, part) => sum + parseFloat(part.style.height), 0))"
    )
    highest = max(total for total, _, _ in parts)
    assert heights == pytest.approx([100 * total / highest for total, _, _ in parts], abs=0.1)


def test_verwachte_en_vaste_datum_verschillen_in_woorden(open_page):
    page = open_page("tijdlijn.html?periode=2027-01")
    items = page.locator("#toekomst li")
    page.locator("#toekomst").get_by_role("button", name="Toon meer").click()
    page.locator("#toekomst").get_by_role("button", name="Toon meer").click()
    page.locator("#toekomst").get_by_role("button", name="Toon meer").click()
    assert items.filter(has_text="vastgestelde datum").count() == 30
    expect(items.filter(has_text="verwachte datum")).to_contain_text("Plenair debat")

    page = open_page("dossier/nl-36777.html")
    timeline = page.locator("section[aria-labelledby=tijdlijn] li")
    expect(timeline.filter(has_text="verwachte datum")).to_contain_text("20 januari 2027")
    expect(timeline.filter(has_text="Datum onbekend")).to_contain_text("Plenair debat")
    expect(page.locator(".status")).to_contain_text("Verworpen op 30 juni 2026")


def test_verwachte_datum_blijft_verwacht_als_die_voorbij_is(open_page, dataset, site, tmp_path):
    dataset.records["nl-36777"]["events"][-2]["date"] = "2026-12-01"
    build(dataset, tmp_path / "www/LexScope")
    page = open_page("tijdlijn.html?periode=2026-12")
    expect(page.locator("#verleden li")).to_contain_text("verwachte datum")


def test_nieuwe_pagina_gebruikt_geen_oude_zoekindex(open_page, dataset, tmp_path):
    page = open_page("dossiers.html?q=36777")
    link = page.locator("#resultaten h3 a")
    expect(link).not_to_have_text("Nieuwe titel")
    dataset.records["nl-36777"].update(title="Nieuwe titel", alternative_titles=[])
    build(dataset, tmp_path / "www/LexScope")
    page.goto(page.url)
    expect(link).to_have_text("Nieuwe titel")


def test_nieuwe_pagina_gebruikt_geen_oude_tijdlijn(open_page, dataset, tmp_path):
    page = open_page("tijdlijn.html?periode=2027-01&type=wet")
    items = page.locator("#toekomst li")
    expect(items.filter(has_text="Plenair debat")).to_have_count(1)
    dataset.records["nl-36777"]["events"][-2]["label"] = "Commissiedebat"
    build(dataset, tmp_path / "www/LexScope")
    page.goto(page.url)
    expect(items.filter(has_text="Commissiedebat")).to_have_count(1)


def test_nieuwe_scripts_werken_niet_samen_met_oude(open_page, dataset, tmp_path, monkeypatch):
    """Een vorige versie van gedeeld.js zit nog in de cache en mist wat dossiers.js nu gebruikt."""
    old = tmp_path / "oud"
    shutil.copytree(HERE, old)
    script = old / "static/gedeeld.js"
    text = script.read_text()
    script.write_text(text.replace("response[form]()", "response.json()"))
    assert script.read_text() != text
    with monkeypatch.context() as patch:
        patch.setattr("lexscope.site.build.HERE", old)
        build(dataset, tmp_path / "www/LexScope")
    page = open_page("tijdlijn.html")
    expect(page.locator("#aantal")).to_contain_text("datums")
    build(dataset, tmp_path / "www/LexScope")
    page.goto(page.url.replace("tijdlijn", "dossiers"))
    expect(page.locator("#aantal")).to_contain_text(re.compile(r"\d+ dossiers"))


def test_storing_bij_het_laden_wordt_gemeld(browser, site):
    page = browser.new_page()
    page.route("**/zoekindex.json*", lambda route: route.abort())
    page.goto(f"{site}/dossiers.html")
    expect(page.locator("#aantal")).to_contain_text("konden niet worden geladen")
    assert not page.locator("#filters").is_visible()
    page.get_by_role("link", name="alle dossiers").click()
    expect(page.get_by_role("heading", level=1)).to_have_text("Alle dossiers")
    page.close()


def choose(page, *names):
    """Zet vinkjes op Mijn overzicht. De keuze staat open zolang er nog niets is gekozen."""
    if not page.locator("#aanpassen").evaluate("item => item.open"):
        page.locator("#aanpassen summary").click()
    for name in names:
        page.get_by_role("checkbox", name=name, exact=True).click()


def kept(page):
    return page.evaluate("localStorage.getItem('lexscope-overzicht')")


def upload(page, text, name="keuze.json"):
    file = {"name": name, "mimeType": "application/json", "buffer": text.encode()}
    page.get_by_label("Eerder gedownloade keuze").set_input_files(file)


CHOICE = {"sector": ["automotive"], "herkomst": ["eu"], "type": ["richtlijn", "verordening"]}
AUTOMOTIVE = "Automotive en voertuigindustrie"


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("size", SIZES)
def test_mijn_overzicht_met_keuze_is_toegankelijk_en_past(open_page, size, scheme):
    page = open_page("mijn.html", size, scheme)
    choose(page, "Nederland", AUTOMOTIVE, "AMvB")
    upload(page, '{"sector": ["automotive"], "type": ["iets"]}')
    expect(page.locator("#melding")).to_contain_text("niet overgenomen")
    check_page(page)
    page.reload()
    expect(page.locator("#aantal")).to_contain_text("past bij je keuze")
    check_page(page)


def test_mijn_overzicht_toont_wat_bij_de_keuze_hoort(open_page, dataset):
    page = open_page("mijn.html")
    expect(page.locator("#aantal")).to_contain_text("Kies een sector, herkomst of type")
    assert not page.locator("#recent, #komend, #lopend").filter(visible=True).count()
    assert not page.get_by_role("button", name="keuze").count()
    choose(page, "Nederland")
    expected = [item for item in dataset.records.values() if item["origin"] == "nl"]
    expect(page.locator("#aantal")).to_have_text(f"{len(expected)} dossiers passen bij je keuze.")
    # Binnen een groep telt elke keuze mee, tussen groepen moet alles passen.
    choose(page, "Wet", "AMvB")
    kinds = [item for item in expected if item["kind"] in ("wet", "amvb")]
    expect(page.locator("#aantal")).to_have_text(f"{len(kinds)} dossiers passen bij je keuze.")

    while page.locator("#komend button").is_visible():
        page.locator("#komend button").click()
    ahead = page.locator("#komend li")
    expect(ahead.filter(has_text="Plenair debat")).to_contain_text("verwachte datum")
    assert not page.locator("#komend li .tag.eu").count()
    running = page.locator("#lopend")
    expect(running.locator("li")).to_have_count(1)
    expect(running).to_contain_text("Wet vereenvoudiging partnerbegrip toeslagen")
    expect(running).to_contain_text("nog zonder bevestigde publicatie")
    choose(page, "Nederland", "Wet", "AMvB", "Richtlijn")
    expect(page.locator("#aantal")).to_have_text("1 dossier past bij je keuze.")
    choose(page, "Nederland")
    expect(page.locator("#aantal")).to_have_text("Geen dossiers bij deze keuze.")
    assert not page.locator("#recent, #komend, #lopend").filter(visible=True).count()


def test_mijn_overzicht_is_eerlijk_over_sectoren(open_page):
    page = open_page("mijn.html")
    note = page.locator("#sector-uitleg")
    choose(page, "Nederland")
    assert note.inner_text().strip() == ""
    choose(page, "Nederland", AUTOMOTIVE)
    expect(note).to_contain_text("niet volledig", use_inner_text=True)
    expect(note).to_contain_text(f"{AUTOMOTIVE}. Geen Nederlandse dossiers", use_inner_text=True)
    assert "Geen Europese" not in note.inner_text()
    choose(page, "Europese Unie")
    assert "Geen Nederlandse" not in note.inner_text()
    choose(page, "Geen sector bekend")
    expect(note).to_contain_text("kunnen wel een sector raken", use_inner_text=True)


def test_mijn_overzicht_laat_begrotingswetten_weg(open_page, with_budgets, dataset):
    page = open_page("mijn.html")
    assert not page.get_by_role("checkbox", name="Begrotingswet", include_hidden=True).count()
    others = [r for r in dataset.records.values() if r["kind"] != "begrotingswet"]
    choose(page, "Nederland")
    expected = sum(item["origin"] == "nl" for item in others)
    expect(page.locator("#aantal")).to_have_text(f"{expected} dossiers passen bij je keuze.")
    for section in ("recent", "komend", "lopend"):
        while page.locator(f"#{section} button").is_visible():
            page.locator(f"#{section} button").click()
    assert not page.locator('main a[href*="36800"]').count()
    # De sector heeft alleen Nederlandse begrotingswetten, en die staan hier niet.
    choose(page, "Nederland", "Zorg en gezondheidszorg")
    expect(page.locator("#aantal")).to_have_text("Geen dossiers bij deze keuze.")
    note = page.locator("#sector-uitleg")
    expect(note).to_contain_text("Geen Nederlandse dossiers", use_inner_text=True)
    # Een keuze voor dit type kan in een bestand staan, maar bestaat hier niet.
    upload(page, '{"herkomst": ["eu"], "type": ["begrotingswet"]}')
    expect(page.locator("#melding")).to_contain_text("1 waarde uit het bestand kent LexScope niet")
    assert kept(page) == '{"herkomst":["eu"]}'


def test_keuze_blijft_alleen_in_de_browser(browser, site):
    """De aanvragen verraden niet wat, en ook niet dat er iets is gekozen."""
    context = browser.new_context(accept_downloads=True)
    sent = []

    def record(item):
        sent.append((item.method, item.url, item.post_data, item.headers.get("referer")))

    context.on("request", record)

    def visit(page):
        sent.clear()
        page.goto(f"{site}/mijn.html", wait_until="networkidle")
        return sorted(sent, key=str)

    page = context.new_page()
    empty = visit(page)
    choose(page, AUTOMOTIVE, "Europese Unie", "Richtlijn")
    page.get_by_role("checkbox", name="Richtlijn").press("Enter")
    page.get_by_text("Bewaren of terugzetten").click()
    with page.expect_download():
        page.get_by_role("button", name="Download je keuze").click()
    upload(page, json.dumps(CHOICE))
    expect(page.locator("#melding")).to_contain_text("overgenomen")
    page.wait_for_load_state("networkidle")
    # Een gemaakt bestand heeft een adres in de browser zelf.
    assert sorted((item for item in sent if not item[1].startswith("blob:")), key=str) == empty
    assert page.url == f"{site}/mijn.html"
    # Een nieuw venster met dezelfde keuze, want bij een tweede bezoek komt een deel uit de browser.
    chosen = browser.new_context(storage_state=context.storage_state())
    chosen.on("request", record)
    assert visit(chosen.new_page()) == empty
    expect(chosen.pages[0].locator("#gekozen li").first).to_be_visible()
    chosen.close()
    assert {method for method, *_ in empty} == {"GET"}
    choose(page, AUTOMOTIVE)
    page.locator("#komend a, #lopend a, #recent a").first.click()
    page.wait_for_load_state("networkidle")
    address = re.compile(r"automotive|richtlijn|herkomst|sector=", re.IGNORECASE)
    assert not [item for item in sent if address.search(str(item[1:]))]
    assert not [item for item in sent if item[3] or not item[1].startswith((site, "blob:"))]
    assert context.cookies() == []
    context.close()


def test_keuze_komt_terug_en_is_te_wissen(open_page):
    page = open_page("mijn.html")
    choose(page, AUTOMOTIVE, "Europese Unie")
    assert json.loads(kept(page)) == {"sector": ["automotive"], "herkomst": ["eu"]}
    page.reload()
    expect(page.locator("#gekozen li")).to_have_text([AUTOMOTIVE, "Europese Unie"])
    expect(page.locator("#aantal")).to_contain_text("bij je keuze")
    assert not page.get_by_role("checkbox").count()  # Ingeklapt, want er is al gekozen.
    page.get_by_role("button", name="Wis je keuze").click()
    expect(page.locator("#melding")).to_have_text("Je keuze is gewist.")
    expect(page.get_by_role("heading", name="Je keuze")).to_be_focused()
    assert kept(page) is None
    assert not page.locator("#gekozen li").count()
    page.reload()
    expect(page.locator("#aantal")).to_contain_text("Kies een sector")
    assert not page.get_by_role("checkbox", checked=True).count()


def test_keuze_heen_en_terug_via_een_bestand(open_page, tmp_path):
    page = open_page("mijn.html")
    choose(page, AUTOMOTIVE, "Europese Unie", "Verordening", "Richtlijn")
    page.get_by_text("Bewaren of terugzetten").click()
    with page.expect_download() as download:
        page.get_by_role("button", name="Download je keuze").click()
    assert download.value.suggested_filename == "lexscope-mijn-overzicht.json"
    download.value.save_as(tmp_path / "keuze.json")
    choice = json.loads((tmp_path / "keuze.json").read_text("utf-8"))
    assert {name: sorted(values) for name, values in choice.items()} == CHOICE

    other = open_page("mijn.html", "mobiel")
    choose(other, "Nederland")
    other.get_by_label("Eerder gedownloade keuze").set_input_files(tmp_path / "keuze.json")
    expect(other.locator("#melding")).to_have_text("Je keuze uit het bestand is overgenomen.")
    assert json.loads(kept(other)) == choice
    # Hetzelfde bestand kan nog een keer.
    other.get_by_role("button", name="Wis je keuze").click()
    other.get_by_label("Eerder gedownloade keuze").set_input_files(tmp_path / "keuze.json")
    expect(other.locator("#melding")).to_contain_text("overgenomen")
    assert json.loads(kept(other)) == choice


def test_vreemd_bestand_neemt_alleen_bekende_waarden_over(open_page):
    page = open_page("mijn.html")
    odd = {"sector": ["automotive", HOSTILE, 3, None], "__proto__": ["x"], "thema": "donker"}
    upload(page, json.dumps(odd | {"type": "richtlijn", "herkomst": ["eu", "EU"]}))
    notice = page.locator("#melding")
    expect(notice).to_contain_text("Je keuze uit het bestand is overgenomen.")
    # Drie waarden bij sector, één bij herkomst, en drie onderdelen die geen lijst of naam hebben.
    expect(notice).to_contain_text("7 waarden uit het bestand kent LexScope niet")
    assert json.loads(kept(page)) == {"sector": ["automotive"], "herkomst": ["eu"]}
    assert page.evaluate("localStorage.getItem('thema')") is None
    assert page.locator("main img, main b").count() == 0
    upload(page, '{"sector": ["zorg", "bestaat-niet"]}')
    expect(notice).to_contain_text("1 waarde uit het bestand kent LexScope niet")
    assert json.loads(kept(page)) == {"sector": ["zorg"]}


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("geen json", "geen keuze die LexScope kent"),
        ("null", "geen keuze die LexScope kent"),
        ('"sector"', "geen keuze die LexScope kent"),
        ("[" * 9000, "geen keuze die LexScope kent"),
        ('{"sector": []}', "geen keuze die LexScope kent"),
        ('{"sector": ["bestaat-niet"]}', "geen keuze die LexScope kent"),
        ('{"sector": ["automotive"]}' + " " * 10_000, "te groot"),
    ],
)
def test_onbruikbaar_bestand_verandert_niets(open_page, text, reason):
    page = open_page("mijn.html")
    choose(page, "Nederland")
    before = kept(page)
    upload(page, text)
    expect(page.locator("#melding")).to_contain_text(reason)
    expect(page.locator("#melding")).to_contain_text("Er is niets veranderd.")
    assert kept(page) == before
    expect(page.get_by_role("checkbox", name="Nederland")).to_be_checked()


@pytest.mark.parametrize(
    "broken",
    [
        "Object.defineProperty(window, 'localStorage', { get() { throw new Error('dicht') } })",
        "Storage.prototype.setItem = () => { throw new Error('vol') }",
    ],
)
def test_zonder_opslag_werkt_de_pagina_en_zegt_ze_dat(browser, site, broken):
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.add_init_script(broken)
    page.goto(f"{site}/mijn.html")
    choose(page, AUTOMOTIVE)
    expect(page.locator("#niet-bewaard")).to_contain_text("Je browser bewaart je keuze niet.")
    expect(page.locator("#niet-bewaard")).to_be_visible()
    expect(page.locator("#aantal")).to_have_text("1 dossier past bij je keuze.")
    page.get_by_text("Bewaren of terugzetten").click()
    with page.expect_download():
        page.get_by_role("button", name="Download je keuze").click()
    page.get_by_role("button", name="Wis je keuze").click()
    expect(page.locator("#aantal")).to_contain_text("Kies een sector")
    page.close()
    assert errors == []


@pytest.mark.parametrize(
    ("stored", "after", "message"),
    [
        ("kapot", None, "De bewaarde keuze was niet te lezen"),
        ('{"sector": ["oud"]}', None, "De bewaarde keuze was niet te lezen"),
        ('{"type": ["begrotingswet"]}', None, "De bewaarde keuze was niet te lezen"),
        ('{"sector": ["oud", "zorg"]}', '{"sector":["zorg"]}', "1 waarde uit je bewaarde keuze"),
    ],
)
def test_bewaarde_keuze_die_niet_meer_klopt(open_page, stored, after, message):
    page = open_page("mijn.html")
    page.evaluate("text => localStorage.setItem('lexscope-overzicht', text)", stored)
    page.reload()
    expect(page.locator("#melding")).to_contain_text(message)
    assert kept(page) == after


def test_mijn_overzicht_zonder_javascript_en_bij_een_storing(browser, open_page, site):
    page = open_page("mijn.html", java_script_enabled=False)
    expect(page.locator("main")).to_contain_text("werkt alleen met JavaScript", use_inner_text=True)
    assert (
        not page.locator("main button, main input, main summary, main h2")
        .filter(visible=True)
        .count()
    )
    page = browser.new_page()
    page.route("**/tijdlijn.json*", lambda route: route.abort())
    page.goto(f"{site}/mijn.html")
    expect(page.locator("#aantal")).to_contain_text("konden niet worden geladen")
    choose(page, "Nederland")  # De keuze zelf blijft te wijzigen en te wissen.
    page.get_by_role("button", name="Wis je keuze").click()
    assert kept(page) is None
    expect(page.locator("#aantal")).to_contain_text("konden niet worden geladen")
    page.close()


def test_keuze_gaat_mee_naar_een_ander_tabblad(open_page, site):
    """Een klik in het ene tabblad mag de keuze uit het andere niet stil weggooien."""
    first = open_page("mijn.html")
    first.context.add_init_script(
        "window.writes = 0; for (const name of ['setItem', 'removeItem', 'clear']) {"
        " const real = Storage.prototype[name];"
        " Storage.prototype[name] = function (...all) { writes += 1;"
        " return real.apply(this, all) } }"
    )
    first.reload()
    second = first.context.new_page()
    second.goto(f"{site}/mijn.html")
    choose(first, AUTOMOTIVE)
    expect(second.locator("#gekozen li")).to_have_text([AUTOMOTIVE])
    expect(second.locator("#melding")).to_have_text(
        "Je keuze is elders aangepast en hier overgenomen."
    )
    expect(second.locator("#aantal")).to_have_text("1 dossier past bij je keuze.")
    assert second.evaluate("writes") == 0
    choose(second, "Nederland")
    expect(first.locator("#gekozen li")).to_have_text([AUTOMOTIVE, "Nederland"])
    assert json.loads(kept(first)) == {"sector": ["automotive"], "herkomst": ["nl"]}
    assert (first.evaluate("writes"), second.evaluate("writes")) == (1, 1)
    # Een ander onderdeel van de opslag hoort hier niet bij.
    choose(first, "Wet")
    second.evaluate("document.getElementById('melding').textContent = ''")
    first.get_by_role("button", name="thema").click()
    first.get_by_role("button", name="Wis je keuze").click()
    expect(second.locator("#melding")).to_have_text("Je keuze is elders gewist.")
    expect(second.locator("#gekozen li")).to_have_count(0)
    # Alles wissen heeft geen sleutel.
    choose(first, "Nederland")
    expect(second.locator("#gekozen li")).to_have_text(["Nederland"])
    first.evaluate("localStorage.clear()")
    expect(second.locator("#gekozen li")).to_have_count(0)
    assert second.evaluate("writes") == 1


def test_teruggehaalde_pagina_toont_de_nieuwste_keuze(open_page):
    """Met de terugknop kan de browser de pagina laten zien zoals zij was."""
    page = open_page("mijn.html")
    choose(page, AUTOMOTIVE)
    back = "dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true }))"
    page.evaluate(back)
    expect(page.locator("#melding")).to_have_text("")
    page.evaluate("""localStorage.setItem('lexscope-overzicht', '{"herkomst":["eu"]}')""")
    page.evaluate(back)
    expect(page.locator("#gekozen li")).to_have_text(["Europese Unie"])
    expect(page.locator("#melding")).to_contain_text("elders aangepast")


def test_tip_over_voorstellen_alleen_als_die_klopt(open_page):
    page = open_page("mijn.html")
    note = page.locator("#sector-uitleg")
    tip, incomplete = "Kies ook “Geen sector bekend”", "Dit overzicht is niet volledig."

    def shows(text):
        return text in note.inner_text()

    choose(page, AUTOMOTIVE)
    assert shows(tip) and shows(incomplete)
    choose(page, "AMvB")  # Een AMvB staat pas vanaf haar publicatie in de bron.
    assert not shows(tip)
    choose(page, "Wet")
    assert shows(tip)
    choose(page, "AMvB", "Wet", "Europese Unie")
    assert not shows(tip)
    choose(page, "Nederland")
    assert shows(tip)
    choose(page, "Geen sector bekend")
    assert not shows(tip) and shows(incomplete)
    for box in page.locator("fieldset[data-groep=sector] input").all():
        box.check()
    assert not shows(tip) and not shows(incomplete)
    choose(page, "Geen sector bekend")
    assert shows(tip) and shows(incomplete)


@pytest.mark.parametrize("broken", ["setItem", "removeItem"])
def test_oude_keuze_die_blijft_staan_wordt_gemeld(open_page, broken):
    page = open_page("mijn.html")
    choose(page, "Nederland")
    page.evaluate(f"() => {{ Storage.prototype.{broken} = () => {{ throw new Error('vol') }} }}")
    warning = page.locator("#niet-bewaard")
    if broken == "setItem":
        choose(page, AUTOMOTIVE)
        expect(warning).to_have_text(
            "Je browser kon deze keuze niet bewaren. "
            "Bij een volgend bezoek staat je vorige keuze er weer."
        )
        # De keuze op het scherm blijft staan, ook als de browser de pagina terughaalt.
        page.evaluate("dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true }))")
        expect(page.locator("#gekozen li")).to_have_count(2)
    else:
        page.get_by_role("button", name="Wis je keuze").click()
        expect(warning).to_have_text(
            "Je browser kon je bewaarde keuze niet wissen. "
            "Bij een volgend bezoek staat die er weer."
        )
        expect(page.locator("#melding")).to_have_text("Alle vinkjes staan uit.")
    expect(warning).to_be_visible()
    assert json.loads(kept(page)) == {"herkomst": ["nl"]}


def test_onleesbare_keuze_die_blijft_staan_heet_niet_gewist(open_page):
    page = open_page("mijn.html")
    page.evaluate("localStorage.setItem('lexscope-overzicht', 'kapot')")
    page.add_init_script("Storage.prototype.removeItem = () => { throw new Error('vast') }")
    page.reload()
    expect(page.locator("#melding")).to_have_text("De bewaarde keuze was niet te lezen.")
    expect(page.locator("#niet-bewaard")).to_contain_text("niet wissen")
    assert kept(page) == "kapot"


def test_na_wissen_staat_de_keuzelijst_open(open_page):
    page = open_page("mijn.html")
    choose(page, "Nederland")
    page.reload()
    assert not page.get_by_role("checkbox").count()
    page.get_by_role("button", name="Wis je keuze").click()
    expect(page.get_by_role("checkbox", name="Nederland")).to_be_visible()


def test_actieve_dossiers_zijn_die_van_het_dashboard(open_page):
    page = open_page("mijn.html")
    choose(page, "Nederland", "Europese Unie")
    active = page.get_by_role("region", name="Actieve dossiers")
    total = open_page().locator(".figures > div", has_text="Actief").locator(".value").inner_text()
    expect(active.locator(".note")).to_have_text(
        f"{total} dossiers, nog zonder bevestigde publicatie."
    )
    assert "voorstellen" not in page.locator("#lopend").inner_text().lower()


def test_privacy_noemt_wie_de_keuze_kan_lezen(open_page):
    page = open_page("mijn.html")
    note = page.locator("#keuze > .note").first
    expect(note).not_to_contain_text("alleen in deze browser")
    note.get_by_role("link").click()
    expect(page).to_have_url(re.compile(r"/over\.html#privacy$"))
    expect(page.locator("#privacy + p")).to_contain_text(
        "Andere websites op hetzelfde adres (dalust.github.io) kunnen deze keuzes wel lezen."
    )


def test_scripts_vergeten_geen_vaste_tekst(open_page, dataset, tmp_path):
    """Ook wat de scripts neerzetten, komt in een namaaktaal zonder letters op de pagina."""
    build(dataset, tmp_path / "www/LexScope", PSEUDO)
    for name in (*PAGES, "dossiers.html?fase=x", "tijdlijn.html?periode=x"):
        page = open_page(name)
        if name == "mijn.html":
            page.locator("#aanpassen input").first.check()
            page.locator("#aanpassen input[value=eu]").check()
            page.locator("#aanpassen input[value=nl]").check()
        assert forgotten(page.content(), data_of(dataset)) == set(), name


def test_maanden_hebben_de_gebruikelijke_afkorting(open_page):
    ticks = open_page("tijdlijn.html").locator("#staven .tick").all_inner_texts()
    assert ticks == "jan feb mrt apr mei jun jul aug sep okt nov dec".split()


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("size", SIZES)
def test_meldingen_bij_een_geblokkeerde_run(open_page, dataset, site, tmp_path, size, scheme):
    error = {"time": "2026-12-25T04:00:00+00:00", "kind": "storing", "message": "x" * 200}
    for source in dataset.sources.values():
        source["last_attempt"] = "2026-12-25T04:00:00+00:00"
    dataset.sources["officiele-publicaties"].update(status="storing", last_error=error)
    dataset.sources["bwb"].update(status="overgeslagen", last_error=error)
    build(dataset, tmp_path / "www/LexScope")
    page = open_page("index.html", size, scheme)
    assert page.get_by_text("Je ziet de vorige versie").is_visible()
    check_page(page)
    page.get_by_role("link", name="Bekijk de toestand van de bronnen").click()
    expect(page.get_by_role("heading", level=1)).to_have_text("Bronnen")
    assert page.get_by_text("Je ziet de vorige versie").is_visible()
    check_page(page)


@pytest.mark.parametrize(
    ("moment", "silent"), [("2026-12-26T03:00Z", False), ("2026-12-26T05:00Z", True)]
)
def test_melding_als_de_dagelijkse_controle_stilligt(browser, site, moment, silent):
    page = browser.new_page()
    page.clock.set_fixed_time(moment)
    for name in ("bronnen.html", "index.html"):
        page.goto(f"{site}/{name}")
        assert page.get_by_text("De dagelijkse controle staat stil").is_visible() == silent
    page.close()


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_taalkeuze_houdt_filters_plek_en_thema(open_page, site, scheme):
    page = open_page("dossiers.html?herkomst=nl", scheme=scheme)
    page.get_by_role("button", name="thema").click()
    theme = page.evaluate("document.documentElement.dataset.theme")
    page.get_by_label("Zoek op titel of nummer").fill("onderwijs")
    expect(page).to_have_url(re.compile("q=onderwijs"))
    page.get_by_label("Type").select_option("wet")
    count = found(page)
    page.get_by_role("link", name="English").click()
    expect(page).to_have_url(f"{site}/en/dossiers.html?q=onderwijs&herkomst=nl&type=wet")
    expect(page.locator("#aantal")).to_have_text(re.compile(r"\d+ dossiers?"))
    assert found(page) == count > 0
    assert page.evaluate("document.documentElement.dataset.theme") == theme
    expect(page.get_by_label("Type")).to_have_value("wet")
    page.get_by_role("link", name="Nederlands").click()
    expect(page).to_have_url(f"{site}/dossiers.html?q=onderwijs&herkomst=nl&type=wet")

    page = open_page("dossier/nl-36777.html#documenten")
    page.get_by_role("link", name="English").focus()
    page.keyboard.press("Enter")
    expect(page).to_have_url(f"{site}/en/dossier/nl-36777.html#documenten")


def test_taalkeuze_in_een_nieuw_tabblad_en_zonder_javascript(open_page, site):
    page = open_page("dossiers.html?herkomst=eu")
    with page.context.expect_page() as opened:
        page.get_by_role("link", name="English").click(button="middle")
    expect(opened.value).to_have_url(f"{site}/en/dossiers.html?herkomst=eu")
    # Met de menutoets komt er geen klik aan te pas.
    page = open_page("dossiers.html?herkomst=nl")
    choice = page.get_by_role("link", name="English")
    choice.dispatch_event("contextmenu")
    expect(choice).to_have_attribute("href", f"{site}/en/dossiers.html?herkomst=nl")
    page = open_page("dossier/nl-36777.html", java_script_enabled=False)
    page.get_by_role("link", name="English").click()
    expect(page).to_have_url(f"{site}/en/dossier/nl-36777.html")
    page.get_by_role("link", name="Nederlands").click()
    expect(page).to_have_url(f"{site}/dossier/nl-36777.html")


def test_mijn_overzicht_geldt_in_beide_talen_en_staat_niet_in_het_adres(open_page, site):
    page = open_page("mijn.html")
    choose(page, "Europese Unie", "Verordening")
    expect(page.locator("#gekozen li")).to_have_count(2)
    links = "all => all.map((link) => link.pathname.split('/dossier/')[1])"
    listed = page.locator("main section h3 a").evaluate_all(links)
    choice = kept(page)
    page.get_by_role("link", name="English").click()
    expect(page).to_have_url(f"{site}/en/mijn.html")
    expect(page.locator("#gekozen li")).to_have_count(2)
    expect(page.locator("main section h3 a")).to_have_count(len(listed))
    assert page.locator("main section h3 a").evaluate_all(links) == listed != []
    assert kept(page) == choice


@pytest.mark.parametrize(
    "query", ["", "?q=36777", "?q=2025/0002/COD", "?sector=onbekend&herkomst=nl", "?type=amvb"]
)
def test_dezelfde_zoekvraag_geeft_in_het_engels_dezelfde_dossiers(open_page, query):
    names = shown(open_page(f"dossiers.html{query}"))
    assert shown(open_page(f"en/dossiers.html{query}")) == names != []


def test_zoeken_in_het_engels_vindt_de_titel_in_de_taal_van_de_bron(open_page):
    english = open_page("en/dossiers.html?q=proposal+for+a+regulation")
    assert shown(english) == ["eu-2025-0002-cod"]
    assert english.locator("#resultaten h3 a").get_attribute("lang") is None
    dutch = open_page("en/dossiers.html?q=vrij+en+veilig+onderwijs")
    assert shown(dutch) == ["nl-36777"]
    assert dutch.locator("#resultaten h3 a").get_attribute("lang") == "nl"
    script = "async (path) => (await import(path)).number(1312)"
    assert english.evaluate(script, "/LexScope/en/static/gedeeld.js") == "1,312"


def test_script_zet_de_taal_bij_een_nederlandse_naam(open_page):
    page = open_page("en/tijdlijn.html")
    script = """async (path) => {
      const { datesOf } = await import(path);
      const timeline = { dossiers: ["a"], namen: ["Stap", "Step"], nederlands: [0],
                         gebeurtenissen: [["2026-01-01", 0, 0, 0], ["2026-01-02", 0, 1, 0]] };
      const found = datesOf([{ id: "a" }], timeline, "2026-12-01");
      return found.map(({ name }) => name.outerHTML ?? name);
    }"""
    names = page.evaluate(script, "/LexScope/en/static/gedeeld.js")
    assert names == ['<span lang="nl">Stap</span>', "Step"]


def test_export_van_de_engelse_pagina_is_die_van_de_nederlandse(open_page):
    files = []
    for name in ("dossiers.html?herkomst=eu", "en/dossiers.html?herkomst=eu"):
        files.append(exported(open_page(name)))
    assert files[0] == files[1]


@pytest.fixture
def older(dataset):
    """Vijf oudere dossiers, waarvan twee begrotingswetten. Vraag dit vóór `open_page`."""
    add_older(dataset.records)
    directive = dataset.records["eu-32023R0009"]
    directive.update(kind="verordening", title="Verordening van toen " * 9, eurovoc=["4654"])
    dataset.records["nl-stb-2023-7"]["subjects"] = ["Verkeer | Weg"]


OLDER_PAGES = tuple(
    f"{folder}{name}"
    for folder in ("", "en/")
    for name in (
        *("dossiers.html", "dossiers.html?ouder=ja", "dossiers.html?q=bestaat-niet&ouder=ja"),
        *("tijdlijn.html", "tijdlijn.html?ouder=ja", "alle-dossiers.html"),
        "alle-dossiers-2023.html",
    )
)
RECENT_ONLY = "Je ziet dossiers die nog lopen of waarin de laatste 24 maanden iets gebeurde."
ALSO_OLDER = "Er zijn ook 3 oudere, afgeronde dossiers."


def older_box(page):
    return page.get_by_role("checkbox", name="Toon die ook")


def older_text(page):
    """Wat er bij de resultaten over oudere dossiers staat, zonder het vakje."""
    lines = page.locator("#ouder").inner_text().replace("Toon die ook", "").split("\n")
    return [line.strip() for line in lines if line.strip()]


def whole(dataset, out, monkeypatch):
    """Dezelfde website zonder splitsing, zoals ze was."""
    with monkeypatch.context() as patch:
        patch.setattr(figures, "older", lambda record, today: False)
        build(dataset, out)


@pytest.mark.parametrize(("size", "scheme"), [("mobiel", "dark"), ("desktop", "light")])
@pytest.mark.parametrize("name", OLDER_PAGES)
def test_oudere_dossiers_toegankelijk_en_passend(older, open_page, name, size, scheme):
    check_page(open_page(name, size, scheme))


@pytest.mark.parametrize("reading", READING)
def test_oudere_dossiers_passen_met_aangepaste_tekst(older, browser, site, reading):
    width, style = READING[reading]
    page = browser.new_page(viewport={"width": width, "height": 800}, bypass_csp=True)
    for name in OLDER_PAGES:
        page.goto(f"{site}/{name}")
        if "alle" not in name:
            expect(page.locator("#ouder")).to_be_visible()
        page.add_style_tag(content=style)
        for _ in folded_and_open(page):
            assert page.evaluate(OVERFLOWING) == [], name
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), name
    page.close()


def test_oudere_dossiers_vergeten_geen_vaste_tekst(older, open_page, dataset, tmp_path):
    build(dataset, tmp_path / "www/LexScope", PSEUDO)
    for name in OLDER_PAGES[:7]:
        assert forgotten(open_page(name).content(), data_of(dataset)) == set(), name


@pytest.mark.parametrize("name", OLDER_PAGES)
def test_meting_telt_ook_wat_de_browser_voor_oudere_dossiers_ophaalt(
    older, browser, site, tmp_path, name
):
    page = browser.new_page()
    loaded = set()
    page.on("response", lambda response: loaded.add(plain(response.url, site)))
    page.goto(f"{site}/{name}", wait_until="networkidle")
    page.close()
    loaded -= ICON
    name, _, query = name.partition("?")
    asked = {"searching": "q=" in query, "older": "ouder=ja" in query}
    assert loaded == size.fetched(tmp_path / "www/LexScope", name, **asked)


@pytest.mark.parametrize("folder", ["", "en/"])
def test_oudere_bestanden_komen_pas_als_iemand_erom_vraagt(older, open_page, site, folder):
    loaded = []
    page = open_page(f"{folder}dossiers.html")
    page.on("request", lambda request: loaded.append(plain(request.url, site)))
    old = lambda: sorted(name for name in loaded if "ouder" in name)  # noqa: E731
    for name in ("mijn.html", "tijdlijn.html", "dossiers.html?q=toen"):
        page.goto(f"{site}/{folder}{name}", wait_until="networkidle")
    assert old() == []
    # De zoektekst van de oudere alleen bij een zoekvraag, en alles één keer.
    page.goto(f"{site}/{folder}dossiers.html", wait_until="networkidle")
    box = page.locator("#ouder input")
    for _ in range(3):
        box.click()
    settled(page)
    assert old() == [f"{folder}zoekindex-ouder.json"]
    page.get_by_role("searchbox").fill("toen")
    expect(page.locator("#aantal")).to_have_text("2 dossiers")
    assert old() == [f"{folder}zoekindex-ouder.json", f"{folder}zoektekst-ouder.json"]


def test_oudere_dossiers_aan_en_uit(older, open_page, dataset, site):
    page = open_page("dossiers.html")
    current = shown(page)
    assert older_text(page) == [ALSO_OLDER, RECENT_ONLY] and not OLD & set(current)
    box = older_box(page)
    expect(box).to_have_accessible_description(ALSO_OLDER)
    box.focus()
    page.keyboard.press("Space")
    expect(page).to_have_url(f"{site}/dossiers.html?ouder=ja")
    expect(box).to_be_focused()
    assert older_text(page) == [ALSO_OLDER]
    budgets = {name for name in OLD if "36400" in name}
    assert set(shown(page)) == {*current, *OLD} - budgets and found(page) == len(current) + 3

    page.get_by_label("Herkomst").select_option("eu")
    expect(page).to_have_url(f"{site}/dossiers.html?herkomst=eu&ouder=ja")
    assert "eu-32023R0009" in shown(page)
    page.go_back()
    page.go_back()
    expect(page).to_have_url(f"{site}/dossiers.html")
    expect(box).not_to_be_checked()
    assert shown(page) == current and older_text(page) == [ALSO_OLDER, RECENT_ONLY]
    page.go_forward()
    expect(box).to_be_checked()
    assert found(page) == len(current) + 3
    page.reload()
    expect(box).to_be_checked()
    assert found(page) == len(current) + 3
    page.get_by_role("button", name="Wis filters").click()
    expect(page).to_have_url(f"{site}/dossiers.html")
    expect(box).not_to_be_checked()
    assert found(page) == len(current)


@pytest.mark.parametrize("folder", ["", "en/"])
@pytest.mark.parametrize(
    "query",
    [
        *("", "q=toen", "q=besluit", "q=bestaat-niet", "q=oud-nl", "q=e&herkomst=nl"),
        *("jaar=2023", "type=begrotingswet", "sector=mobiliteit", "q=begroting"),
    ],
)
def test_met_oudere_is_de_lijst_die_van_voor_de_splitsing(
    older, open_page, dataset, tmp_path, monkeypatch, folder, query
):
    def everything(address):
        page = open_page(address)
        rows = shown(page)
        parts = ("#aantal", "#begrotingen", "#exporteer")
        return rows, [page.locator(name).text_content() for name in parts]

    split = everything(f"{folder}dossiers.html?{query}&ouder=ja")
    whole(dataset, tmp_path / "www/LexScope", monkeypatch)
    assert everything(f"{folder}dossiers.html?{query}") == split


def test_de_zinnen_over_oudere_staan_er_altijd(older, open_page):
    page = open_page("dossiers.html?q=bestaat-niet")
    expect(page.locator("#aantal")).to_contain_text("Geen dossiers gevonden")
    assert older_text(page) == [ALSO_OLDER, RECENT_ONLY]
    # Het aantal volgt de filters niet. Alleen begrotingswetten hebben een eigen aantal.
    page.get_by_label("Herkomst").select_option("eu")
    assert older_text(page) == [ALSO_OLDER, RECENT_ONLY]
    page.get_by_label("Type").select_option("begrotingswet")
    budgets = "Er zijn ook 2 oudere, afgeronde dossiers."
    assert older_text(page) == [budgets, RECENT_ONLY]
    page.goto(page.url.partition("?")[0] + "?type=begrotingswet&ouder=ja")
    assert found(page) == 2
    assert older_text(page) == [budgets]


def test_zoeken_meldt_oudere_begrotingswetten_pas_als_die_meedoen(older, open_page):
    page = open_page("dossiers.html?q=begroting+vijf")
    expect(page.locator("#begrotingen")).to_be_empty()
    older_box(page).click()
    expect(page.locator("#begrotingen")).to_contain_text("Wel 1 begrotingswet gevonden.")
    page.get_by_role("button", name=SHOW_BUDGETS).click()
    expect(page.locator("#resultaten li a")).to_be_focused()
    assert shown(page) == ["nl-36400-V"]


def test_een_of_geen_ouder_dossier(older, open_page, dataset, site, tmp_path):
    for name in ("nl-stb-2023-7", "nl-stb-2024-8"):
        del dataset.records[name]
    build(dataset, tmp_path / "www/LexScope")
    one = "Er is ook 1 ouder, afgerond dossier."
    for name in ("dossiers.html", "tijdlijn.html"):
        assert older_text(open_page(name)) == [one, RECENT_ONLY]
    english = open_page("en/dossiers.html").locator("#ouder").inner_text()
    assert english.startswith("There is also 1 older, closed dossier.")
    # Zijn alleen begrotingswetten ouder, dan is de gewone lijst volledig.
    del dataset.records["eu-32023R0009"]
    build(dataset, tmp_path / "www/LexScope")
    page = open_page("dossiers.html")
    expect(page.locator("#ouder")).to_be_hidden()
    page.get_by_label("Type").select_option("begrotingswet")
    expect(page.locator("#ouder")).to_be_visible()
    # Een zoekvraag kan over zo'n begrotingswet gaan. Dan is de lijst niet volledig.
    page.get_by_role("button", name="Wis filters").click()
    expect(page.locator("#ouder")).to_be_hidden()
    page.get_by_role("searchbox").fill("begroting vijf")
    expect(page.locator("#ouder")).to_be_visible()
    assert older_text(page) == ["Er zijn ook 2 oudere, afgeronde dossiers.", RECENT_ONLY]
    older_box(page).click()
    expect(page.locator("#begrotingen")).to_contain_text("Wel 1 begrotingswet gevonden.")
    assert open_page("tijdlijn.html?ouder=ja").locator("#ouder").count() == 0


@pytest.mark.parametrize("name", ["dossiers.html", "tijdlijn.html"])
def test_andere_waarde_bij_ouder_wordt_gemeld(older, open_page, name):
    page = open_page(f"{name}?ouder=nee&herkomst=nl")
    expect(page.locator("#onbekend")).to_have_text(
        "De link bevat een onbekende waarde bij Toon die ook: “nee”. Dat filter is niet toegepast."
    )
    expect(older_box(page)).not_to_be_checked()
    expect(page.get_by_label("Herkomst")).to_have_value("nl")
    older_box(page).click()
    expect(page.locator("#onbekend")).to_be_hidden()
    for query in ("ouder=", "ouder=ja"):
        page.goto(page.url.partition("?")[0] + f"?{query}")
        expect(page.locator("#aantal")).not_to_be_empty()
        expect(page.locator("#onbekend")).to_be_hidden()


OLDER_FILES = "**/*-ouder.json*"
CHANGING = {"dossiers.html": "#resultaten", "tijdlijn.html?periode=alles": "#grafiek"}
# Afgerond, want de som wijkt in Firefox na het schuiven een miljoenste pixel af.
TOP = "item => Math.round((item.getBoundingClientRect().top + scrollY) * 100) / 100"


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("name", CHANGING)
def test_vakje_verschuift_niet_en_een_oud_aantal_verdwijnt(older, browser, site, name, size):
    width, height = SIZES[size]
    page = browser.new_page(viewport={"width": width, "height": height})
    waiting = []
    page.route(OLDER_FILES, lambda route: waiting.append(route))
    page.clock.install(time=0)
    page.clock.pause_at(1000)
    page.goto(f"{site}/{name}")
    count, box = page.locator("#aantal"), older_box(page)
    expect(count).not_to_be_empty()
    before, place = count.inner_text(), box.evaluate(TOP)
    box.click()
    region = page.locator(CHANGING[name])
    expect(region).to_have_attribute("aria-busy", "true")
    page.clock.run_for(299)
    assert (count.inner_text(), box.evaluate(TOP)) == (before, place)
    page.clock.run_for(1)
    expect(count).to_be_empty()
    assert page.locator("main li h3").filter(visible=True).count() == 0
    assert box.evaluate(TOP) == pytest.approx(place, abs=1)
    # Wie zich bedenkt, ziet de vorige lijst meteen weer.
    box.click()
    assert (count.inner_text(), box.evaluate(TOP)) == (before, place)
    box.click()
    for route in waiting:
        route.continue_()
    expect(region).not_to_have_attribute("aria-busy", "true")
    assert count.inner_text() != before and box.evaluate(TOP) == place
    page.close()


@pytest.mark.parametrize("folder", ["", "en/"])
@pytest.mark.parametrize(
    ("name", "file"),
    [
        ("dossiers.html?ouder=ja", "zoekindex-ouder"),
        ("dossiers.html?q=besluit&ouder=ja", "zoekindex-ouder"),
        ("dossiers.html?q=besluit&ouder=ja", "zoektekst-ouder"),
        ("tijdlijn.html?ouder=ja", "zoekindex-ouder"),
        ("tijdlijn.html?ouder=ja", "tijdlijn-ouder"),
    ],
)
def test_zonder_oudere_bestanden_geen_halve_lijst(older, browser, site, folder, name, file):
    page = browser.new_page()
    page.route(f"**/{file}.json*", lambda route: route.fulfill(status=503))
    message = "could not be loaded" if folder else "konden niet worden geladen"
    page.goto(f"{site}/{folder}{name}")
    count, box = page.locator("#aantal"), page.locator("#ouder input")
    expect(count).to_contain_text(message)
    expect(box).to_be_checked()
    assert page.locator("main li h3").filter(visible=True).count() == 0
    assert not exporter(page).count() and not page.locator("#staven > *").count()
    check_page(page)
    # Zonder de oudere werkt de pagina gewoon, en daarna mag het opnieuw.
    box.click()
    expect(count).to_contain_text(re.compile("dossier|datum|date"))
    expect(count).not_to_contain_text(message)
    without = count.inner_text()
    box.click()
    expect(count).to_contain_text(message)
    page.unroute(f"**/{file}.json*")
    box.click()
    expect(count).to_have_text(without)
    box.click()
    expect(count).to_contain_text(re.compile("dossier|datum|date"))
    expect(count).not_to_contain_text(message)
    expect(count).not_to_have_text(without)
    page.close()


@pytest.mark.parametrize(
    ("name", "file", "other"),
    [
        ("dossiers.html?q=toen", "zoektekst-ouder", "{}"),
        ("tijdlijn.html?periode=alles", "zoekindex-ouder", "[]"),
    ],
)
def test_oudere_bestanden_uit_twee_publicaties(older, browser, site, tmp_path, name, file, other):
    """Dat wordt gemeld. Daarna komt het bestand opnieuw van de server, en niet uit de cache."""
    path = tmp_path / f"www/LexScope/{file}.json"
    current = path.read_text()
    path.write_text(other)
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(f"{site}/{name}")
    count, box = page.locator("#aantal"), older_box(page)
    expect(count).to_have_text(re.compile("^(Geen dossiers gevonden|[0-9]+ datums)"))
    without = count.inner_text()
    box.click()
    expect(count).to_contain_text("konden niet worden geladen")
    box.click()
    expect(count).to_have_text(without)
    path.write_text(current)
    box.click()
    expect(count).to_have_text(re.compile("^[0-9]+ (dossier|datum)"))
    expect(count).not_to_have_text(without)
    assert errors == []
    page.close()


def test_lopend_en_ouder_dossier_staan_samen_op_datum(older, open_page, dataset, tmp_path):
    """Een lopend voorstel kan langer stilliggen dan een afgerond dossier."""
    bill = dataset.records["nl-36777"]
    bill["events"] = [bill["events"][0] | {"date": "2023-08-01", "date_status": "vastgesteld"}]
    build(dataset, tmp_path / "www/LexScope")
    order = shown(open_page("dossiers.html?ouder=ja"))[-4:]
    assert order == ["nl-stb-2024-8", "nl-36777", "eu-32023R0009", "nl-stb-2023-7"]


def test_filter_jaar_heeft_ook_de_oudere_jaren(older, open_page):
    """Zo is een ouder jaar te kiezen voordat iemand het vakje aanzet."""
    page = open_page("dossiers.html")
    page.get_by_label("Jaar van eerste datum").select_option("2023")
    assert shown(page) == [] and older_text(page) == [ALSO_OLDER, RECENT_ONLY]
    older_box(page).click()
    assert shown(page) == ["eu-32023R0009", "nl-stb-2023-7"]


def test_export_met_oudere_dossiers(older, open_page, site):
    page = open_page("dossiers.html?ouder=ja")
    ids = [row["id"] for row in table(exported(page)[1])]
    assert ids == shown(page) and "nl-stb-2023-7" in ids
    page.goto(f"{site}/dossiers.html?q=toen&ouder=ja")
    ids = [row["id"] for row in table(exported(page)[1])]
    assert ids == shown(page) == ["eu-32023R0009", "nl-stb-2023-7"]


@pytest.mark.parametrize("file", ["zoekindex-ouder", "zoektekst-ouder"])
def test_export_met_een_oud_bestand_van_oudere_geeft_geen_bestand(
    older, browser, site, tmp_path, file
):
    path = tmp_path / f"www/LexScope/{file}.json"
    current = path.read_text()
    path.write_text(current + " ")
    page = browser.new_page()
    downloads, fresh = [], []
    page.on("download", lambda download: downloads.append(download))
    page.goto(f"{site}/dossiers.html?q=toen")
    expect(page.locator("#aantal")).to_contain_text("Geen dossiers")
    older_box(page).click()
    expect(page.locator("#aantal")).to_have_text("2 dossiers")
    exporter(page).click()
    notice = page.locator("#export-melding")
    expect(notice).to_contain_text("Er is geen bestand gemaakt.")
    assert downloads == []
    path.write_text(current)
    page.on("request", lambda request: fresh.append(plain(request.url, site)))
    notice.get_by_role("button", name="Laad de pagina opnieuw").click()
    expect(notice).to_be_empty()
    names = {f"{name}{part}.json" for name in ("zoekindex", "zoektekst") for part in ("", "-ouder")}
    assert set(fresh[:4]) == names and fresh[4] == "dossiers.html"
    assert len(table(exported(page)[1])) == 2
    page.close()


def test_elk_aantal_met_oudere_op_de_sectorpagina_klopt(older, open_page, site):
    page = open_page("sectoren.html")
    links = {
        link.get_attribute("href"): int(re.match(r"\d+", link.inner_text())[0])
        for link in page.locator("main a[href*='sector=']").all()
    }
    assert {"ouder=ja" in link for link in links} == {True, False}
    for link, value in links.items():
        page.goto(f"{site}/{link}")
        expect(page.locator("#aantal")).not_to_be_empty()
        assert found(page) == value, link


def test_elk_cijfer_op_het_dashboard_klopt_ook_met_oudere(older, open_page, site):
    page = open_page()
    links = page.locator("main a[href*='lijst='], main a[href*='fase=']")
    for link in {link.get_attribute("href") for link in links.all()}:
        page.goto(f"{site}/{link}")
        expect(page.locator("#aantal")).not_to_be_empty()
        without = shown(page)
        older_box(page).click()
        assert shown(page) == without, link


def test_tijdlijn_krijgt_de_oudere_jaren(older, open_page, site, dataset, tmp_path, monkeypatch):
    dates = """() => ({
      bars: [...document.querySelectorAll("#staven .visually-hidden")].map((e) => e.textContent),
      years: [...document.querySelectorAll("#jaar option")].map((e) => e.textContent),
      count: document.getElementById("aantal").textContent,
      items: [...document.querySelectorAll("main li")].map((e) => e.textContent),
    })"""
    page = open_page("tijdlijn.html?periode=2024-05&ouder=ja")
    expect(page.locator("#periode")).to_have_text("mei 2024")
    expect(page.locator("#verleden li")).to_contain_text("Besluit van later")
    page.get_by_role("button", name="Zoom uit").click()
    page.get_by_role("button", name="Zoom uit").click()
    split = page.evaluate(dates)
    assert "2023" in split["years"]
    page.get_by_label("Jaar").select_option("2023")
    expect(page).to_have_url(f"{site}/tijdlijn.html?ouder=ja&periode=2023")
    assert found(page) == 2 and older_text(page) == [ALSO_OLDER]

    # Zonder de oudere bestaat 2023 hier niet; dan staat alles er weer.
    older_box(page).click()
    expect(page).to_have_url(f"{site}/tijdlijn.html?periode=alles")
    expect(page.locator("#periode")).to_have_text("Alle jaren")
    assert "2023" not in page.evaluate(dates)["years"]
    expect(page.get_by_label("Jaar")).to_have_value("")
    assert older_text(page) == [ALSO_OLDER, RECENT_ONLY]
    page.go_back()
    expect(page.locator("#periode")).to_have_text("2023")
    expect(page.get_by_label("Jaar")).to_have_value("2023")
    expect(older_box(page)).to_be_checked()
    page.get_by_role("button", name="Wis filters").click()
    expect(older_box(page)).not_to_be_checked()
    expect(page).to_have_url(f"{site}/tijdlijn.html?periode=alles")

    whole(dataset, tmp_path / "www/LexScope", monkeypatch)
    page = open_page("tijdlijn.html?periode=alles")
    assert page.evaluate(dates) == split


def test_tijdlijn_houdt_de_periode_als_oudere_erbij_komen(older, open_page):
    page = open_page("tijdlijn.html")
    before = page.locator("#aantal").inner_text()
    older_box(page).click()
    expect(page).to_have_url(re.compile(r"\?ouder=ja&periode=2026$"))
    expect(page.get_by_label("Jaar").locator("option", has_text="2023")).to_have_count(1)
    expect(page.locator("#periode")).to_have_text("2026")
    assert page.locator("#aantal").inner_text() == before


def test_periode_uit_de_url_blijft_bij_een_keuze_tijdens_het_laden(older, browser, site):
    page = browser.new_page()
    waiting = []
    page.route(OLDER_FILES, lambda route: waiting.append(route))
    page.goto(f"{site}/tijdlijn.html?periode=2023&ouder=ja")
    expect(page.locator("#filters")).to_be_visible()
    assert page.locator("#aantal").inner_text() == "" and not page.locator("#grafiek").is_visible()
    page.get_by_label("Herkomst").select_option("nl")
    expect(page).to_have_url(re.compile(r"\?herkomst=nl&ouder=ja&periode=2023$"))
    while len(waiting) < 2:
        page.wait_for_timeout(20)
    for route in waiting:
        route.continue_()
    expect(page.locator("#periode")).to_have_text("2023")
    assert found(page) == 1
    page.close()


@pytest.mark.parametrize("folder", ["", "en/"])
def test_mijn_overzicht_is_met_en_zonder_splitsing_gelijk(
    older, open_page, dataset, site, tmp_path, monkeypatch, folder
):
    """Een ouder dossier telt mee in het totaal, maar staat in geen enkele lijst."""
    choices = (
        *({"herkomst": ["nl"]}, {"herkomst": ["eu"], "type": ["verordening"]}),
        *({"sector": ["mobiliteit"]}, {"sector": ["automotive"], "type": ["verordening"]}),
        *({"sector": ["onbekend", "mobiliteit"], "type": ["amvb"]}, {"type": ["rijkswet"]}),
    )

    def everything():
        found = []
        page = open_page(f"{folder}mijn.html")
        for choice in choices:
            page.evaluate(
                "text => localStorage.setItem('lexscope-overzicht', text)", json.dumps(choice)
            )
            page.reload()
            expect(page.locator("#aantal")).to_have_text(re.compile("keuze|selection"))
            found.append(page.locator("main").inner_text())
            assert not page.locator("#ouder").count()
            links = page.locator("main h3 a").evaluate_all("all => all.map((a) => a.pathname)")
            assert not [link for link in links if Path(link).stem in OLD]
        return found

    split = everything()
    whole(dataset, tmp_path / "www/LexScope", monkeypatch)
    assert everything() == split


def test_oudere_dossiers_zonder_javascript(older, open_page):
    page = open_page("dossiers.html", java_script_enabled=False)
    assert not page.locator("#ouder").is_visible()
    page.get_by_role("link", name="alle dossiers").click()
    assert page.get_by_text(RECENT_ONLY).is_visible()
    page.get_by_role("link", name="Oudere dossiers uit 2024").click()
    expect(page.get_by_role("heading", level=1)).to_have_text("Oudere dossiers uit 2024")
    page.get_by_role("link", name="Besluit van later").click()
    expect(page.get_by_role("heading", level=1)).to_have_text("Besluit van later")
    assert not open_page("tijdlijn.html", java_script_enabled=False).locator("#ouder").is_visible()


def test_taalkeuze_houdt_de_oudere_dossiers_erbij(older, open_page, site):
    page = open_page("dossiers.html?q=toen&ouder=ja")
    names = shown(page)
    page.get_by_role("link", name="English").click()
    expect(page).to_have_url(f"{site}/en/dossiers.html?q=toen&ouder=ja")
    expect(page.locator("#ouder input")).to_be_checked()
    assert shown(page) == names


@pytest.mark.parametrize("folder", ["", "en/"])
def test_nieuw_kiezen_voor_een_herkomst_werkt_zonder_script(open_page, dataset, tmp_path, folder):
    today = dataset.meta["generated"][:10]
    for key in ("nl-36777", "nl-stb-2026-1", "eu-2025-0001-cod"):
        for event in dataset.records[key]["events"]:
            event.update(date=today, date_status="vastgesteld")
    # Dit dossier begon eerder. Bij de nieuwe dossiers staan er dus alleen Nederlandse.
    dataset.records["eu-2025-0001-cod"]["events"][0]["date"] = "2025-01-15"
    # Dit dossier heeft twee recente datums en telt bij de ontwikkelingen dus twee keer.
    yesterday = (date.fromisoformat(today) - timedelta(days=1)).isoformat()
    dataset.records["nl-36777"]["events"][-1]["date"] = yesterday
    build(dataset, tmp_path / "www/LexScope")
    page = open_page(f"{folder}nieuw.html", java_script_enabled=False)

    def shown() -> list[list[str]]:
        """Per lijst de herkomst van elk zichtbaar dossier."""
        return [
            [tag.inner_text().lower() for tag in section.locator(".tag").all() if tag.is_visible()]
            for section in page.locator("main section").all()
        ]

    def amounts() -> list[int]:
        """De aantallen in de links bovenaan: datums, en nieuwe dossiers."""
        found = page.locator(".jump .amount").filter(visible=True).all_inner_texts()
        return [int(amount) for amount in found]

    def expected(*origins) -> list[int]:
        """Elke datum van een dossier telt. Een nieuw dossier telt één keer."""
        dates = {
            (key, event["date"])
            for key, record in dataset.records.items()
            for event in record["events"]
            if record["origin"] in origins and event["date"] and since <= event["date"] <= today
        }
        return [len(dates), sum(new.count(origin) for origin in origins)]

    since = page.locator("main time").evaluate_all("all => all.map((t) => t.dateTime).sort()[0]")
    news, new = shown()
    assert set(news) == {"nl", "eu"} and set(new) == {"nl"}
    assert amounts() == expected("nl", "eu")
    choices = page.get_by_role("radio")
    expect(choices).to_have_count(3)
    choices.first.focus()
    empty = page.locator("main section .none").filter(visible=True)
    expect(empty).to_have_count(0)
    for origin in ("nl", "eu"):
        page.keyboard.press("ArrowRight")
        lists = [[tag for tag in listed if tag == origin] for listed in (news, new)]
        assert shown() == lists
        expect(empty).to_have_count(lists.count([]))
        assert amounts() == expected(origin)
    # In WebKit springt pijl-rechts bij de laatste keuze niet naar de eerste.
    page.keyboard.press("ArrowLeft")
    page.keyboard.press("ArrowLeft")
    expect(choices.first).to_be_checked()
    assert shown() == [news, new]


def test_wat_is_ingeklapt_staat_ook_op_de_afdruk(open_page, dataset, tmp_path):
    """Oudere browsers kunnen dat niet; zie `LIMITATIONS.md`."""
    record = dataset.records["eu-2025-0001-cod"]
    step = {**record["events"][0], "kind": "DELIB_WP_byCONSIL", "label": "Beraadslagingen"}
    record["events"] = [{**step, "date": f"2026-02-0{day}"} for day in range(1, 6)]
    build(dataset, tmp_path / "www/LexScope")
    page = open_page("dossier/eu-2025-0001-cod.html")
    if not page.evaluate("CSS.supports('selector(::details-content)')"):
        pytest.skip("deze browser kent ::details-content niet")
    folded = page.locator("details.what ul")
    expect(folded).to_be_hidden()
    page.emulate_media(media="print")
    expect(folded).to_be_visible()
    expect(folded.locator("time")).to_have_count(5)


@pytest.mark.parametrize("folder", ["", "en/"])
def test_afdruk_van_een_dossier(open_page, folder):
    name = f"{folder}dossier/nl-36777.html"
    page = open_page(name, scheme="dark")
    address = page.locator(".address")
    expect(address).to_be_hidden()
    colors = """() => ["ink", "soft", "line", "accent", "surface", "nl", "eu", "notice"]
        .map((name) => getComputedStyle(document.documentElement).getPropertyValue(`--${name}`))"""
    page.get_by_role("button", name=re.compile("Licht thema|Light theme")).click()
    light = page.evaluate(colors)
    page.locator("#thema").click()
    assert page.evaluate(colors) != light

    page.emulate_media(media="print")
    assert page.evaluate(colors) == light
    background = page.evaluate("getComputedStyle(document.body).backgroundColor")
    assert background == "rgb(255, 255, 255)"
    for hidden in ("nav", "button", "#taal", ".jump"):
        assert page.locator(hidden).filter(visible=True).count() == 0, hidden
    expect(address).to_have_text(f"https://dalust.github.io/LexScope/{name}")
    for shown in (".updated", "footer p", ".status", "#documenten"):
        expect(page.locator(shown)).to_be_visible()
    links = page.locator('main a[href^="http"]').evaluate_all(
        "links => links.map((link) => [link.href, getComputedStyle(link, '::after').content])"
    )
    assert links
    assert [item for item in links if item[0] not in item[1]] == []
