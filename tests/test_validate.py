import copy

import pytest

from lexscope.model import Phase
from lexscope.normalize import europe
from lexscope.store import history
from lexscope.validate import rules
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
    return history.merge({}, [dossier.to_dict()], TODAY).records[dossier.id]


def messages(record, *more):
    return [p.message for p in rules.check([record, *more], TODAY) if p.blocking]


def in_force(record):
    return next(event for event in record["events"] if event["kind"] == "in-werking")


def test_geldig_dossier(record):
    assert rules.check([record], TODAY) == []


def change_status(**changes):
    return lambda record: record["status"].update(changes)


def change_date(**changes):
    return lambda record: in_force(record).update(changes)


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


def test_dubbele_nummers(record):
    other = {**copy.deepcopy(record), "id": "eu-2025-0009-cod"}
    assert any("celex 32026R0001 komt vaker voor" in m for m in messages(record, other))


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
