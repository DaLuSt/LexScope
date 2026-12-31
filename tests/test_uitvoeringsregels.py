"""Uitvoeringsregels van de EU die nog ingaan: ophalen, omzetten, controleren, bewaren en tonen."""

import copy
import json
import re
from datetime import date

import pytest

from lexscope.connectors import cellar
from lexscope.normalize import EU_RULES, uitvoeringsregels
from lexscope.site import figures
from lexscope.site.build import build
from lexscope.store import files
from lexscope.validate import rules
from tests.test_site import check_links, main_part, page
from tests.test_update import RULE, changes, run

TODAY = date(2026, 12, 31)
PARTLY, REPEALED, LATER = "32023R0137", "32025R0214", "32025R2143"
FAILED = "2026-12-25T04:00:00+00:00"


@pytest.fixture
def ask(fixture_bytes):
    """Speel de vastgelegde antwoorden af, en onthoud wat er is gevraagd."""
    answers = json.loads(fixture_bytes("eu/uitvoeringsregels.json"))
    asked = []

    def get(url, params):
        query = params["query"]
        columns = re.search(r"SELECT DISTINCT (.*?) WHERE", query)[1]
        header, *rows = answers[columns]
        wanted = set(re.findall(r'"(3\w+)"\^\^xsd:string', query))
        asked.append((columns, wanted))
        kept = [row for row in rows if not wanted or row.partition(",")[0] in wanted]
        return "\n".join([header, *kept]).encode()

    get.asked = asked
    get.answers = answers
    return get


@pytest.fixture
def data(ask):
    return cellar.fetch_upcoming_rules(TODAY, runs=1, get=ask)


def listed(data):
    return uitvoeringsregels.normalize(data, TODAY.isoformat())


def test_echte_regels(data):
    items, waiting = listed(data)
    # Eerste datum vooraan. De ingetrokken regel ontbreekt.
    assert [item["id"] for item in items] == [PARTLY, LATER]
    assert waiting == []
    later = items[1]
    assert later["dates"] == [{"date": "2029-01-01", "kind": "application", "partly": False}]
    assert later["published"] == "2025-10-24"
    assert later["titles"]["nl"].startswith("Uitvoeringsverordening (EU) 2025/2143 van de Comm")
    assert later["titles"]["en"].startswith("Commission Implementing Regulation (EU) 2025/2143")
    (base,) = later["based_on"]
    assert base["titles"]["nl"].startswith("Verordening (EU)")
    assert base["url"].endswith(f"CELEX:{base['id']}")
    assert rules.check_eu_rules(items) == []


def test_datum_voor_een_deel(data):
    dates = listed(data)[0][0]["dates"]
    assert dates[0] == {"date": "2026-12-31", "kind": "application", "partly": True}
    assert [found["date"][:4] for found in dates] == [
        "2026",
        "2027",
        "2028",
        "2029",
        "2030",
        "2031",
    ]
    assert all(found["partly"] for found in dates)
    # Geldt dezelfde datum ook voor het geheel, dan staat ze er één keer.
    found = [entry for entry in data["rules"][PARTLY]["dates"] if entry["date"] == "2025-01-01"]
    assert [entry["partly"] for entry in found] == [True, False]
    items, _ = uitvoeringsregels.normalize(data, "2025-01-01")
    dates = next(item["dates"] for item in items if item["id"] == PARTLY)
    assert [entry["partly"] for entry in dates if entry["date"] == "2025-01-01"] == [False]


def test_vraagt_alleen_uitvoeringsregels_vanaf_vandaag(ask, data):
    scope = cellar.UPCOMING_RULES
    assert all(f"/{kind}>" in scope for kind in ("REG_IMPL", "REG_DEL", "DIR_IMPL", "DIR_DEL"))
    assert "/REG>" not in scope and "/DIR>" not in scope
    assert data["rules"][REPEALED]["end_of_validity"] == ["2026-12-31"]
    assert ask.asked[0] == ("?celex", set())


def test_bekende_regel_en_titel(ask, data):
    """Een server die achterloopt noemt een regel niet. Titels vragen we maar één keer."""
    items, _ = listed(data)
    ask.answers["?celex"] = ["celex", LATER]
    ask.asked.clear()
    again = cellar.fetch_upcoming_rules(TODAY, items, runs=1, get=ask)
    assert listed(again)[0] == items
    assert not any("?title" in columns for columns, _ in ask.asked)
    # Is de laatste datum voorbij, dan vragen we er niet meer naar.
    later = cellar.fetch_upcoming_rules(date(2031, 1, 2), items, runs=1, get=ask)
    assert set(later["rules"]) == {LATER}


def test_zonder_titel_wacht_een_regel(data):
    del data["titles"][LATER]
    items, waiting = listed(data)
    assert ([item["id"] for item in items], waiting) == ([PARTLY], [LATER])


def test_andere_soort_wacht(data):
    data["rules"][LATER]["type"] = ["REG"]
    assert listed(data)[1] == [LATER]


def test_kijkt_hoogstens_vijftien_jaar_vooruit(data):
    dates = data["rules"][LATER]["dates"] = [
        {"date": day, "kind": "application", "partly": False}
        for day in ("1001-01-01", "2041-12-31", "2042-01-01", "9999-12-31")
    ]
    assert listed(data)[0][-1]["dates"] == [dates[1]]


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"dates": []}, "should be non-empty"),
        ({"dates": [{"date": "2027-02-30", "kind": "in_force", "partly": False}]}, "ongeldige dat"),
        ({"titles": {}}, "should be non-empty"),
        ({"url": "https://example.org/"}, "does not match"),
        ({"id": PARTLY}, f"{PARTLY} komt vaker voor"),
    ],
)
def test_onmogelijke_lijst_wordt_geweigerd(data, change, message):
    items, _ = listed(data)
    items[1].update(change)
    assert any(message in found for found in rules.check_eu_rules(items))


def filled(raw, numbers=range(100, 140), **changes):
    """Een lijst die lang genoeg is om een afwijking te kunnen zien."""
    fetched = {"rules": {}, "titles": dict(RULE["titles"])}
    for number in numbers:
        celex = f"32026R{number:04}"
        rule = copy.deepcopy(RULE["rules"]["32026R0900"])
        fetched["rules"][celex] = rule | {"celex": celex} | changes
        fetched["titles"][celex] = {"nl": f"Uitvoeringsregel {number}"}
    raw[EU_RULES] = fetched
    return raw


def ids(root):
    return {item["id"] for item in files.read(root).eu_rules["items"]}


def test_staat_los_van_de_dossiers(tmp_path, raw):
    run(tmp_path, filled(raw))
    dataset = files.read(tmp_path)
    assert len(dataset.eu_rules.pop("items")) == 40
    assert dataset.eu_rules == {
        "status": "in orde",
        "last_attempt": "2026-12-24T04:00:00+00:00",
        "data_from": "2026-12-24T04:00:00+00:00",
        "last_error": None,
    }
    assert EU_RULES not in dataset.sources | dataset.raw
    assert not any("32026R0100" in json.dumps(record) for record in dataset.records.values())


def fails(raw):
    return {"failing": [EU_RULES]}


def loses(raw):
    for number in (100, 101):
        del raw[EU_RULES]["rules"][f"32026R0{number}"]
    return {}


def loses_dates(raw):
    for number in (100, 101):
        raw[EU_RULES]["rules"][f"32026R0{number}"]["dates"] = []
    return {}


def grows(raw):
    old = filled({}, range(200, 207), published=["2026-01-02"])[EU_RULES]
    for name in ("rules", "titles"):
        raw[EU_RULES][name] |= old[name]
    return {}


def empties(raw):
    raw[EU_RULES]["rules"] = {}
    return {}


def breaks(raw):
    del raw[EU_RULES]["titles"]
    return {}


@pytest.mark.parametrize(
    ("harm", "status", "message"),
    [
        (fails, "storing", "HTTP 503"),
        (loses, "afwijking", "2 van de 40 bekende records ontbreken"),
        (loses_dates, "afwijking", "2 van de 40 bekende records ontbreken"),
        (grows, "afwijking", "7 records meer dan de vorige 40"),
        (empties, "afwijking", "geen records ontvangen"),
        (breaks, "afwijking", "verwerking mislukt: KeyError"),
    ],
)
def test_probleem_met_de_lijst_raakt_de_dossiers_niet(tmp_path, raw, harm, status, message):
    run(tmp_path, filled(raw))
    before = files.read(tmp_path).eu_rules
    report = run(tmp_path, raw, days=1, **harm(raw))
    after = files.read(tmp_path).eu_rules
    assert report.published and changes(tmp_path) == []
    assert (after["items"], after["data_from"]) == (before["items"], before["data_from"])
    assert (after["status"], after["last_attempt"]) == (status, FAILED)
    assert message in after["last_error"]["message"]
    (signal,) = [s for s in report.signals if s.source == EU_RULES and s.active]
    assert signal.kind == status


def test_nagekeken_afwijking(tmp_path, raw):
    run(tmp_path, filled(raw))
    loses(raw)
    run(tmp_path, raw, days=1)
    run(tmp_path, raw, days=2, accept=[EU_RULES])
    assert files.read(tmp_path).eu_rules["status"] == "in orde"
    assert len(ids(tmp_path)) == 38


def test_wat_vanzelf_wisselt_is_geen_afwijking(tmp_path, raw):
    """Regels gaan in, worden ingetrokken, en er verschijnen veel nieuwe tegelijk."""
    run(tmp_path, filled(raw))
    found = raw[EU_RULES]
    for number in range(100, 110):
        found["rules"][f"32026R0{number}"]["dates"][0]["date"] = "2026-12-24"
    for number in range(110, 115):
        found["rules"][f"32026R0{number}"]["end_of_validity"] = ["2026-12-31"]
    new = filled({}, range(200, 220), published=["2026-12-15"])[EU_RULES]
    for name in ("rules", "titles"):
        found[name] |= new[name]
    run(tmp_path, raw, days=1)
    assert files.read(tmp_path).eu_rules["status"] == "in orde"
    assert len(ids(tmp_path)) == 40 - 15 + 20


def test_ingegane_regel_telt_niet_als_verlies(tmp_path, raw):
    dates = [{"date": "2026-12-24", "kind": "application", "partly": False}]
    run(tmp_path, filled(raw, dates=dates))
    filled(raw, range(140, 180), published=["2026-12-20"])
    run(tmp_path, raw, days=1)
    assert files.read(tmp_path).eu_rules["status"] == "in orde"


@pytest.fixture
def dataset(tmp_path, raw):
    run(tmp_path / "data", raw)
    return files.read(tmp_path / "data")


def rule(number, *dates, **changes):
    return {
        "id": f"32026R{number:04}",
        "titles": {"nl": f"Regel {number}", "en": f"Rule {number}"},
        "published": "2026-12-01",
        "dates": [{"date": d, "kind": kind, "partly": partly} for d, kind, partly in dates],
        "based_on": [],
        "url": f"https://eur-lex.europa.eu/legal-content/NL/TXT/?uri=CELEX:32026R{number:04}",
    } | changes


def test_ordent_op_eerste_komende_datum():
    items = [
        rule(1, ("2026-12-01", "in_force", False), ("2028-01-01", "application", False)),
        rule(2, ("2027-02-01", "application", True), ("2027-02-01", "in_force", False)),
        rule(3, ("2026-12-01", "in_force", False)),
    ]
    found = figures.starting(items, "2026-12-24")
    assert {year: [item["id"] for item, _ in rows] for year, rows in found.items()} == {
        "2027": ["32026R0002"],
        "2028": ["32026R0001"],
    }
    ((_, days),) = found["2027"]
    assert days == [("2027-02-01", ["Van toepassing voor een deel", "Inwerkingtreding"])]


def test_pagina(tmp_path, dataset):
    known = "32026R0001"  # Hiervan heeft LexScope een dossier.
    owner = next(
        key
        for key, record in dataset.records.items()
        if known in record["identifiers"].get("celex", [])
    )
    link = "https://eur-lex.europa.eu/legal-content/NL/TXT/?uri=CELEX:"
    bases = [
        {"id": number, "titles": titles, "url": f"{link}{number}"}
        for number, titles in ((known, {"nl": "Basis"}), ("32013R0001", {}))
    ]
    dataset.eu_rules["items"] = [
        rule(1, ("2027-01-01", "application", False), titles={"nl": "<b>Regel</b>"}),
        rule(2, ("2027-03-01", "in_force", False), based_on=bases),
    ]
    build(dataset, tmp_path / "site")
    html = main_part((tmp_path / "site/uitvoeringsregels.html").read_text())
    assert "&lt;b&gt;Regel&lt;/b&gt;" in html and "<b>" not in html
    assert f'href="{link}32026R0002"' in html
    assert f'href="dossier/{owner}.html"' in html
    assert f'href="{link}32013R0001"' in html and ">32013R0001<" in html
    english = (tmp_path / "site/en/uitvoeringsregels.html").read_text()
    assert '<span lang="nl">&lt;b&gt;Regel&lt;/b&gt;</span>' in english
    assert "/EN/TXT/?uri=CELEX:32026R0002" in english and "Rule 2" in english
    for name in ("index.html", "over.html", "en/index.html", "en/over.html"):
        assert 'href="uitvoeringsregels.html"' in (tmp_path / "site" / name).read_text()
    check_links(tmp_path / "site")


@pytest.mark.parametrize("state", [{}, {"data_from": None, "status": "storing", "items": []}])
def test_nog_nooit_opgehaald(tmp_path, dataset, state):
    dataset.eu_rules = dataset.eu_rules | state if state else {}
    html = page(dataset, tmp_path / "site", "uitvoeringsregels.html")
    assert "Deze lijst is nog niet beschikbaar." in html and "<ol" not in main_part(html)
    others = [p for p in (tmp_path / "site").rglob("*.html") if p.name != "uitvoeringsregels.html"]
    assert not any('uitvoeringsregels.html"' in path.read_text() for path in others)


def test_na_een_mislukte_controle(tmp_path, dataset):
    error = {"time": FAILED, "kind": "storing", "message": "<img src=x onerror=alert(1)>"}
    dataset.eu_rules |= {"status": "storing", "last_attempt": FAILED, "last_error": error}
    html = main_part(page(dataset, tmp_path / "site", "uitvoeringsregels.html"))
    assert "Op 25 december 2026, 05:00 uur lukte het bijwerken niet." in html
    assert "Je ziet de lijst van 24 december 2026, 05:00 uur." in html
    assert "<img" not in html


def test_verandert_de_rest_van_de_website_niet(tmp_path, dataset):
    """De lijst telt niet mee in cijfers, zoekindex, feeds en exports."""
    build(dataset, tmp_path / "met")
    dataset.eu_rules["items"] = []
    build(dataset, tmp_path / "zonder")
    differ = {
        path.relative_to(tmp_path / "met").as_posix()
        for path in (tmp_path / "met").rglob("*")
        if path.is_file()
        and path.read_bytes()
        != (tmp_path / "zonder" / path.relative_to(tmp_path / "met")).read_bytes()
    }
    assert differ == {"uitvoeringsregels.html", "en/uitvoeringsregels.html"}
