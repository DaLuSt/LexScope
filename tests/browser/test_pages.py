"""De website in een echte browser. Draai met: pytest -m browser"""

import pytest

from lexscope.site.build import build
from lexscope.store import files
from tests.test_update import run

pytest.importorskip("playwright", reason="installeer .[browser]")
from axe_playwright_python.sync_playwright import Axe  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

pytestmark = pytest.mark.browser
PAGES = ("index.html", "over.html")
SIZES = {"mobiel": (320, 700), "desktop": (1280, 900)}


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        yield browser
        browser.close()


@pytest.fixture
def site(tmp_path, raw):
    run(tmp_path / "data", raw)
    build(files.read(tmp_path / "data"), tmp_path / "site")
    return (tmp_path / "site").as_uri()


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
        page.on("console", lambda message: errors.append(message.text))
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{site}/{name}")
        return page

    yield open_page
    for context in contexts:
        context.close()
    assert errors == []


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("name", PAGES)
def test_toegankelijk_en_passend(open_page, name, size, scheme):
    page = open_page(name, size, scheme)
    tags = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]
    # Zonder preload haalt axe zelf geen stylesheets op; dat blokkeert ons beveiligingsbeleid.
    results = Axe().run(page, options={"runOnly": tags, "preload": False})
    assert results.violations_count == 0, results.generate_report()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_themakeuze_blijft_bewaard(open_page):
    page = open_page(scheme="light")
    background = "getComputedStyle(document.body).backgroundColor"
    light = page.evaluate(background)
    page.get_by_role("button", name="Donker thema").click()
    assert page.evaluate(background) != light
    page.get_by_role("link", name="Over LexScope").click()
    assert page.evaluate("document.documentElement.dataset.theme") == "dark"
    page.get_by_role("button", name="Licht thema").click()
    assert page.evaluate(background) == light


def test_zonder_javascript(open_page):
    page = open_page(scheme="dark", java_script_enabled=False)
    assert page.get_by_role("heading", name="Recente ontwikkelingen").is_visible()
    assert not page.get_by_role("button").is_visible()


def test_toetsenbord(open_page):
    page = open_page()
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.textContent") == "Naar de inhoud"
    page.keyboard.press("Enter")
    assert page.evaluate("document.activeElement.id") == "inhoud"
