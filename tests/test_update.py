"""De hele keten na het ophalen: storing, afwijking, herstel en historie."""

import copy
import json
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from lexscope import config
from lexscope import update as pipeline
from lexscope.ingest import Outcome
from lexscope.monitor.signals import Signal
from lexscope.normalize import EU_RULES, RULES_VERSION, VOORHANG
from lexscope.store import files
from lexscope.update import SOURCES, update
from tests.test_normalize_netherlands import law

START = datetime(2026, 12, 24, 4, tzinfo=UTC)
SETTINGS = config.load(Path(__file__).parent.parent / "config.toml")


CASE = {
    "Nummer": "2026Z00001",
    "Onderwerp": "Ontwerpbesluit",
    "Voorhang": "Artikel 1 van de Wet (lichte voorhang)",
    "Termijn": "2027-01-20T00:00:00+01:00",
    "Document": [
        {"Soort": "Brief regering", "Nummer": "2026D00001", "Datum": "2026-12-20T00:00:00+01:00"}
    ],
}

RULE = {
    "rules": {
        "32026R0900": {
            "celex": "32026R0900",
            "type": ["REG_IMPL"],
            "document_date": ["2026-12-01"],
            "published": ["2026-12-02"],
            "end_of_validity": ["9999-12-31"],
            "dates": [{"date": "2027-06-01", "kind": "application", "partly": False}],
            "based_on": ["32013R0900"],
        }
    },
    "titles": {
        "32026R0900": {"nl": "Uitvoeringsverordening", "en": "Implementing Regulation"},
        "32013R0900": {"nl": "Basisverordening", "en": "Basic Regulation"},
    },
}


def run(root, raw, *, days=0, failing=(), accept=()):
    raw = {VOORHANG: [CASE], EU_RULES: RULE, **raw}

    def fetch_all(since, previous, today):
        return {
            name: Outcome(name, None, "HTTP 503", 0)
            if name in failing
            else Outcome(name, copy.deepcopy(raw[name]), None, 0)
            for name in (*SOURCES, VOORHANG, EU_RULES)
        }

    return update(root, SETTINGS, START + timedelta(days=days), accept=accept, fetch_all=fetch_all)


def snapshot(root):
    """Alles behalve de toestand van de bronnen en de lijsten naast de dossiers."""
    return {
        path.relative_to(root).as_posix(): path.read_text()
        for path in root.rglob("*.json")
        if path.name not in ("bronnen.json", "voorhang.json", "uitvoeringsregels.json")
    }


def spoil(raw):
    """Gebreken bij twee bronnen tegelijk. Dan is er niet één aan te wijzen als oorzaak."""
    raw["officiele-publicaties"][0]["url"] = "javascript:alert(1)"
    raw["eu-cellar"]["acts"]["32026R0001"]["in_force"] = ["2026-02-30"]


def changes(root):
    return [item for path in sorted(root.glob("wijzigingen/*.json")) for item in files._load(path)]


def test_eerste_keer(tmp_path, raw):
    assert run(tmp_path, raw).published
    dataset = files.read(tmp_path)
    assert len(dataset.records) == 34
    assert dataset.meta["dossiers"] == 34
    assert {state["status"] for state in dataset.sources.values()} == {"in orde"}
    assert dataset.sources["tweede-kamer"]["last_success"] == "2026-12-24T04:00:00+00:00"
    assert changes(tmp_path) == []


def test_zonder_eerdere_gegevens_wordt_een_onvolledige_set_niet_gepubliceerd(tmp_path, raw):
    report = run(tmp_path, raw, failing=["bwb"])
    assert not report.published
    assert "nog geen gegevens van bwb" in report.lines[-1]
    assert snapshot(tmp_path) == {}


def test_storing_en_herstel(tmp_path, raw):
    run(tmp_path, raw)
    before = files.read(tmp_path)

    assert run(tmp_path, raw, days=1, failing=["eu-cellar"]).published
    down = files.read(tmp_path)
    assert down.records == before.records
    state = down.sources["eu-cellar"]
    assert (state["status"], state["failures"]) == ("storing", 1)
    assert state["last_success"] == before.sources["eu-cellar"]["last_success"]
    assert state["last_error"]["message"] == "HTTP 503"
    assert down.sources["bwb"]["status"] == "in orde"

    run(tmp_path, raw, days=2)
    state = files.read(tmp_path).sources["eu-cellar"]
    assert (state["status"], state["failures"]) == ("in orde", 0)
    assert state["last_success"].startswith("2026-12-26")


def test_onmogelijke_vervaldag_houdt_alleen_het_bwb_tegen(tmp_path, raw):
    run(tmp_path, raw)
    before = files.read(tmp_path).records
    changes_by_regulation = raw["bwb"]["changes"]
    template = next(iter(changes_by_regulation.values()))[0]
    lapse = {"change": "intrekking-regeling", "date": "2027-02-30", "lapsed": True}
    changes_by_regulation["BWBR0099999"] = [{**template, "regulation": "BWBR0099999", **lapse}]
    assert run(tmp_path, raw, days=1).published
    after = files.read(tmp_path)
    assert after.records == before
    assert {name for name, s in after.sources.items() if s["status"] != "in orde"} == {"bwb"}
    assert "ongeldige datum" in after.sources["bwb"]["last_error"]["message"]


@pytest.mark.parametrize(
    ("size", "message"), [(0, "geen records"), (20, "10 van de 30 bekende records ontbreken")]
)
def test_halve_of_lege_bron_vervangt_niets(tmp_path, raw, size, message):
    run(tmp_path, raw)
    before = files.read(tmp_path).records
    raw["officiele-publicaties"] = raw["officiele-publicaties"][:size]
    run(tmp_path, raw, days=1)
    after = files.read(tmp_path)
    assert after.records == before
    assert after.sources["officiele-publicaties"]["status"] == "afwijking"
    assert message in after.sources["officiele-publicaties"]["last_error"]["message"]


def test_bewaarde_handelingen_verbergen_geen_groot_verlies(tmp_path, raw):
    run(tmp_path, raw)
    for act in raw["eu-cellar"]["acts"].values():
        act["missing"] = 1
    run(tmp_path, raw, days=1)
    state = files.read(tmp_path).sources["eu-cellar"]
    assert state["status"] == "afwijking"
    assert "bekende records ontbreken" in state["last_error"]["message"]


def without_dossier_facts(raw):
    """Op 25 december 2026 miste het EU-endpoint bij de helft van de voorstellen deze velden."""
    proposals = raw["eu-cellar"]["proposals"]
    example = proposals["52025PC0002"]
    for n in range(100, 106):
        proposals[f"52025PC0{n}"] = copy.deepcopy(example) | {"celex": f"52025PC0{n}"}
        for field in ("procedure", "flag_pending", "flag_withdrawn"):
            proposals[f"52025PC0{n}"].pop(field, None)


def test_onvolledige_voorstellen_worden_geweigerd(tmp_path, raw):
    without_dossier_facts(raw)
    message = "van de 8 voorstellen missen hun procedurenummer of status"
    # Ook de eerste keer, want zonder procedurenummer krijgen dossiers een verkeerd adres.
    report = run(tmp_path, raw)
    assert not report.published
    source = files.read(tmp_path).sources["eu-cellar"]
    assert source["status"] == "afwijking"
    assert message in source["last_error"]["message"]


def test_onvolledige_voorstellen_houden_andere_bronnen_niet_tegen(tmp_path, raw):
    run(tmp_path, raw)
    before = files.read(tmp_path)
    without_dossier_facts(raw)
    assert run(tmp_path, raw, days=1).published
    after = files.read(tmp_path)
    assert after.raw["eu-cellar"] == before.raw["eu-cellar"]
    assert "procedurenummer" in after.sources["eu-cellar"]["last_error"]["message"]
    assert after.sources["eu-cellar"]["status"] == "afwijking"
    assert after.sources["tweede-kamer"]["status"] == "in orde"


def test_nagekeken_afwijking_kan_worden_geaccepteerd(tmp_path, raw):
    run(tmp_path, raw)
    raw["officiele-publicaties"] += [
        law(f"stb-2026-{n}", type="AMvB", dossiers=[]) for n in range(100, 120)
    ]
    run(tmp_path, raw, days=1)
    assert len(files.read(tmp_path).records) == 34
    run(tmp_path, raw, days=2, accept=["officiele-publicaties"])
    assert len(files.read(tmp_path).records) == 54


def test_ongeldig_dossier_blokkeert_publicatie(tmp_path, raw):
    run(tmp_path, raw)
    before = snapshot(tmp_path)
    spoil(raw)
    report = run(tmp_path, raw, days=1)
    assert not report.published
    assert any("nl-stb-2026-1: $" in line for line in report.lines)
    assert snapshot(tmp_path) == before
    assert files.read(tmp_path).sources["bwb"]["last_success"].startswith("2026-12-25")


def test_massale_statuswijziging_is_een_afwijking(tmp_path, raw):
    run(tmp_path, raw)
    before = files.read(tmp_path)
    for change in raw["bwb"]["changes"]["BWBR0000001"]:
        change["date"] = "2026-12-01"
    assert run(tmp_path, raw, days=1).published
    after = files.read(tmp_path)
    assert after.records == before.records
    assert after.raw["bwb"] == before.raw["bwb"]
    state = after.sources["bwb"]
    assert (state["status"], state["failures"]) == ("afwijking", 1)
    assert "30 van de 34 dossiers kregen een andere fase" in state["last_error"]["message"]
    for name in ("last_success", "data_from"):
        assert state[name] == before.sources["bwb"][name]
    assert after.sources["tweede-kamer"]["data_from"].startswith("2026-12-25")

    # Een geaccepteerde bron wordt niet teruggezet; de dossiers vragen een eigen akkoord.
    assert not run(tmp_path, raw, days=2, accept=["bwb"]).published
    assert run(tmp_path, raw, days=3, accept=["dossiers"]).published
    assert files.read(tmp_path).raw["bwb"] == raw["bwb"]


def test_statuswijziging_zonder_nieuwe_gebeurtenis_telt_mee(tmp_path, raw):
    """Zonder bereikte datum komt een nieuwe fase uit de bron, niet door de kalender."""
    template = raw["tweede-kamer"][0] | {"Besluit": [], "Afgedaan": False}
    template["Document"] = [d for d in template["Document"] if d["Soort"] == "Voorstel van wet"]
    raw["tweede-kamer"] = [
        copy.deepcopy(template)
        | {
            "Id": str(n),
            "Nummer": f"Z{n}",
            "Kamerstukdossier": [template["Kamerstukdossier"][0] | {"Nummer": n}],
        }
        for n in range(40001, 40021)
    ]
    assert run(tmp_path, raw).published
    for bill in raw["tweede-kamer"]:
        bill["Afgedaan"] = True
    run(tmp_path, raw, days=1)
    state = files.read(tmp_path).sources["tweede-kamer"]
    assert "20 van de 52 dossiers kregen een andere fase" in state["last_error"]["message"]
    run(tmp_path, raw, days=2, accept=["dossiers"])
    causes = {item["cause"] for item in changes(tmp_path) if item["field"] == "status"}
    assert causes == {"bron"}


def test_zonder_eenduidige_oorzaak_wordt_er_niets_opgeslagen(tmp_path, raw):
    """Drie gewijzigde datums per bron mogen, zes samen niet. Dan is geen van beide de oorzaak."""
    run(tmp_path, raw)
    before = snapshot(tmp_path)
    for change in raw["bwb"]["changes"]["BWBR0000001"][:3]:
        change["date"] = "2027-02-01"
    for item in raw["officiele-publicaties"][3:6]:
        item["published"] = "2026-01-02"
    report = run(tmp_path, raw, days=1)
    assert report.lines[-1] == ("geblokkeerd: 6 van de 34 dossiers verloren een vaststaande datum")
    assert snapshot(tmp_path) == before
    assert {s["status"] for s in files.read(tmp_path).sources.values()} == {"in orde"}


def test_type_dat_ineens_verdwijnt_is_een_afwijking(tmp_path, raw):
    run(tmp_path, raw)
    for item in raw["officiele-publicaties"][:5]:
        item["type"] = "Onbekend"
    run(tmp_path, raw, days=1)
    after = files.read(tmp_path)
    assert after.sources["officiele-publicaties"]["status"] == "afwijking"
    assert not any(record["missing_checks"] for record in after.records.values())


def test_dubbel_id_blokkeert(tmp_path, raw):
    raw["tweede-kamer"][1]["Kamerstukdossier"] = raw["tweede-kamer"][0]["Kamerstukdossier"]
    report = run(tmp_path, raw)
    assert "geblokkeerd: nl-36932: ID komt 2 keer voor" in report.lines


def test_hernummerd_voorstel_houdt_zijn_historie(tmp_path, raw):
    run(tmp_path, raw)
    raw["tweede-kamer"][1]["Kamerstukdossier"][0]["Nummer"] = 99999
    assert run(tmp_path, raw, days=1).published
    dataset = files.read(tmp_path)
    assert dataset.sources["tweede-kamer"]["status"] == "in orde"
    assert "nl-36777" not in dataset.records
    assert dataset.meta["replaced"] == {"nl-36777": "nl-99999"}


def test_nieuwjaar_is_geen_afwijking(tmp_path, raw):
    """Dertig dossiers treden tegelijk in werking, zoals al in de tijdlijn stond."""
    run(tmp_path, raw)
    assert run(tmp_path, raw, days=8).published
    logged = changes(tmp_path)
    assert len(logged) == 30
    assert {(item["field"], item["cause"], item["date"]) for item in logged} == {
        ("status", "kalender", "2027-01-01")
    }


def test_wijziging_bewaart_oude_waarde_en_drie_datums(tmp_path, raw):
    run(tmp_path, raw)
    raw["eu-cellar"]["proposals"]["52025PC0002"]["events"] = [
        {"id": "1", "date": "2026-12-20", "type": "DELIB_WP_byCONSIL"}
    ]
    run(tmp_path, raw, days=1)
    event, status = changes(tmp_path)
    assert (event["field"], event["date"], event["discovered"]) == (
        "events",
        "2026-12-20",
        "2026-12-25",
    )
    assert "source_modified" in event
    assert (status["old"]["phase"], status["new"]["phase"]) == (
        "voorstel",
        "in behandeling bij Parlement en Raad",
    )
    assert status["cause"] == "bron"
    record = files.read(tmp_path).records["eu-2025-0002-cod"]
    assert [(event["kind"], event["discovered"]) for event in record["events"]] == [
        ("voorstel", "2026-12-24"),
        ("DELIB_WP_byCONSIL", "2026-12-25"),
    ]
    assert (record["first_fetched"], record["last_changed"]) == ("2026-12-24", "2026-12-25")


def test_nieuwe_soort_relatie_is_geen_wijziging_van_het_dossier(tmp_path, raw):
    """Een nieuwe regel die alleen relaties toevoegt, zegt niet dat er iets met de wet gebeurde."""
    celex = next(iter(raw["eu-cellar"]["acts"]))
    act = raw["eu-cellar"]["acts"][celex]

    def dossier():
        records = files.read(tmp_path).records.values()
        return next(r for r in records if celex in r["identifiers"].get("celex", []))

    act["amends"] = []
    run(tmp_path, raw)
    meta = files._load(tmp_path / "meta.json")
    files._save(tmp_path / "meta.json", {**meta, "rules_version": 0})
    act["amends"] = ["32005R0396"]
    run(tmp_path, raw, days=1)
    assert [(c["field"], c["cause"]) for c in changes(tmp_path)] == [("relations", "normalisatie")]
    assert dossier()["last_changed"] == "2026-12-24"

    act["amends"] = ["32005R0396", "32006R1907"]
    run(tmp_path, raw, days=2)
    assert dossier()["last_changed"] == "2026-12-26"


def previous_rules(root):
    """Alsof deze dataset met de vorige regelversie is gemaakt, vóór de regelversie per bron."""
    dataset = files.read(root)
    files._save(root / "meta.json", {**dataset.meta, "rules_version": 0})
    for state in dataset.sources.values():
        state.pop("rules_version", None)
    files.write_sources(root, dataset.sources)


@pytest.mark.parametrize("published", [True, False])
def test_bron_die_bij_nieuwe_regels_uitvalt_geeft_later_geen_nieuws(tmp_path, raw, published):
    """De gegevens van het BWB en de EU volgen pas na de eerste run met de nieuwe regels."""
    celex, act = next(iter(raw["eu-cellar"]["acts"].items()))
    act["amends"] = []
    run(tmp_path, raw)
    previous_rules(tmp_path)
    broken = copy.deepcopy(raw)
    if not published:
        broken["tweede-kamer"][0].pop("Titel")
        broken["officiele-publicaties"][0].pop("title")
    assert run(tmp_path, broken, days=1, failing=["bwb", "eu-cellar"]).published == published
    run(tmp_path, raw, days=2, failing=["bwb", "eu-cellar"])

    act["amends"] = ["32005R0396"]
    template = raw["bwb"]["changes"]["BWBR0000001"]
    raw["bwb"]["changes"]["BWBR0000002"] = copy.deepcopy(template)
    raw["tweede-kamer"][0]["Titel"] = "Andere titel"
    assert run(tmp_path, raw, days=3).published
    logged = [item for item in changes(tmp_path) if item["discovered"] == "2026-12-27"]
    assert {(c["field"], c["source"], c["cause"]) for c in logged if c["field"] != "title"} == {
        ("relations", "bwb", "normalisatie"),
        ("relations", "eu-cellar", "normalisatie"),
    }
    assert [c["cause"] for c in logged if c["field"] == "title"] == ["bron"]
    records = files.read(tmp_path).records
    assert [r["id"] for r in records.values() if r["last_changed"] == "2026-12-27"] == ["nl-36932"]

    # Vanaf nu is een nieuwe relatie wel nieuws.
    act["amends"] = ["32005R0396", "32006R1907"]
    raw["bwb"]["changes"]["BWBR0000003"] = template[:1]
    run(tmp_path, raw, days=4)
    logged = [item for item in changes(tmp_path) if item["discovered"] == "2026-12-28"]
    assert {(c["source"], c["cause"]) for c in logged} == {("bwb", "bron"), ("eu-cellar", "bron")}
    assert files.read(tmp_path).records["nl-stb-2026-1"]["last_changed"] == "2026-12-28"


def test_oorzaak_terwijl_een_bron_nog_de_vorige_regels_heeft(tmp_path, raw):
    """Zolang het BWB uitvalt, verandert er niets door de nieuwe regels. Bij herstel wel."""
    run(tmp_path, raw)
    previous_rules(tmp_path)
    run(tmp_path, raw, days=1, failing=["bwb"])
    run(tmp_path, raw, days=8, failing=["bwb"])
    logged = changes(tmp_path)
    assert {(c["field"], c["source"], c["cause"]) for c in logged} == {
        ("status", "bwb", "kalender")
    }

    raw["bwb"]["changes"]["BWBR0000001"][1]["date"] = "2027-02-01"
    raw["officiele-publicaties"][0]["title"] = "Andere titel"
    run(tmp_path, raw, days=9)
    new = [(c["dossier"], c["field"], c["cause"]) for c in changes(tmp_path)[len(logged) :]]
    assert ("nl-stb-2026-1", "title", "bron") in new
    assert ("nl-stb-2026-2", "status", "normalisatie") in new


def test_nieuwe_regels_op_een_bereikte_datum(tmp_path, raw):
    """Dan is niet zeker dat de fase alleen door de kalender verandert."""
    run(tmp_path, raw)
    previous_rules(tmp_path)
    run(tmp_path, raw, days=8)
    assert {(c["field"], c["cause"]) for c in changes(tmp_path)} == {("status", "normalisatie")}


def test_regelversie_blijft_staan_zolang_een_bron_wordt_geweigerd(tmp_path, raw):
    def versions():
        return {name: s["rules_version"] for name, s in files.read(tmp_path).sources.items()}

    run(tmp_path, raw)
    assert versions() == dict.fromkeys(SOURCES, RULES_VERSION)
    previous_rules(tmp_path)
    kept = raw["bwb"]["regulations"]
    raw["bwb"]["regulations"] = {}
    run(tmp_path, raw, days=1)
    assert versions() == {**dict.fromkeys(SOURCES, RULES_VERSION), "bwb": 0}
    raw["bwb"]["regulations"] = kept
    run(tmp_path, raw, days=2)
    assert versions() == dict.fromkeys(SOURCES, RULES_VERSION)


def own_regulations(raw):
    """Elke publicatie voert een regeling in, met grondslag, en wijzigt BWBR0000001."""
    amended = raw["bwb"]["changes"]["BWBR0000001"]
    new = {
        f"BWBR{number}": [{**item, "change": "nieuwe-regeling"}]
        for number, item in enumerate(amended, 1000001)
    }
    raw["bwb"]["changes"] |= new
    raw["bwb"]["titles"] = {"BWBR0000001": {"text": "Wet een", "status": "officieel"}}
    raw["bwb"]["grounds"] = {
        number: {
            "visible": item["date"],
            "publications": [item["publication"]],
            "laws": {"BWBR0000009": "Wet negen"},
        }
        for number, (item,) in new.items()
    }


def lapse(raw, day="2028-01-01", publications=slice(None)):
    """Bij deze publicaties vervalt telkens een regeling van rechtswege."""
    for number, item in enumerate(raw["bwb"]["changes"]["BWBR0000001"][publications], 2000001):
        repealed = {**item, "change": "intrekking-regeling", "date": day}
        raw["bwb"]["changes"][f"BWBR{number}"] = [repealed, {**repealed, "lapsed": True}]


def lapses(root, key="nl-stb-2026-1"):
    relations = files.read(root).records[key]["relations"]
    return [r.get("date") for r in relations if r["kind"] == "vervalt-van-rechtswege"]


def test_verval_van_rechtswege_houdt_met_nieuwe_regels_niets_tegen(tmp_path, raw):
    """De bron meldde het al. Alleen de regels zijn nieuw."""
    run(tmp_path, raw)
    before = files.read(tmp_path).records
    lapse(raw)
    previous_rules(tmp_path)
    run(tmp_path, raw, days=1)
    assert files.read(tmp_path).sources["bwb"]["status"] == "in orde"
    assert {c["cause"] for c in changes(tmp_path)} == {"normalisatie"}
    assert lapses(tmp_path) == ["2028-01-01"]
    after = files.read(tmp_path).records
    for record in after.values():
        kept = [r for r in record["relations"] if r["kind"] != "vervalt-van-rechtswege"]
        assert {**record, "relations": kept} == before[record["id"]]

    run(tmp_path, raw, days=2)
    run(tmp_path, raw, days=3, failing=["bwb"])
    assert files.read(tmp_path).records == after
    assert {c["discovered"] for c in changes(tmp_path)} == {"2026-12-25"}


def test_nieuw_verval_staat_in_de_historie_maar_wijzigt_het_dossier_niet(tmp_path, raw):
    run(tmp_path, raw)
    for days, day in enumerate(("2028-01-01", "2028-07-01"), 1):  # De dag kan verschuiven.
        lapse(raw, day, slice(1))
        run(tmp_path, raw, days=days)
        assert lapses(tmp_path) == [day]
    assert [(c["cause"], c["date"], bool(c["new"])) for c in changes(tmp_path)] == [
        ("bron", "2028-01-01", True),
        ("bron", "2028-01-01", False),
        ("bron", "2028-07-01", True),
    ]
    assert files.read(tmp_path).records["nl-stb-2026-1"]["last_changed"] == "2026-12-24"
    lapse(raw, "2028-07-01", slice(1))
    raw["officiele-publicaties"][0]["title"] = "Andere titel"
    run(tmp_path, raw, days=3)
    assert files.read(tmp_path).records["nl-stb-2026-1"]["last_changed"] == "2026-12-27"


def no_remark(raw):
    for items in raw["bwb"]["changes"].values():
        for item in items:
            item.pop("lapsed", None)


@pytest.mark.parametrize(
    ("before", "after", "message"),
    [
        (None, lapse, "30 dossiers kregen zonder nieuw nummer een relatie vervalt-van-rechtswege"),
        (lapse, no_remark, "30 dossiers verloren een relatie vervalt-van-rechtswege"),
    ],
    ids=["erbij", "weg"],
)
def test_massaal_ander_verval_houdt_alleen_die_bron_tegen(tmp_path, raw, before, after, message):
    if before:
        before(raw)
    run(tmp_path, raw)
    old = files.read(tmp_path)
    after(raw)
    run(tmp_path, raw, days=1)
    state = files.read(tmp_path)
    assert state.sources["bwb"]["status"] == "afwijking"
    assert message in state.sources["bwb"]["last_error"]["message"]
    assert state.records == old.records


def set_change(numbers, value):
    def apply(raw):
        for number, items in raw["bwb"]["changes"].items():
            for item in items if number.startswith(numbers) else ():
                item["change"] = value

    return apply


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (
            set_change("BWBR0", "intrekking-regeling"),
            "30 dossiers verloren een relatie wijzigt uit bwb, van de 30 met zo'n relatie; "
            "30 dossiers kregen zonder nieuw nummer een relatie trekt-in uit bwb, "
            "van de 0 met zo'n relatie",
        ),
        (
            set_change("BWBR1", "wijziging"),
            "30 dossiers kregen zonder nieuw nummer een relatie wijzigt uit bwb",
        ),
        (
            set_change("BWBR0", ""),
            "30 dossiers verloren een relatie wijzigt uit bwb",
        ),
        (
            lambda raw: raw["bwb"].pop("titles"),
            "30 dossiers verloren de naam bij een relatie wijzigt uit bwb",
        ),
        (
            lambda raw: raw["bwb"].pop("grounds"),
            "30 dossiers verloren een relatie grondslag uit bwb",
        ),
    ],
    ids=[
        "andere soort",
        "invoering als wijziging",
        "geen soort",
        "geen titels",
        "geen grondslagen",
    ],
)
def test_massaal_andere_relaties_houden_alleen_die_bron_tegen(tmp_path, raw, change, message):
    own_regulations(raw)
    run(tmp_path, raw)
    before = files.read(tmp_path)
    change(raw)
    raw["tweede-kamer"][0]["Titel"] = "Andere titel"
    assert run(tmp_path, raw, days=1).published
    after = files.read(tmp_path)
    assert after.sources["bwb"]["status"] == "afwijking"
    assert message in after.sources["bwb"]["last_error"]["message"]
    assert after.raw["bwb"] == before.raw["bwb"]
    assert after.records["nl-stb-2026-1"] == before.records["nl-stb-2026-1"]
    assert after.records["nl-36932"]["title"] == "Andere titel"
    assert run(tmp_path, raw, days=2, accept=["dossiers"]).published
    assert files.read(tmp_path).raw["bwb"] == raw["bwb"]


def relations(root):
    records = files.read(root).records.values()
    return Counter(r["kind"] for record in records for r in record["relations"])


def test_andere_relaties_door_nieuwe_regels_houden_niets_tegen(tmp_path, raw, monkeypatch):
    own_regulations(raw)
    run(tmp_path, raw)
    before = relations(tmp_path)
    previous_rules(tmp_path)
    monkeypatch.setattr(
        "lexscope.normalize.netherlands._grounds_by_publication", lambda bwb: defaultdict(list)
    )
    run(tmp_path, raw, days=1)
    assert {state["status"] for state in files.read(tmp_path).sources.values()} == {"in orde"}
    assert before["grondslag"] and not relations(tmp_path)["grondslag"]
    assert {c["cause"] for c in changes(tmp_path) if c["field"] == "relations"} == {"normalisatie"}


@pytest.mark.parametrize("recovers", [False, True], ids=["eerste run", "bij herstel"])
def test_verlies_in_de_bron_valt_ook_op_bij_nieuwe_regels(tmp_path, raw, recovers):
    own_regulations(raw)
    run(tmp_path, raw)
    before = relations(tmp_path)
    previous_rules(tmp_path)
    if recovers:
        run(tmp_path, raw, days=1, failing=["bwb"])
    raw["bwb"].pop("grounds")
    assert run(tmp_path, raw, days=2).published
    after = files.read(tmp_path)
    assert relations(tmp_path) == before
    assert {name for name, s in after.sources.items() if s["status"] != "in orde"} == {"bwb"}
    assert "verloren een relatie grondslag" in after.sources["bwb"]["last_error"]["message"]


def test_verval_dat_weer_een_intrekking_lijkt_geeft_een_opmerking(tmp_path, raw):
    """De bron noemt "van rechtswege" in een losse opmerking, en die kan wegvallen."""
    (template,) = raw["bwb"]["changes"]["BWBR0000001"][:1]
    repeal = {**template, "change": "intrekking-regeling", "lapsed": True}
    raw["bwb"]["changes"]["BWBR0000009"] = [repeal]
    lines = run(tmp_path, raw).lines + run(tmp_path, raw, days=1).lines
    assert not [line for line in lines if "van rechtswege" in line]
    repeal.pop("lapsed")
    (line,) = [x for x in run(tmp_path, raw, days=2).lines if "van rechtswege" in x]
    assert line.startswith("let op: nl-stb-2026-1: BWBR0000009")


def test_wijziging_door_eigen_regels_is_herkenbaar(tmp_path, raw):
    run(tmp_path, raw)
    meta = files._load(tmp_path / "meta.json")
    files._save(tmp_path / "meta.json", {**meta, "rules_version": 0})
    raw["tweede-kamer"][0]["Titel"] = "Andere titel"
    run(tmp_path, raw, days=1)
    assert {item["cause"] for item in changes(tmp_path)} == {"normalisatie"}


def test_verdwenen_dossier_blijft_staan_en_wordt_gemeld(tmp_path, raw):
    run(tmp_path, raw)
    del raw["eu-cellar"]["proposals"]["52025PC0002"]
    for day in (1, 2):
        run(tmp_path, raw, days=day, accept=["eu-cellar"])
        assert files.read(tmp_path).records["eu-2025-0002-cod"]["missing_checks"] == day
    report = run(tmp_path, raw, days=3)
    assert "let op: eu-2025-0002-cod ontbreekt al 3 keer in de bron" in report.lines


def test_dossier_gaat_op_in_eigen_wetsvoorstel(tmp_path, raw):
    """Zodra het BWB het dossier bevestigt, verdwijnt het losse dossier van de wet."""
    raw["officiele-publicaties"].append(law("stb-2026-99", dossiers=["36932", "1"]))
    raw["bwb"]["regulations"]["stb-2026-99"] = []
    run(tmp_path, raw)
    assert "nl-stb-2026-99" in files.read(tmp_path).records
    confirmed = {**raw["bwb"]["changes"]["BWBR0000001"][0], "publication": "stb-2026-99"}
    raw["bwb"]["changes"]["BWBR0000002"] = [{**confirmed, "dossiers": ["36932"]}]
    run(tmp_path, raw, days=1)
    dataset = files.read(tmp_path)
    assert "nl-stb-2026-99" not in dataset.records
    assert dataset.meta["replaced"] == {"nl-stb-2026-99": "nl-36932"}
    assert dataset.records["nl-36932"]["identifiers"]["staatsblad"] == ["stb-2026-99"]


def test_voorstel_zonder_procedure_krijgt_later_zijn_vaste_id(tmp_path, raw):
    procedure = raw["eu-cellar"]["proposals"]["52025PC0002"].pop("procedure")
    assert run(tmp_path, raw).published
    assert "eu-52025PC0002" in files.read(tmp_path).records
    raw["eu-cellar"]["proposals"]["52025PC0002"]["procedure"] = procedure
    assert run(tmp_path, raw, days=1).published
    dataset = files.read(tmp_path)
    assert "eu-52025PC0002" not in dataset.records
    assert dataset.meta["replaced"] == {"eu-52025PC0002": "eu-2025-0002-cod"}


@pytest.mark.parametrize(("published", "code"), [(True, 0), (False, 3)])
def test_afsluitcode_en_uitvoer_op_een_regel(tmp_path, monkeypatch, capsys, published, code):
    report = pipeline.Report(published, ["let op: titel\r\n::error::nep", "klaar"])
    monkeypatch.setattr(pipeline, "update", lambda *a, **k: report)
    settings = str(Path(__file__).parent.parent / "config.toml")
    monkeypatch.setattr("sys.argv", ["update", "--data", str(tmp_path), "--config", settings])
    assert pipeline.main() == code
    assert capsys.readouterr().out == "let op: titel ::error::nep\nklaar\n"


def test_fout_bij_een_bron_houdt_andere_niet_tegen(tmp_path, raw, capsys):
    run(tmp_path, raw)
    before = files.read(tmp_path)
    broken = copy.deepcopy(raw)
    del broken["tweede-kamer"][0]["Titel"]
    broken["officiele-publicaties"].append(law("stb-2026-99", type="AMvB", dossiers=[]))
    report = run(tmp_path, broken, days=1)
    assert report.published
    assert "Traceback" in capsys.readouterr().err
    after = files.read(tmp_path)
    assert "nl-stb-2026-99" in after.records
    assert after.raw["tweede-kamer"] == before.raw["tweede-kamer"]
    state = after.sources["tweede-kamer"]
    assert state["status"] == "afwijking"
    assert state["last_error"]["message"] == "verwerking mislukt: KeyError: 'Titel'"
    # Het geweigerde antwoord telt nergens als goed.
    for name in ("last_success", "last_structure_check", "data_from", "records"):
        assert state[name] == before.sources["tweede-kamer"][name]


def test_fout_bij_verwerken_blokkeert_en_bewaart_de_bronstatus(tmp_path, raw, capsys):
    run(tmp_path, raw)
    before = snapshot(tmp_path)
    spoil(raw)
    del raw["tweede-kamer"][0]["Titel"]
    report = run(tmp_path, raw, days=1, failing=["bwb"])
    assert not report.published
    assert report.lines[-1] == "geblokkeerd: verwerking mislukt: KeyError: 'Titel'"
    assert "Traceback" in capsys.readouterr().err
    assert snapshot(tmp_path) == before
    sources = files.read(tmp_path).sources
    assert sources["bwb"]["status"] == "storing"
    assert sources["tweede-kamer"]["last_attempt"] == "2026-12-25T04:00:00+00:00"


def test_titels_van_regelingen_worden_aangevuld_en_blijven_bij_een_storing(tmp_path, raw):
    """De eerste gegevens zijn nog zonder titels opgeslagen."""

    def relations():
        return files.read(tmp_path).records["nl-stb-2026-1"]["relations"]

    run(tmp_path, raw)
    assert [r["note"] for r in relations()] == ["BWBR0000001"]
    raw["bwb"]["titles"] = {"BWBR0000001": {"text": "Wet een", "status": "officieel"}}
    run(tmp_path, raw, days=1)
    filled = relations()
    assert [r["note"] for r in filled] == ["Wet een"]
    run(tmp_path, raw, days=2, failing=["bwb"])
    assert relations() == filled
    assert changes(tmp_path) == []


def test_grondslag_wordt_aangevuld_en_blijft_bij_een_storing(tmp_path, raw):
    def grounds():
        relations = files.read(tmp_path).records["nl-stb-2026-1"]["relations"]
        return [(r["target"], r["note"]) for r in relations if r["kind"] == "grondslag"]

    raw["bwb"]["changes"]["BWBR0000002"] = [
        {**raw["bwb"]["changes"]["BWBR0000001"][0], "change": "nieuwe-regeling"}
    ]
    run(tmp_path, raw)
    assert grounds() == []
    laws = {"BWBR0000009": "Wet negen"}
    raw["bwb"]["grounds"] = {
        "BWBR0000002": {"visible": "2027-01-01", "publications": ["stb-2026-1"], "laws": laws}
    }
    run(tmp_path, raw, days=1)
    assert grounds() == [("BWBR0000009", "Wet negen")]
    run(tmp_path, raw, days=2, failing=["bwb"])
    assert grounds() == [("BWBR0000009", "Wet negen")]


def test_moment_van_de_gebruikte_gegevens(tmp_path, raw):
    def moments():
        return {name: s["data_from"] for name, s in files.read(tmp_path).sources.items()}

    first, second, fourth = (f"2026-12-{day}T04:00:00+00:00" for day in (24, 25, 27))
    run(tmp_path, raw, failing=["bwb"])
    assert moments() == dict.fromkeys(SOURCES)
    run(tmp_path, raw)
    assert moments() == dict.fromkeys(SOURCES, first)
    run(tmp_path, raw, days=1, failing=["bwb"])
    assert moments() == {**dict.fromkeys(SOURCES, second), "bwb": first}

    broken = copy.deepcopy(raw)
    spoil(broken)
    assert not run(tmp_path, broken, days=2).published
    assert moments() == {**dict.fromkeys(SOURCES, second), "bwb": first}
    run(tmp_path, raw, days=3)
    assert moments() == dict.fromkeys(SOURCES, fourth)


def test_oudere_dataset_zonder_moment_van_de_gegevens(tmp_path, raw):
    run(tmp_path, raw)
    sources = files.read(tmp_path).sources
    for state in sources.values():
        state.pop("data_from", None)
    files.write_sources(tmp_path, sources)
    run(tmp_path, raw, days=1, failing=["bwb"])
    assert files.read(tmp_path).sources["bwb"]["data_from"] == "2026-12-24T04:00:00+00:00"


def test_overgeslagen_bron_heeft_een_eigen_status(tmp_path, raw):
    run(tmp_path, raw)

    def fetch_all(since, previous, today):
        result = {name: Outcome(name, raw[name], None, 0) for name in SOURCES}
        result[VOORHANG] = Outcome(VOORHANG, [CASE], None, 0)
        result[EU_RULES] = Outcome(EU_RULES, None, "overgeslagen", 0, skipped=True)
        result["bwb"] = Outcome("bwb", None, "Staatsblad is niet opgehaald", 0, skipped=True)
        return result

    update(tmp_path, SETTINGS, START + timedelta(days=1), fetch_all=fetch_all)
    state = files.read(tmp_path).sources["bwb"]
    assert (state["status"], state["failures"]) == ("overgeslagen", 1)
    assert state["last_error"]["kind"] == "overgeslagen"


def test_teruggekeerd_dossier_is_niet_meer_vervangen(tmp_path, raw):
    """Verliest een voorstel zijn procedure weer, dan bestaat het oude ID opnieuw."""
    proposal = raw["eu-cellar"]["proposals"]["52025PC0002"]
    procedure = proposal.pop("procedure")
    run(tmp_path, raw)
    proposal["procedure"] = procedure
    run(tmp_path, raw, days=1)
    del proposal["procedure"]
    run(tmp_path, raw, days=2)
    dataset = files.read(tmp_path)
    assert "eu-52025PC0002" in dataset.records
    assert dataset.meta["replaced"] == {"eu-2025-0002-cod": "eu-52025PC0002"}


def active(report):
    return {(s.source, s.kind): s.active for s in report.signals}


def test_signalen_van_bronnen(tmp_path, raw):
    names = (*SOURCES, VOORHANG, EU_RULES)
    healthy = {(name, kind): False for name in names for kind in ("storing", "afwijking")}
    saved = {("dossiers", "publicatie"): False, ("dossiers", "verdwenen"): False}
    assert active(run(tmp_path, raw)) == healthy | saved

    raw["officiele-publicaties"] = []
    report = run(tmp_path, raw, days=1, failing=["eu-cellar"])
    expected = healthy | saved
    del expected["eu-cellar", "afwijking"]  # Tijdens een storing niet vast te stellen.
    expected["eu-cellar", "storing"] = expected["officiele-publicaties", "afwijking"] = True
    assert active(report) == expected
    assert {s.message for s in report.signals if s.active} == {
        "HTTP 503",
        "geen records ontvangen",
    }


def test_signaal_bij_blokkade_en_verdwenen_dossier(tmp_path, raw):
    run(tmp_path, raw)
    del raw["eu-cellar"]["proposals"]["52025PC0002"]
    for day in (1, 2):
        run(tmp_path, raw, days=day, accept=["eu-cellar"])
    report = run(tmp_path, raw, days=3)
    assert active(report)["dossiers", "verdwenen"]
    assert report.signals[-1].message == "eu-2025-0002-cod ontbreekt al 3 keer in de bron"

    broken = copy.deepcopy(raw)
    spoil(broken)
    report = run(tmp_path, broken, days=4)
    assert active(report)["dossiers", "publicatie"]
    assert ("dossiers", "verdwenen") not in active(report)
    assert "nl-stb-2026-1" in report.signals[-1].message

    # Ligt het aan één bron, dan hoort het signaal daarbij en is er wel opgeslagen.
    raw["officiele-publicaties"][0]["url"] = "javascript:alert(1)"
    report = run(tmp_path, raw, days=5)
    assert active(report)["officiele-publicaties", "afwijking"]
    assert not active(report)["dossiers", "publicatie"]


def test_signalen_worden_als_json_geschreven(tmp_path, monkeypatch):
    report = pipeline.Report(True, [], [Signal("bwb", "storing", True, "HTTP 503")])
    monkeypatch.setattr(pipeline, "update", lambda *a, **k: report)
    path = tmp_path / "signalen/update.json"
    settings = str(Path(__file__).parent.parent / "config.toml")
    arguments = ["update", "--data", str(tmp_path), "--config", settings, "--signals", str(path)]
    monkeypatch.setattr("sys.argv", arguments)
    assert pipeline.main() == 0
    assert json.loads(path.read_text()) == [
        {"source": "bwb", "kind": "storing", "active": True, "message": "HTTP 503"}
    ]


def test_dossier_zonder_datum_wordt_bewaard(tmp_path, raw):
    run(tmp_path, raw)
    dataset = files.read(tmp_path)
    record = dataset.records["nl-stb-2026-1"]
    for item in (*record["events"], *record["documents"]):
        item["date"] = None
    files.write(tmp_path, dataset, [], "2026-12-24")
    assert files.read(tmp_path).records == dataset.records
    assert (tmp_path / "dossiers/nl/onbekend.json").exists()


def test_na_nieuwe_regels_wordt_het_bwb_helemaal_opnieuw_gevraagd(tmp_path, raw):
    """Anders missen oude publicaties wat de nieuwe regels nodig hebben."""
    asked = []

    def fetch_all(since, previous, today):
        asked.append((today.isoformat(), sorted(previous)))
        return {name: Outcome(name, None, "HTTP 503", 0) for name in (*SOURCES, VOORHANG, EU_RULES)}

    run(tmp_path, raw)
    later = START + timedelta(days=1)
    update(tmp_path, SETTINGS, later, fetch_all=fetch_all)
    previous_rules(tmp_path)
    update(tmp_path, SETTINGS, later, fetch_all=fetch_all)
    others = sorted({*SOURCES, EU_RULES} - {"bwb"})
    assert asked == [("2026-12-25", sorted([*SOURCES, EU_RULES])), ("2026-12-25", others)]
    assert "bwb" in files.read(tmp_path).raw
