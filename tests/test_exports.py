"""RSS, JSON en CSV: vaste kenmerken, en bestand tegen vijandige tekst uit een bron."""

import copy
import csv
import io
import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from lexscope.site import english, exports
from lexscope.site.sectors import Assignment, Reason, load
from lexscope.site.texts import FEED
from lexscope.store import files
from tests.test_update import run

NOW = datetime(2026, 12, 24, 5, tzinfo=ZoneInfo("Europe/Amsterdam"))
COLUMNS = (
    "id herkomst type titel taal korte_titel fase fase_sinds fase_toelichting kwaliteit begonnen "
    "gepubliceerd volgende_ingangsdatum omzettingstermijnen kamerstuk zaak staatsblad bwb "
    "procedure com celex verantwoordelijk laatste_wijziging bron lexscope licentie "
    "sector_volgens_lexscope sector_volgt_uit"
).split()

SECTORS = [
    Assignment("zorg", "Zorg", (Reason("onderwerp", "Zorg | Ziekte"),)),
    Assignment("arbeid", "Arbeid", (Reason("onderwerp", "Werk"),)),
]


@pytest.fixture
def dataset(tmp_path, raw):
    run(tmp_path / "data", raw)
    found = files.read(tmp_path / "data")
    event = found.records["nl-stb-2026-1"]["events"][0]
    found.records["nl-stb-2026-1"]["events"] = [
        {**event, "kind": kind, "label": label, "date": day, "date_status": status}
        for kind, label, day, status in (
            ("gepubliceerd", "Gepubliceerd", "2026-12-24", "vastgesteld"),
            ("stap", "Eerste", "2026-11-24", "vastgesteld"),
            ("stap", "Tweede", "2026-11-24", "vastgesteld"),
            ("stap", "Te oud", "2026-11-23", "vastgesteld"),
            ("stap", "Toekomst", "2026-12-25", "vastgesteld"),
            ("stap", "Verwacht", "2026-12-24", "verwacht"),
            ("stap", "Onbekend", None, "onbekend"),
            ("stap", "Tegenstrijdig", None, "vastgesteld"),
        )
    ]
    return found


@pytest.fixture
def export(tmp_path, dataset):
    """Maak de exports en geef de map."""

    def make(name="site", **options):
        out = tmp_path / name
        out.mkdir()
        sectors = {key: [] for key in dataset.records} | {"nl-stb-2026-1": SECTORS}
        options = {
            "moment": NOW,
            "short_title": lambda record: record["title"],
            "sectors": sectors,
        } | options
        exports.write(out, dataset, **options)
        return out

    return make


def feed(out, name="rss.xml"):
    return ET.parse(out / name).getroot().find("channel")


def content(channel):
    """Alle berichten, elk met al hun velden."""
    return [[(field.tag, field.text) for field in item] for item in channel.iter("item")]


def own_items(out):
    return [
        item for item in feed(out).iter("item") if "nl-stb-2026-1.html" in item.findtext("link")
    ]


def rows(out):
    text = (out / "export/dossiers.csv").read_bytes().decode("utf-8-sig")
    return list(csv.DictReader(io.StringIO(text, newline=""), delimiter=";"))


def test_rss_kanaal(export):
    channel = feed(export())
    assert channel.findtext("link") == "https://dalust.github.io/LexScope/"
    assert channel.findtext("language") == "nl"
    assert channel.findtext("ttl") == "1440"
    assert channel.findtext("lastBuildDate") == "Thu, 24 Dec 2026 05:00:00 +0100"
    assert channel.findtext("copyright") == FEED["copyright"]
    link = channel.find("{http://www.w3.org/2005/Atom}link")
    assert link.attrib["href"] == "https://dalust.github.io/LexScope/rss.xml"
    assert link.attrib["rel"] == "self"


def test_rss_selectie_en_samenvoegen(export, dataset):
    title = dataset.records["nl-stb-2026-1"]["title"]
    items = own_items(export())
    assert [(i.findtext("title"), i.findtext("pubDate"), i.findtext("guid")) for i in items] == [
        (
            f"Gepubliceerd: {title}",
            "Thu, 24 Dec 2026 00:00:00 +0100",
            "tag:dalust.github.io,2026:LexScope/nl-stb-2026-1/gepubliceerd/2026-12-24",
        ),
        (
            f"Eerste · Tweede: {title}",
            "Tue, 24 Nov 2026 00:00:00 +0100",
            "tag:dalust.github.io,2026:LexScope/nl-stb-2026-1/stap/2026-11-24",
        ),
    ]
    assert items[0].find("guid").attrib == {"isPermaLink": "false"}


def test_rss_volgorde_en_unieke_guids(export, dataset):
    for number in (2, 3):
        dataset.records[f"nl-stb-2026-{number}"]["events"] = copy.deepcopy(
            dataset.records["nl-stb-2026-1"]["events"]
        )
    found = [item.findtext("guid").split("/")[1:] for item in feed(export()).iter("item")]
    keys = [(day, dossier, kind) for dossier, kind, day in found]
    assert len(keys) >= 6
    assert keys == sorted(set(keys), reverse=True)


def test_guid_hangt_alleen_af_van_dossier_soort_en_datum(export, dataset):
    before = [item.findtext("guid") for item in feed(export("voor")).iter("item")]
    for record in dataset.records.values():
        record["title"] = "Andere titel"
        for event in record["events"]:
            event["label"] = "Ander label"
    dataset.records = dict(reversed(dataset.records.items()))
    after = feed(export("na", base_url="https://voorbeeld.nl/"))
    assert [item.findtext("guid") for item in after.iter("item")] == before
    assert after.find("item").findtext("link").startswith("https://voorbeeld.nl/dossier/")


def test_vijandige_tekst_in_rss(export, dataset):
    record = dataset.records["nl-stb-2026-1"]
    record["title"] = "a\x00\x0b\uffff]]><script>alert(1)</script>"
    record["events"][0]["label"] = "<img src=x onerror=alert(1)>&amp;"
    record["url"] = 'https://zoek.officielebekendmakingen.nl/"onclick="x'
    item = own_items(export())[0]
    assert item.findtext("title").endswith(": a]]><script>alert(1)</script>")
    description = item.findtext("description")
    assert "&lt;img src=x onerror=alert(1)&gt;&amp;amp;" in description
    assert "<img" not in description
    assert '"onclick' not in description


def test_feed_per_sector_met_minstens_een_dossier(export, dataset):
    """Ook zonder berichten, anders verdwijnt een adres waarop iemand geabonneerd is."""
    dataset.records["nl-36932"]["events"] = []
    sectors = {key: [] for key in dataset.records}
    sectors |= {"nl-stb-2026-1": SECTORS, "nl-36932": [Assignment("ict", "ICT", ())]}
    out = export(sectors=sectors)
    assert sorted(path.name for path in (out / "rss").iterdir()) == [
        "arbeid.xml",
        "ict.xml",
        "zorg.xml",
    ]
    quiet = feed(out, "rss/ict.xml")
    assert content(quiet) == []
    assert quiet.findtext("title") == "LexScope: ontwikkelingen in wetgeving (ICT)"


def test_begrotingswet_staat_in_de_bestanden_en_niet_in_de_feeds(export, dataset):
    before = export("voor")
    budget = dataset.records["nl-stb-2026-1"] | {"id": "nl-36800-XV", "kind": "begrotingswet"}
    dataset.records["nl-36800-XV"] = budget
    sectors = {key: [] for key in dataset.records} | {"nl-stb-2026-1": SECTORS}
    sectors["nl-36800-XV"] = [*SECTORS, Assignment("ict", "ICT", ())]
    after = export("na", sectors=sectors)
    for name in ("rss.xml", "rss/zorg.xml"):
        assert (after / name).read_bytes() == (before / name).read_bytes()
    assert not (after / "rss/ict.xml").exists()
    assert {row["type"] for row in rows(after) if row["id"] == "nl-36800-XV"} == {"begrotingswet"}
    found = json.loads((after / "export/dossiers.json").read_text())["dossiers"]
    assert [item["id"] for item in found if item["kind"] == "begrotingswet"] == ["nl-36800-XV"]


def test_sectorfeed_heeft_dezelfde_berichten_als_rss(export, dataset):
    """Een bericht in twee feeds is voor een feedlezer hetzelfde bericht."""
    other = dataset.records["nl-stb-2026-2"]
    other["events"] = copy.deepcopy(dataset.records["nl-stb-2026-1"]["events"])
    sectors = {key: [] for key in dataset.records}
    sectors |= {"nl-stb-2026-1": SECTORS, other["id"]: SECTORS[:1]}
    out = export(sectors=sectors)
    everything = content(feed(out))
    found = {name: content(feed(out, f"rss/{name}.xml")) for name in ("zorg", "arbeid")}
    assert {name: len(items) for name, items in found.items()} == {"zorg": 4, "arbeid": 2}
    for items in found.values():
        assert items == [item for item in everything if item in items]


def test_sectorfeed_noemt_de_sector_en_de_beperking(export):
    channel = feed(export(), "rss/zorg.xml")
    assert channel.findtext("title") == "LexScope: ontwikkelingen in wetgeving (Zorg)"
    description = channel.findtext("description")
    for part in ("Zorg", "30 dagen", "indeling van LexScope", "niet volledig"):
        assert part in description
    link = channel.find("{http://www.w3.org/2005/Atom}link")
    assert link.attrib["href"] == "https://dalust.github.io/LexScope/rss/zorg.xml"
    everything = feed(export("twee"))
    for name in ("link", "language", "copyright", "lastBuildDate", "ttl"):
        assert channel.findtext(name) == everything.findtext(name)


def test_vijandige_tekst_in_sectorfeed(export, dataset):
    record = dataset.records["nl-stb-2026-1"]
    record["title"] = "a\x00\uffff]]><script>alert(1)</script>"
    record["events"][0]["label"] = "<img src=x onerror=alert(1)>"
    item = feed(export(), "rss/zorg.xml").find("item")
    assert item.findtext("title").endswith(": a]]><script>alert(1)</script>")
    assert "<img" not in item.findtext("description")


def test_sleutels_van_sectoren_zijn_bruikbaar_als_bestandsnaam():
    assert all(re.fullmatch("[a-z]+", key) for key in load().names)


def test_json(export, dataset):
    data = json.loads((export() / "export/dossiers.json").read_text("utf-8"))
    assert data["generated"] == dataset.meta["generated"]
    assert (data["since"], data["count"]) == ("2024-12-24", 34)
    assert [licence["applies_to"] for licence in data["licences"]] == ["nl", "eu"]
    assert "© Europese Unie" in data["licences"][1]["attribution"]
    assert "indeling van LexScope" in data["sectors_note"]
    assert [item["id"] for item in data["dossiers"]] == sorted(dataset.records)
    for item in data["dossiers"]:
        assert item.pop("page") == f"https://dalust.github.io/LexScope/dossier/{item['id']}.html"
        found = item.pop("sectors")
        assert item == dataset.records[item["id"]]
        if item["id"] == "nl-stb-2026-1":
            reasons = [{"kind": "onderwerp", "name": "Zorg | Ziekte"}]
            assert found[0] == {"key": "zorg", "name": "Zorg", "reasons": reasons}
        else:
            assert found == []


def test_csv(export, dataset):
    record = dataset.records["nl-36932"]
    record["responsible"] = ["Minister van Financiën", "Minister van Justitie"]
    out = export()
    content = (out / "export/dossiers.csv").read_bytes()
    assert content.startswith(b"\xef\xbb\xbfid;herkomst;type;")
    assert content.count(b"\n") == content.count(b"\r\n") == 35
    found = {row["id"]: row for row in rows(out)}
    assert list(found) == sorted(dataset.records)
    row = found["nl-36932"]
    assert list(row) == COLUMNS
    assert row["verantwoordelijk"] == "Minister van Financiën | Minister van Justitie"
    assert row["kamerstuk"] == "36932"
    assert row["celex"] == ""
    assert row["sector_volgens_lexscope"] == row["sector_volgt_uit"] == ""
    assert found["nl-stb-2026-1"]["sector_volgens_lexscope"] == "Zorg | Arbeid"
    assert found["nl-stb-2026-1"]["sector_volgt_uit"] == "Zorg: Ziekte | Werk"
    assert row["fase_sinds"] == record["status"]["date"]
    assert row["licentie"] == "CC0 1.0"
    assert found["nl-stb-2026-2"]["volgende_ingangsdatum"] == "2027-01-01"
    assert found["eu-2025-0002-cod"]["licentie"] == "CC BY 4.0, © Europese Unie"
    assert found["eu-2025-0002-cod"]["lexscope"].endswith("/dossier/eu-2025-0002-cod.html")


@pytest.mark.parametrize("sign", "=+-@＝＋－＠")
def test_csv_bevat_geen_formules(export, dataset, sign):
    record = dataset.records["nl-36932"]
    record["title"] = f' \r\n\t{sign}HYPERLINK("https://example.com";"x")'
    record["responsible"] = [f"{sign}1+1"]
    record["identifiers"]["zaak"] = [f"\x00{sign}1", "2"]
    row = next(row for row in rows(export()) if row["id"] == "nl-36932")
    assert row["titel"] == f'\'{sign}HYPERLINK("https://example.com";"x")'
    assert row["verantwoordelijk"] == f"'{sign}1+1"
    assert row["zaak"] == f"'{sign}1 | 2"


def test_zelfde_invoer_geeft_zelfde_uitvoer(export, dataset):
    before = copy.deepcopy(dataset)
    first, second = export("een"), export("twee")
    names = ("rss.xml", "rss/zorg.xml", "export/dossiers.json", "export/dossiers.csv")
    for name in names:
        assert (first / name).read_bytes() == (second / name).read_bytes()
    assert dataset == before


@pytest.fixture
def english_feeds(tmp_path, dataset):
    """Maak de Engelse feeds en geef de map."""

    def make():
        out = tmp_path / "en"
        out.mkdir()
        shown, _ = english.localize(dataset)
        names = load().names
        own = [Assignment(key, names[key], ()) for key in ("zorg", "energie")]
        sectors = {key: [] for key in dataset.records} | {"nl-stb-2026-1": own}
        exports.write_feeds(
            out,
            list(shown.records.values()),
            moment=NOW,
            short_title=lambda record: record["title"],
            sectors=sectors,
            translate=english.translate,
        )
        return out

    return make


def test_nederlands_bericht_houdt_de_soort_uit_de_gegevens(export):
    """Abonnees zien anders bij elk bericht een wijziging."""
    lines = own_items(export())[0].findtext("description").split("<br>")
    assert lines[1:3] == ["Soort: amvb", "Herkomst: Nederland"]
    assert lines[3].startswith("Huidige fase: gepubliceerd</p>")


def test_engelse_feed(english_feeds):
    out = english_feeds()
    names = sorted(str(p.relative_to(out)) for p in out.rglob("*.*"))
    # De agenda per dossier staat in `test_agenda.py`.
    assert [name for name in names if not re.fullmatch(r"dossier/[^/]+\.ics", name)] == [
        "agenda.ics",
        "rss.xml",
        "rss/energie.xml",
        "rss/zorg.xml",
    ]
    channel = feed(out)
    assert channel.findtext("title") == "LexScope: developments in legislation"
    assert channel.findtext("link") == "https://dalust.github.io/LexScope/en/"
    assert channel.findtext("language") == "en"
    assert channel.findtext("copyright").startswith("Dutch data: CC0 1.0.")
    assert "past 30 days" in channel.findtext("description")
    link = channel.find("{http://www.w3.org/2005/Atom}link")
    assert link.attrib["href"] == "https://dalust.github.io/LexScope/en/rss.xml"


def test_engels_bericht(english_feeds, dataset):
    dataset.records["nl-stb-2026-1"]["events"][0]["label"] = "Ondertekend"
    item = own_items(english_feeds())[0]
    assert item.findtext("title").startswith("Signed: ")
    assert item.findtext("link") == (
        "https://dalust.github.io/LexScope/en/dossier/nl-stb-2026-1.html"
    )
    assert item.findtext("guid") == (
        "tag:dalust.github.io,2026:LexScope/en/nl-stb-2026-1/gepubliceerd/2026-12-24"
    )
    lines = item.findtext("description").removeprefix("<p>").partition("</p>")[0].split("<br>")
    assert lines == [
        "Signed",
        "Type: Order in council",
        "Origin: The Netherlands",
        "Current stage: published",
    ]
    assert ">Official source</a>" in item.findtext("description")


def test_engelse_sectorfeed(english_feeds):
    channel = feed(english_feeds(), "rss/zorg.xml")
    name = "Health and social care"
    assert channel.findtext("title") == f"LexScope: developments in legislation ({name})"
    assert channel.findtext("description").startswith(f"{name}: developments in the past 30 days")


def test_engelse_feeds_hebben_dezelfde_berichten_en_nooit_dezelfde_guid(
    english_feeds, export, dataset
):
    budget = dataset.records["nl-stb-2026-1"] | {"id": "nl-36800-XV", "kind": "begrotingswet"}
    dataset.records = {"nl-36800-XV": budget, **dict(reversed(dataset.records.items()))}
    dutch, shown = export(), english_feeds()
    for name in ("rss.xml", "rss/zorg.xml"):
        guids = [
            [item.findtext("guid") for item in feed(out, name).iter("item")]
            for out in (dutch, shown)
        ]
        assert guids[0]
        assert guids[1] == [guid.replace("LexScope/", "LexScope/en/") for guid in guids[0]]
        assert not set(guids[0]) & set(guids[1])
