"""De agenda: juiste datums, vaste kenmerken, en bestand tegen vijandige tekst uit een bron."""

import copy
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from lexscope.site import agenda
from lexscope.site.build import build
from lexscope.site.exports import GUID, Edition
from lexscope.store import files
from tests.test_update import run

NOW = datetime(2026, 12, 24, 5, tzinfo=ZoneInfo("Europe/Amsterdam"))
RECORD = {
    "id": "nl-1",
    "origin": "nl",
    "kind": "wet",
    "title": "Wet A",
    "url": "https://voorbeeld.nl/1",
    "status": {"phase": "gepubliceerd"},
}


def event(day, kind="in-werking", label="Inwerkingtreding", status="vastgesteld"):
    return {"date": day, "kind": kind, "label": label, "date_status": status}


def read(path):
    """Lees een agendabestand zoals een agendaprogramma dat doet: `[{naam: waarde}]`."""
    content = path.read_bytes()
    lines = content.split(b"\r\n")
    assert lines.pop() == b"" and not any(b"\n" in line or b"\r" in line for line in lines)
    assert max(map(len, lines)) <= 75
    text = content.decode().replace("\r\n ", "").splitlines()
    assert text[0] == "BEGIN:VCALENDAR" and text[-1] == "END:VCALENDAR"
    found = []
    for line in text:
        name, _, value = line.partition(":")
        if line == "BEGIN:VEVENT":
            found.append({})
        elif found and line not in ("END:VEVENT", "END:VCALENDAR"):
            assert name not in found[-1]
            found[-1][name] = value
    assert text.count("BEGIN:VEVENT") == text.count("END:VEVENT") == len(found)
    return found


@pytest.fixture
def write(tmp_path):
    def make(*events, name="site", moment=NOW, **changes):
        out = tmp_path / name
        out.mkdir()
        edition = Edition(moment, lambda record: record["title"], {}, "https://voorbeeld.nl/")
        agenda.write(out, [RECORD | {"events": list(events)} | changes], edition)
        return out

    return make


def test_alleen_datums_vanaf_vandaag(write):
    out = write(
        event("2026-12-23"),
        event("2026-12-24"),
        event("2027-07-01", "omzettingstermijn", "Termijn"),
        event("2027-08-01", "tk-vergadering", "Debat"),
        event(None, "toepassing", "Van toepassing", "onbekend"),
    )
    days = [item["DTSTART;VALUE=DATE"] for item in read(out / "agenda.ics")]
    assert days == ["20261224", "20270701"]
    # Bij het dossier zelf staat elke komende datum.
    days = [item["DTSTART;VALUE=DATE"] for item in read(out / "dossier/nl-1.ics")]
    assert days == ["20261224", "20270701", "20270801"]


def test_afspraak(write):
    (item,) = read(write(event("2026-12-31")) / "agenda.ics")
    assert item == {
        "UID": f"{GUID}nl-1/in-werking/1",
        "DTSTAMP": "20261224T040000Z",
        "DTSTART;VALUE=DATE": "20261231",
        "DTEND;VALUE=DATE": "20270101",
        "SUMMARY": "Inwerkingtreding: Wet A",
        "DESCRIPTION": (
            "Soort: wet\\nHerkomst: Nederland\\nHuidige fase: gepubliceerd\\n"
            "LexScope: https://voorbeeld.nl/dossier/nl-1.html\\n"
            "Officiële bron: https://voorbeeld.nl/1"
        ),
        "URL": "https://voorbeeld.nl/dossier/nl-1.html",
        "STATUS": "CONFIRMED",
        "TRANSP": "TRANSPARENT",
    }


def test_een_verwachte_datum_heet_verwacht(write):
    out = write(
        event("2027-01-01", status="verwacht"),
        event("2027-02-01", label="Artikel 1", status="verwacht"),
        event("2027-02-01", label="Artikel 2"),
    )
    expected, fixed = read(out / "agenda.ics")
    assert expected["SUMMARY"] == "Verwacht: Inwerkingtreding: Wet A"
    assert expected["STATUS"] == "TENTATIVE"
    # Is één stap op die dag vastgesteld, dan staat de datum vast.
    assert fixed["SUMMARY"] == "Artikel 1 · Artikel 2: Wet A" and fixed["STATUS"] == "CONFIRMED"


def test_een_verschoven_datum_is_dezelfde_afspraak(write):
    past = event("2026-01-01")
    before = read(write(past, event("2027-01-01", status="verwacht")) / "agenda.ics")
    after = read(write(past, event("2027-04-01"), name="na") / "agenda.ics")
    assert [item["UID"] for item in before] == [item["UID"] for item in after]
    assert before[0]["UID"].endswith("/in-werking/2")
    # Ook als de eerste datum intussen voorbij is.
    later = write(
        event("2026-12-25"), event("2027-01-01"), name="later", moment=NOW.replace(day=26)
    )
    assert read(later / "agenda.ics")[0]["UID"] == before[0]["UID"]


def test_vijandige_tekst_blijft_tekst(write):
    title = "A\r\nEND:VEVENT\nX-KWAAD:1;b,c\\n\x00\x0b" + "é€😀" * 60
    (item,) = read(write(event("2027-01-01"), title=title) / "agenda.ics")
    assert "X-KWAAD" not in item
    assert item["SUMMARY"] == (
        "Inwerkingtreding: A\\nEND:VEVENT\\nX-KWAAD:1\\;b\\,c\\\\n" + "é€😀" * 60
    )


def test_een_dossier_zonder_datum_heeft_geen_bestand(write):
    out = write(event("2026-12-23"))
    assert read(out / "agenda.ics") == [] and not list((out / "dossier").iterdir())


def test_een_begrotingswet_staat_alleen_bij_het_dossier(write):
    out = write(event("2027-01-01"), kind="begrotingswet")
    assert read(out / "agenda.ics") == [] and len(read(out / "dossier/nl-1.ics")) == 1


def test_de_website_linkt_naar_de_agenda_in_beide_talen(tmp_path, raw):
    run(tmp_path / "data", raw)
    dataset = files.read(tmp_path / "data")
    record = dataset.records["nl-36777"]
    first = copy.deepcopy(record["events"][0])
    changes = {"kind": "in-werking", "label": "Inwerkingtreding", "date_status": "verwacht"}
    record["events"].append(first | changes | {"date": "2099-01-01"})
    build(dataset, tmp_path / "site")
    names = {}
    for folder, start in (("", "Verwacht: Inwerkingtreding: "), ("en/", "Expected: Entry into ")):
        site = tmp_path / "site" / folder
        assert 'href="agenda.ics"' in (site / "over.html").read_text()
        for key in dataset.records:
            linked = f'href="{key}.ics"' in (site / f"dossier/{key}.html").read_text()
            assert linked == (site / f"dossier/{key}.ics").exists()
        (item,) = [i for i in read(site / "agenda.ics") if "nl-36777" in i["URL"]]
        assert item["SUMMARY"].startswith(start)
        assert item["URL"] == f"https://dalust.github.io/LexScope/{folder}dossier/nl-36777.html"
        names[folder] = item["UID"]
    # Wie beide agenda's heeft, ziet beide afspraken.
    assert names[""] != names["en/"]
