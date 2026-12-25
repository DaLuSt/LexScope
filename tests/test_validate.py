import copy
from pathlib import Path

import pytest

from lexscope import config
from lexscope.model import Phase
from lexscope.normalize import europe
from lexscope.store import history
from lexscope.validate import anomalies, rules
from tests.test_normalize_europe import act, proposal

TODAY = "2026-12-24"


@pytest.fixture
def record():
    data = {
        "proposals": {"52025PC0001": proposal()},
        "acts": {"32026R0001": act()},
        "measures": [],
        "labels": {},
    }
    (dossier,) = europe.normalize(data, TODAY)
    return history.merge({}, [dossier.to_dict()], TODAY, since=TODAY).records[dossier.id]


def messages(record, *more):
    return [p.message for p in rules.check([record, *more], TODAY) if p.blocking]


def in_force(record):
    return next(event for event in record["events"] if event["kind"] == "in-werking")


def test_geldig_dossier(record):
    assert rules.check([record], TODAY) == []


def test_begrotingen_delen_een_nummer_maar_geen_dossier(record):
    def budget(suffix, *numbers):
        changes = {"id": f"nl-36800-{suffix}", "origin": "nl", "kind": "begrotingswet"}
        return record | changes | {"identifiers": {"kamerstuk": list(numbers)}}

    series = [budget("XV", "36800-XV"), budget("XVI", "36800-XVI"), budget("V", "36800")]
    assert messages(*series) == []
    twice = messages(budget("XV", "36800-XV"), budget("V", "36800-XV"))
    assert twice == ["kamerstuk 36800-XV komt vaker voor: nl-36800-XV, nl-36800-V"]
    kingdom = messages(budget("XV", "36932"), budget("V", "36932 (R2193)"))
    assert kingdom == ["kamerstuk 36932 komt vaker voor: nl-36800-XV, nl-36800-V"]


def change_status(**changes):
    return lambda record: record["status"].update(changes)


def change_date(**changes):
    return lambda record: in_force(record).update(changes)


def lapse(**changes):
    relation = {
        "kind": "vervalt-van-rechtswege",
        "target": "BWBR0002471",
        "source": "bwb",
        "url": "https://wetten.overheid.nl/BWBR0002471",
        "note": "Regeling",
    }
    return lambda record: record["relations"].append({**relation, **changes})


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda r: r["events"].remove(in_force(r)), "in werking zonder bereikte ingangsdatum"),
        (change_status(phase=Phase.PUBLISHED), "terwijl een ingangsdatum al bereikt is"),
        (change_status(phase=Phase.PROVISIONAL), "voorlopig akkoord zonder gebeurtenis"),
        (change_status(phase=Phase.ADOPTED), "vastgesteld zonder gebeurtenis"),
        (change_status(date="2027-01-01"), "statusdatum ligt in de toekomst"),
        (change_status(phase="van kracht"), "is not one of"),
        (change_date(date="2026-02-30"), "ongeldige datum"),
        (lapse(date="2027-02-30"), "ongeldige datum"),
        (change_date(date_status="onbekend"), "datumstatus passen niet"),
        (change_date(date_status="verwacht"), "verwachte datum ligt in het verleden"),
        (change_date(kind="tk-vergadering", date="2027-01-01"), "gepresenteerd als vaststaand"),
        (change_date(url="javascript:alert(1)"), "does not match"),
        (lambda r: r.pop("title"), "'title' is a required property"),
        (lambda r: r.update(extra=1), "Additional properties"),
        (lambda r: r.update(origin="nl"), "herkomst past niet"),
    ],
)
def test_onmogelijk_dossier_wordt_tegengehouden(record, change, message):
    change(record)
    assert any(message in found for found in messages(record))


@pytest.mark.parametrize(
    ("url", "allowed"),
    [
        ("https://wetten.overheid.nl/BWBR0002471", True),
        ("http://wetten.overheid.nl/BWBR0002471", False),
        ("https://overheid.nl/BWBR0002471", False),
        ("https://www.wetten.overheid.nl/BWBR0002471", False),
        ("https://wetten.overheid.nl.example/BWBR0002471", False),
        ("https://wettenxoverheid.nl/BWBR0002471", False),
    ],
)
def test_alleen_het_exacte_adres_van_wetten_overheid_nl_is_toegestaan(record, url, allowed):
    relation = {"kind": "wijzigt", "target": "BWBR0002471", "source": "bwb", "note": "Wet"}
    record["relations"] = [{**relation, "url": url}]
    assert (messages(record) == []) is allowed


def test_omzetting_alleen_bij_richtlijn(record):
    relation = {
        "kind": "nederlandse-omzetting",
        "target": "72026L0001NLD_1",
        "source": "eu-cellar",
        "url": record["url"],
        "note": "",
    }
    record["relations"] = [relation]
    assert messages(record) == ["Nederlandse omzetting bij iets anders dan een richtlijn"]


def test_grondslag_alleen_bij_amvb(record):
    link = "https://wetten.overheid.nl/BWBR0000001"
    relation = {"kind": "grondslag", "target": "BWBR0000001", "source": "bwb", "note": "Wet"}
    record["relations"] = [{**relation, "url": link}]
    assert messages(record) == ["wettelijke grondslag bij iets anders dan een AMvB"]


@pytest.mark.parametrize(
    ("identifier", "message"),
    [
        ("stcrt-2026-1", "advies uit de Staatscourant bij iets anders dan een AMvB"),
        ("36932-4", "advies uit de Staatscourant zonder Staatscourantnummer: 36932-4"),
    ],
)
def test_advies_uit_de_staatscourant_hoort_bij_een_amvb(record, identifier, message):
    record["documents"][0].update(id=identifier, kind="Advies Raad van State (Staatscourant)")
    assert message in messages(record)


def test_dubbele_nummers(record):
    other = {**copy.deepcopy(record), "id": "eu-2025-0009-cod"}
    assert any("celex 32026R0001 komt vaker voor" in m for m in messages(record, other))


def test_dubbel_nummer_bij_een_ontbrekend_dossier_blokkeert_niet(record):
    other = {**copy.deepcopy(record), "id": "eu-2025-0009-cod", "missing_checks": 1}
    assert messages(record, other) == []
    assert any("komt vaker voor" in p.message for p in rules.check([record, other], TODAY))


def test_ongebruikelijke_volgorde_is_een_melding(record):
    for event in record["events"]:
        if event["kind"] == "vastgesteld":
            event["date"] = "2026-01-20"
    (problem,) = rules.check([record], TODAY)
    assert not problem.blocking
    assert problem.message == "gepubliceerd (2026-01-10) ligt vóór vastgesteld (2026-01-20)"


def test_ontbrekend_dossier_houdt_andere_niet_tegen(record):
    in_force(record)["date_status"] = "verwacht"
    record["missing_checks"] = 1
    assert messages(record) == []


LIMITS = config.load(Path(__file__).parent.parent / "config.toml").limits


def compare(record, amount, affected, change, *, since=TODAY):
    """Vergelijk `amount` richtlijnen, waarvan er `affected` wijzigen, naast veel wetten."""
    previous = {f"wet-{n}": {**record, "kind": "wet"} for n in range(1000)}
    previous |= {f"richtlijn-{n}": {**record, "kind": "richtlijn"} for n in range(amount)}
    current = {key: copy.deepcopy(record) for key, record in previous.items()}
    for n in range(affected):
        change(current[f"richtlijn-{n}"])
    return anomalies.check_dossiers(previous, current, LIMITS, since, TODAY)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda r: r.update(missing_checks=1), "ontbreken ineens in de bron"),
        (lambda r: r["events"].clear(), "verloren een vaststaande datum"),
    ],
)
def test_verschil_binnen_een_klein_type(record, change, message):
    assert compare(record, 40, 5, change) == [f"5 van de 40 dossiers van type richtlijn {message}"]
    assert compare(record, 40, 4, change) == []
    assert compare(record, 1000, 5, change) == []


def relation(kind="wijzigt", source="eu-cellar", target="32020R0001", note="Verordening"):
    return {"kind": kind, "source": source, "target": target, "note": note}


def compare_relations(amount, affected, change, *, relations=None, new_rules=()):
    """Vergelijk `amount` dossiers met dezelfde relaties, waarvan er `affected` wijzigen."""
    record = {
        "kind": "richtlijn",
        "title": "Titel",
        "status": {"phase": "gepubliceerd"},
        "events": [],
        "subjects": [],
        "eurovoc": [],
        "identifiers": {"celex": ["32026L0001"]},
        "relations": [relation()] if relations is None else relations,
        "missing_checks": 0,
    }
    previous = {str(n): copy.deepcopy(record) for n in range(amount)}
    current = copy.deepcopy(previous)
    for n in range(affected):
        change(current[str(n)])
    return anomalies.check_dossiers(previous, current, LIMITS, TODAY, TODAY, new_rules)


def add_relation(record):
    record["relations"].append(relation(target="32020R0002"))


def lose_names(record):
    for item in record["relations"]:
        item["note"] = item["target"]


@pytest.mark.parametrize(
    ("change", "most", "message"),
    [
        (lambda r: r["relations"].clear(), 5, "verloren een relatie"),
        (add_relation, 5, "kregen zonder nieuw nummer een relatie"),
        (lose_names, 10, "verloren de naam bij een relatie"),
    ],
)
def test_massaal_andere_relaties(change, most, message):
    assert compare_relations(100, most, change) == []
    reason = f"{most + 1} dossiers {message} wijzigt uit eu-cellar, van de 100 met zo'n relatie"
    assert compare_relations(100, most + 1, change) == [reason]
    assert compare_relations(4, 4, change) == []
    # Onder andere regels opgehaald: dan kan een nieuwe relatie van onszelf komen, een verlies niet.
    same = compare_relations(100, 100, change, new_rules=["eu-cellar"])
    assert bool(same) == (change is not add_relation)
    assert compare_relations(100, 100, change, new_rules=["bwb"]) != []


def test_kleine_soort_relatie_valt_niet_weg_in_het_geheel():
    relations = [relation(), relation("nederlandse-omzetting", target="72026L0001NLD_1", note="")]
    previous = [relations] * 5 + [relations[:1]] * 1000
    records = [
        {
            "kind": "richtlijn",
            "title": "Titel",
            "status": {"phase": "gepubliceerd"},
            "events": [],
            "subjects": [],
            "eurovoc": [],
            "identifiers": {},
            "relations": items,
            "missing_checks": 0,
        }
        for items in previous
    ]
    old = {str(n): record for n, record in enumerate(records)}
    new = {key: {**record, "relations": relations[:1]} for key, record in old.items()}
    (reason,) = anomalies.check_dossiers(old, new, LIMITS, TODAY, TODAY)
    assert reason.startswith("5 dossiers verloren een relatie nederlandse-omzetting uit eu-cellar")


def test_verzamelwet_en_late_publicaties_zijn_geen_afwijking():
    """Een nieuwe publicatie of regeling geeft het dossier ook een nieuw nummer."""

    def publish(record):
        record["identifiers"]["celex"].append("32026L0002")
        record["relations"] += [relation(target=f"32020R{n:04}") for n in range(2, 80)]

    assert compare_relations(100, 40, publish) == []
    assert compare_relations(100, 40, publish, relations=[]) == []
    assert compare_relations(100, 4, add_relation, relations=[]) == []


def test_fasen_tellen_alleen_over_het_geheel(record):
    change = change_status(phase=Phase.PUBLISHED)
    assert compare(record, 120, 112, change) == []
    message = "113 van de 1120 dossiers kregen een andere fase"
    assert compare(record, 120, 113, change) == [message]


def test_bereikte_datum_is_geen_afwijking(record):
    """De handeling in dit dossier trad op 1 februari 2026 in werking."""
    change = change_status(phase=Phase.PUBLISHED)
    assert compare(record, 200, 200, change, since="2026-02-01") == []
    assert compare(record, 200, 200, change, since="2026-02-02") != []


def test_al_langer_ontbrekend_dossier_telt_niet_opnieuw(record):
    record["missing_checks"] = 1
    assert compare(record, 40, 40, lambda r: r.update(missing_checks=2)) == []


def test_massaal_andere_titels(record):
    def change(item):
        item["title"] = "Fout"

    message = "113 van de 1120 dossiers kregen een andere titel"
    assert compare(record, 120, 113, change) == [message]
    assert compare(record, 120, 112, change) == []


def test_massaal_verdwenen_omschrijvingen(record):
    def lose_label(item):
        item["events"][0]["label"] = item["events"][0]["kind"]

    message = "11 van de 100 dossiers van type richtlijn verloren de naam van een gebeurtenis"
    assert compare(record, 100, 11, lose_label) == [message]
    assert compare(record, 100, 10, lose_label) == []


@pytest.mark.parametrize(
    ("field", "message"),
    [("subjects", "verloren een onderwerp"), ("eurovoc", "verloren een trefwoord")],
)
def test_massaal_verdwenen_onderwerpen(record, field, message):
    record[field] = ["a", "b"]

    def lose(item):
        item[field] = ["a"]

    assert compare(record, 100, 11, lose) == [
        f"11 van de 100 dossiers van type richtlijn {message}"
    ]
    assert compare(record, 100, 10, lose) == []
