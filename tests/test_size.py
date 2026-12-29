import gzip
import os
from pathlib import Path

import pytest

from lexscope import config
from lexscope.site import size
from lexscope.site.build import build
from lexscope.store import files
from tests.test_update import run

ROOT = Path(__file__).parent.parent
LIMITS = {"other": 1, "dossier": 2}


@pytest.fixture
def site(tmp_path):
    """Een kleine website. Willekeurige tekst wordt door comprimeren niet kleiner."""
    style = '<link rel="stylesheet" href="../static/a.css">'
    contents = {
        "index.html": '<link rel="stylesheet" href="static/a.css">',
        "zoek.html": '<script type="module" src="static/zoek.js?v=1"></script>'
        '<form data-index="index.json?v=2" data-zoektekst="tekst.json?v=3">',
        "404.html": '<link rel="stylesheet" href="/LexScope/static/a.css">',
        "dossier/nl-1.html": style,
        "dossier/nl-2.html": style + os.urandom(300).hex(),
        "regeling/A1.html": style,
        "regeling/A2.html": style + os.urandom(200).hex(),
        "static/a.css": "a",
        "static/zoek.js": 'import { load } from "./deel.js?v=1";',
        "static/deel.js": "",
        "index.json": os.urandom(1000).hex(),
        "tekst.json": os.urandom(2000).hex(),
        "export/dossiers.csv": os.urandom(9000).hex(),
    }
    for name, text in contents.items():
        path = tmp_path / "site" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return tmp_path / "site"


def test_telt_alles_wat_de_pagina_ophaalt(site):
    assert size.fetched(site, "zoek.html") == {
        *("zoek.html", "static/zoek.js", "static/deel.js", "index.json")
    }
    assert size.fetched(site, "zoek.html", searching=True) == {
        *size.fetched(site, "zoek.html"),
        "tekst.json",
    }
    for name in ("index.html", "404.html", "dossier/nl-1.html"):
        assert size.fetched(site, name) == {name, "static/a.css"}
    packed = sum(
        len(gzip.compress((site / name).read_bytes(), mtime=0))
        for name in ("index.html", "static/a.css")
    )
    assert size.measure(site)["index.html"] == packed


def test_waarschuwt_alleen_boven_de_grens(site):
    lines = size.report(site, LIMITS)
    warning, searching = [line for line in lines if line.startswith("::")]
    assert "zoek.html met zoeken" in searching  # Zonder eigen grens geldt `other`.
    assert warning.startswith("::warning ") and "zoek.html haalt 1," in warning
    assert "grens van 1 kB" in warning
    limits = {**LIMITS, "zoek": 2, "zoek-zoeken": 4}
    assert not [line for line in size.report(site, limits) if "::" in line]


def test_meet_een_pagina_ook_met_zoeken(site):
    """Zoektekst komt pas bij een zoekvraag, maar telt altijd mee in een eigen regel."""
    limits = {**LIMITS, "zoek": 2, "zoek-zoeken": 4}
    lines = [line for line in size.report(site, limits) if "zoek.html" in line]
    assert ["zoek.html met zoeken haalt 3," in line for line in lines] == [False, True]
    assert ["(grens: 2 kB)" in lines[0], "(grens: 4 kB)" in lines[1]] == [True, True]
    (warning,) = [line for line in size.report(site, {**limits, "zoek-zoeken": 3}) if "::" in line]
    assert "zoek.html met zoeken" in warning


def test_noemt_per_map_alleen_de_grootste_pagina(site):
    (line,) = [line for line in size.report(site, LIMITS) if "regeling" in line]
    assert "regeling/A2.html" in line and "grens: 1 kB" in line
    lines = [line for line in size.report(site, LIMITS) if "dossier" in line]
    assert len(lines) == 1 and "dossier/nl-2.html" in lines[0] and "2 pagina's" in lines[0]
    limits = {**LIMITS, "zoek-zoeken": 4, "dossier": 0}
    warnings = [line for line in size.report(site, limits) if "::" in line]
    assert ["dossier/nl-2.html" in line for line in warnings] == [False, True]


def test_engelse_pagina_heeft_de_grens_van_de_nederlandse(site):
    (site / "en/dossier").mkdir(parents=True)
    (site / "en/zoek.html").write_text(os.urandom(1000).hex())
    (site / "en/dossier/nl-1.html").write_text(os.urandom(1000).hex())
    lines = size.report(site, {"other": 9, "zoek": 1, "dossier": 2})
    page, folder = [line for line in lines if line.startswith("en/")]
    assert page.startswith("en/zoek.html") and "(grens: 1 kB)" in page
    assert folder.startswith("en/dossier/nl-1.html") and "(grens: 2 kB)" in folder
    assert ["en/zoek.html" in line for line in lines if line.startswith("::")] == [True, False]


def test_overschrijding_houdt_de_publicatie_niet_tegen(site, tmp_path, monkeypatch, capsys):
    settings = tmp_path / "config.toml"
    text = (ROOT / "config.toml").read_text().partition("[page_size]")[0]
    settings.write_text(f"{text}[page_size]\nother = 1\ndossier = 2\n")
    monkeypatch.setattr("sys.argv", ["size", "--site", str(site), "--config", str(settings)])
    assert size.main() is None
    assert "::warning" in capsys.readouterr().out


def test_elke_grens_hoort_bij_een_pagina(tmp_path, raw):
    run(tmp_path / "data", raw)
    build(files.read(tmp_path / "data"), tmp_path / "site")
    limits = config.load(ROOT / "config.toml").page_size
    pages = {path.stem for path in (tmp_path / "site").glob("*.html")}
    assert set(limits) - pages == {
        *("other", "dossier", "dossiers-zoeken", "dossiers-ouder", "tijdlijn-ouder")
    }
    assert not [line for line in size.report(tmp_path / "site", limits) if "::" in line]
