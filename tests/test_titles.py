"""EU-titels in een lijst: het onderwerp vooraan. De titels zijn echt, en soms ingekort."""

import csv
import io
import json

import pytest

from lexscope.site import build as site
from lexscope.site import search
from lexscope.site.titles import without_opening
from lexscope.store import files
from tests.test_update import run

BY_BOTH = "van het Europees Parlement en de Raad"
FULL = (
    f"Verordening (EU) 2026/2817 {BY_BOTH} van 16 december 2026"
    " tot wijziging van Verordening (EU) 2019/1753"
)
SHORT = "Verordening (EU) 2026/2817 tot wijziging van Verordening (EU) 2019/1753"


@pytest.mark.parametrize(
    ("language", "title", "kept", "omitted"),
    [
        ("nl", FULL, SHORT, f"{BY_BOTH} van 16 december 2026"),
        (
            "nl",
            "Voorstel voor een RICHTLIJN VAN DE RAAD tot herstructurering van de Unieregeling",
            "Voorstel voor een RICHTLIJN tot herstructurering van de Unieregeling",
            "VAN DE RAAD",
        ),
        (
            # Met een vaste spatie, zoals de bron die soms geeft.
            "nl",
            "Verordening (EU) 2025/2270 van de Commissie van 4\xa0november 2025 tot vaststelling",
            "Verordening (EU) 2025/2270 tot vaststelling",
            "van de Commissie van 4 november 2025",
        ),
        (
            "nl",
            "Uitvoeringsverordening (EU) 2025/1434 van de Raad van 15 juli 2025 tot uitvoering",
            "Uitvoeringsverordening (EU) 2025/1434 tot uitvoering",
            "van de Raad van 15 juli 2025",
        ),
        (
            "en",
            "Council Regulation (EU) 2025/2041 of 13 October 2025 amending a Regulation",
            "Regulation (EU) 2025/2041 amending a Regulation",
            "Council of 13 October 2025",
        ),
        (
            "en",
            "Regulation (EU, Euratom) 2026/1 of the European Parliament and of the Council"
            " of 3 February 2026 on the budget",
            "Regulation (EU, Euratom) 2026/1 on the budget",
            "of the European Parliament and of the Council of 3 February 2026",
        ),
        (
            "en",
            "Proposal for a COUNCIL DIRECTIVE restructuring the Union framework",
            "Proposal for a DIRECTIVE restructuring the Union framework",
            "COUNCIL",
        ),
        # Verzonnen, want zulke dossiers zijn er nog niet: het soort handeling blijft altijd staan.
        (
            "nl",
            "Gedelegeerde Verordening (EU) 2026/1 van de Commissie van 3 mei 2026 tot aanvulling",
            "Gedelegeerde Verordening (EU) 2026/1 tot aanvulling",
            "van de Commissie van 3 mei 2026",
        ),
        (
            "en",
            "Commission Delegated Regulation (EU) 2026/1 of 3 May 2026 supplementing a Directive",
            "Delegated Regulation (EU) 2026/1 supplementing a Directive",
            "Commission of 3 May 2026",
        ),
        (
            "en",
            "Council Implementing Regulation (EU) 2026/1 of 3 May 2026 implementing a Regulation",
            "Implementing Regulation (EU) 2026/1 implementing a Regulation",
            "Council of 3 May 2026",
        ),
        (
            "nl",
            "Verordening (EU) 2026/1 van de Europese Centrale Bank van 3 mei 2026 over statistiek",
            "Verordening (EU) 2026/1 over statistiek",
            "van de Europese Centrale Bank van 3 mei 2026",
        ),
        (
            "en",
            "Regulation (EU) 2026/1 of the European Central Bank of 3 May 2026 on statistics",
            "Regulation (EU) 2026/1 on statistics",
            "of the European Central Bank of 3 May 2026",
        ),
    ],
)
def test_instelling_en_datum_vallen_weg(language, title, kept, omitted):
    assert without_opening(title, language) == (kept, omitted)


@pytest.mark.parametrize(
    ("language", "title"),
    [
        ("nl", SHORT),
        # Niet helemaal herkend: dan blijft alles staan.
        ("nl", "Verordening (EU) 2026/1 van de Raad van Europa van 3 mei 2026 inzake handel"),
        ("nl", "Verordening (EU) 2026/1 van de Raad en de Commissie van 3 mei 2026 inzake handel"),
        ("nl", "Verordening (EU) 2026/1 van de Raad van 2026-05-03 inzake handel"),
        ("nl", "Besluit (EU) 2026/1 van de Raad van 3 mei 2026 inzake handel"),
        ("nl", "Verordening (EU) 2026/1 van de Raad van 3 mei 2026"),
        ("en", "Council Regulation (EU) 2026/1 of the 3rd of May 2026 amending trade"),
        ("en", "Regulation (EU) 2026/1 of the Council of Europe on trade"),
        # Een titel in een andere taal, of de instelling pas in het onderwerp.
        ("en", FULL),
        ("fr", "Règlement (UE) 2026/1 du Conseil du 3 mai 2026 relatif au commerce"),
        ("nl", "Wijziging van de Wet over de Verordening van de Raad inzake handel"),
    ],
)
def test_onbekende_aanhef_verandert_niet(language, title):
    assert without_opening(title, language) == (title, "")


@pytest.mark.parametrize(
    ("listed", "title", "kept"),
    [
        (SHORT, FULL, ["", f"{BY_BOTH} van 16 december 2026"]),
        (
            SHORT.removesuffix(" (EU) 2019/1753") + search.CUT,
            FULL,
            [" (EU) 2019/1753", f"{BY_BOTH} van 16 december 2026"],
        ),
    ],
)
def test_weggelaten_woorden_blijven_vindbaar(listed, title, kept):
    assert search.other_titles(listed, [title, title], "nl") == [kept]


@pytest.fixture
def out(tmp_path, raw):
    run(tmp_path / "data", raw)
    dataset = files.read(tmp_path / "data")
    dataset.records["eu-2025-0001-cod"].update(title=FULL, language="nl")
    # Een Nederlandse wet houdt haar titel, ook als die op een EU-titel lijkt.
    dataset.records["nl-stb-2026-1"].update(title=FULL, alternative_titles=[])
    site.build(dataset, tmp_path / "site")
    return tmp_path / "site"


def test_alleen_lijsten_laten_de_aanhef_weg(out):
    rows = {row["id"]: row["titel"] for row in json.loads((out / "zoekindex.json").read_text())}
    assert rows["eu-2025-0001-cod"] == SHORT and rows["nl-stb-2026-1"] == FULL
    link = '<a href="dossier/eu-2025-0001-cod.html">{}</a>'
    assert link.format(SHORT) in (out / "alle-dossiers.html").read_text()
    page = (out / "dossier/eu-2025-0001-cod.html").read_text()
    assert f"{FULL}</h1>" in page
    records = csv.DictReader(
        io.StringIO((out / "export/dossiers.csv").read_text("utf-8-sig")), delimiter=";"
    )
    (row,) = [row for row in records if row["id"] == "eu-2025-0001-cod"]
    assert row["titel"] == row["korte_titel"] == FULL
