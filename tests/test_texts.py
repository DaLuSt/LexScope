"""Elke vaste tekst is te vertalen. Een namaaktaal laat zien welke tekst is vergeten."""

import re
from collections import defaultdict
from dataclasses import replace
from html.parser import HTMLParser

import pytest

from lexscope.site import sectors, texts
from lexscope.site.address import SITE_URL
from lexscope.site.build import DUTCH, HERE, build
from lexscope.site.keys import collect
from lexscope.store import files
from tests.test_update import run

KEEP = re.compile(r"(<[^>]*>|&\w+;|%\(\w+\)s|\{\w+\})")
READABLE = {"alt", "aria-label", "content", "data-donker", "data-licht", "placeholder", "title"}
# Een los stuk tekst: wat overblijft tussen vertaalde woorden, leestekens en samenvoegingen.
BETWEEN = re.compile(r"×+| · | \(|[,:;(]\s| – | …|\s\|\s")


def pseudo(text):
    """Een namaaktaal zonder letters. Opmaak en invulplekken blijven staan."""
    parts = KEEP.split(text)
    return "".join(part if i % 2 else re.sub(r"\w", "×", part) for i, part in enumerate(parts))


PSEUDO = (replace(DUTCH, translate=pseudo),)


class Reader(HTMLParser):
    """Alles wat een bezoeker of schermlezer kan lezen."""

    def __init__(self):
        super().__init__()
        self.found, self.skip = [], False

    def handle_starttag(self, tag, attributes):
        self.skip = tag in {"script", "style"}
        attributes = dict(attributes)
        if attributes.get("property", "").startswith("og:image"):
            return  # Het adres en de maat van de voorbeeldafbeelding zijn geen tekst.
        if (
            not {"http-equiv", "name"} & attributes.keys()
            or attributes.get("name") == "description"
        ):
            self.found += [value for name, value in attributes.items() if name in READABLE]

    def handle_endtag(self, tag):
        self.skip = False

    def handle_data(self, data):
        if not self.skip:
            self.found.append(data)


def forgotten(html, dataset):
    """Leesbare stukken die niet vertaald zijn en ook niet letterlijk in de gegevens staan."""
    reader = Reader()
    reader.feed(html.replace(" – LexScope</title>", "</title>"))
    pieces = {piece.strip(" .,:;()“”\n") for text in reader.found for piece in BETWEEN.split(text)}
    known = _strings(dataset) | {"LexScope", "NL", "EU"}
    known |= {change(value[:1]) + value[1:] for value in known for change in (str.upper, str.lower)}
    source = "\n".join(re.sub(r"\s+", " ", value) for value in known)
    return {
        piece
        for piece in (re.sub(r"\s+", " ", piece) for piece in pieces)
        if re.search(r"[^\W\d]", piece)
        and not re.fullmatch(rf"{re.escape(SITE_URL)}\S+", piece)  # Het adres van de pagina zelf.
        and not re.search(rf"(?<!\w){re.escape(piece)}(?!\w)", source)
    }


def _strings(value):
    if isinstance(value, dict):
        value = list(value.values())
    if isinstance(value, list):
        return {text for item in value for text in _strings(item)}
    return {value} if isinstance(value, str) else set()


def data_of(dataset):
    """Alles wat uit een bron komt, met de officiële trefwoorden uit de sectortabel."""
    keywords = [rule["naam"] for rule in sectors.load().keywords.values()]
    return [dataset.records, dataset.sources, dataset.voorhang, dataset.eu_rules, keywords]


@pytest.fixture
def dataset(tmp_path, raw):
    run(tmp_path / "data", raw)
    return files.read(tmp_path / "data")


def test_geen_vaste_tekst_vergeten(tmp_path, dataset):
    build(dataset, tmp_path / "site", PSEUDO)
    pages = sorted((tmp_path / "site").rglob("*.html"))
    left = {page.name: forgotten(page.read_text("utf-8"), data_of(dataset)) for page in pages}
    assert {name: pieces for name, pieces in left.items() if pieces} == {}


def test_sleutels_zijn_goed_in_te_vullen():
    keys = collect()
    assert "templates/404.html:2" in keys["Pagina niet gevonden"]
    assert "texts.py: KINDS.wet" in keys["Wet"]
    for text, places in keys.items():
        assert text == text.strip(), places
        text % defaultdict(str)  # Faalt bij een los procentteken of een kapotte invulplek.


def test_scripts_gebruiken_elke_tekst_en_geen_andere():
    used = defaultdict(set)
    for path in (HERE / "static").glob("*.js"):
        script = path.read_text("utf-8")
        for name in re.findall(r'from "\./teksten-(\w+)\.js"', script):
            used[name] |= set(re.findall(r"\btexts\.(\w+)", script))
    assert used == {name: words.keys() for name, words in texts.BROWSER.items()}
