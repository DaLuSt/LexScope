import json
from datetime import date

import pytest

from lexscope.connectors import cellar
from lexscope.model import Phase, Quality
from lexscope.normalize import europe
from tests.test_cellar import replay

TODAY = "2026-12-24"
SINCE = date(2024, 12, 24)


def proposal(*events, **changes):
    return {
        "celex": "52025PC0001",
        "type": ["PROP_REG"],
        "document_date": ["2025-01-10"],
        "procedure": ["2025/0001/COD"],
        "titles": {"NLD": "Voorstel"},
        "flag_pending": ["1"],
        "flag_adopted": ["0"],
        "flag_withdrawn": ["0"],
        "events": [{"id": str(i), "date": d, "type": t} for i, (d, t) in enumerate(events)],
        **changes,
    }


def act(**changes):
    return {
        "celex": "32026R0001",
        "type": ["REG"],
        "document_date": ["2026-01-02"],
        "published": ["2026-01-10"],
        "titles": {"NLD": "Verordening"},
        "adopts": ["52025PC0001"],
        "in_force": ["2026-02-01"],
        "application": [],
        **changes,
    }


def normalize(proposals=(), acts=(), measures=()):
    data = {
        "amended": {"32020R0001": "Verordening van toen"},
        "proposals": {item["celex"]: item for item in proposals},
        "acts": {item["celex"]: item for item in acts},
        "measures": list(measures),
        "labels": {"event/VOTE_byEP": "Stemming in de plenaire vergadering van het EP"},
    }
    return {dossier.id: dossier for dossier in europe.normalize(data, TODAY)}


def only(*args, **kwargs):
    (dossier,) = normalize(*args, **kwargs).values()
    return dossier


def test_echte_gegevens(fixture_bytes):
    answers = json.loads(fixture_bytes("eu/koppeling.json"))
    data = {
        "proposals": cellar.fetch_proposals(
            SINCE, runs=1, get=replay(answers, "proposal", "52025PC0027")
        ),
        "acts": cellar.fetch_acts(SINCE, runs=1, get=replay(answers, "act", "32024L3237")),
        "measures": [],
        "labels": {},
    }
    proposed, directive = europe.normalize(data, TODAY)
    assert proposed.id == "eu-2025-0012-cod"
    assert proposed.identifiers["com"] == ["COM(2025) 27"]
    assert len(proposed.eurovoc) == 8
    assert "c_71b063b1" in directive.eurovoc
    assert proposed.status.phase is Phase.PUBLISHED  # Wel een gebeurtenis, geen handeling.
    assert "niet aan dit voorstel kunnen koppelen" in proposed.status.uncertainty
    assert directive.id == "eu-32024L3237"
    assert directive.status.phase is Phase.IN_FORCE
    assert directive.transposition_deadlines == ["2027-07-20"]
    assert [(r.kind, r.target) for r in directive.relations] == [
        ("vastgesteld-voorstel", "52023PC0126"),
        ("wijzigt", "32015L0413"),
    ]


@pytest.mark.parametrize(
    ("events", "phase"),
    [
        ([], Phase.PROPOSED),
        ([("2025-01-10", "ADP_PROPLEG_byCOM")], Phase.PROPOSED),
        ([("2025-02-01", "DELIB_WP_byCONSIL")], Phase.EU_PENDING),
        ([("2025-06-01", "ENDORSE_AGRPROV_COREPER_byCONSIL")], Phase.PROVISIONAL),
        ([("2025-06-01", "VOTE_byEP"), ("2025-07-01", "APR_R1_byCONSIL")], Phase.ADOPTED),
        ([("2025-07-01", "ADP_ACT_byCOM")], Phase.PROPOSED),
        ([("2027-07-01", "SIGN_byEP_CONSIL")], Phase.PROPOSED),
    ],
)
def test_fase_volgt_uit_gebeurtenissen(events, phase):
    dossier = only([proposal(*events)])
    assert dossier.status.phase is phase
    assert dossier.quality is Quality.OK


def test_goedkeuring_zonder_standpunt_is_geen_vaststelling():
    """Zoals bij 2023/0439/COD."""
    dossier = only([proposal(("2025-12-08", "APR_R1_byCONSIL"))])
    assert dossier.status.phase is Phase.EU_PENDING
    assert dossier.quality is Quality.CONTRADICTORY


def test_ingetrokken_voorstel_is_nooit_actief():
    dossier = only([proposal(("2025-02-01", "DELIB_WP_byCONSIL"), flag_withdrawn=["1"])])
    assert dossier.status.phase is Phase.WITHDRAWN
    assert dossier.quality is Quality.CONTRADICTORY


def test_voorstel_en_handeling_vormen_een_dossier():
    dossier = only([proposal()], [act(application=["1001-01-01", "2027-01-01"])])
    assert dossier.id == "eu-2025-0001-cod"
    assert dossier.title == "Verordening"
    assert dossier.alternative_titles == ["Voorstel"]
    assert dossier.identifiers["celex"] == ["52025PC0001", "32026R0001"]
    assert dossier.status.phase is Phase.IN_FORCE
    assert [e.date for e in dossier.events if e.kind == "toepassing"] == ["2027-01-01"]


@pytest.mark.parametrize(
    ("changes", "phase"),
    [
        ({"in_force": ["2027-01-01"]}, Phase.PUBLISHED),
        ({"end_of_validity": ["9999-12-31"]}, Phase.IN_FORCE),
        ({"end_of_validity": ["2026-12-31"]}, Phase.IN_FORCE),
        ({"end_of_validity": ["2026-06-30"]}, Phase.EXPIRED),
    ],
)
def test_geldigheid_van_handeling(changes, phase):
    assert only([], [act(**changes)]).status.phase is phase


def test_gewijzigde_handelingen_zijn_relaties():
    dossier = only([proposal()], [act(amends=["32020R0001", "32019L0001"])])
    assert [(r.kind, r.target, r.note) for r in dossier.relations] == [
        ("wijzigt", "32019L0001", "32019L0001"),  # Geen titel bekend.
        ("wijzigt", "32020R0001", "Verordening van toen"),
    ]
    assert dossier.relations[1].source == "eu-cellar"
    assert dossier.relations[1].url.endswith("/NL/TXT/?uri=CELEX:32020R0001")


def test_twee_procedures_kiest_jaar_van_voorstel_en_meldt_het():
    dossier = only([proposal(procedure=["2018/0329/COD", "2025/0059/COD"])])
    assert dossier.id == "eu-2025-0059-cod"
    assert dossier.quality is Quality.CONTRADICTORY


def test_engelse_titel_wordt_aangeduid():
    dossier = only([proposal(titles={"ENG": "Proposal"})])
    assert (dossier.title, dossier.language) == ("Proposal", "en")


def test_nederlandse_omzetting_alleen_bij_gemelde_richtlijn():
    measure = {
        "directive": "32026L0002",
        "measure": "72026L0002NLD_1",
        "journal": "Staatsblad (Bulletin des Lois)",
        "number": "449",
        "date": "1001-01-01",
    }
    directive = act(celex="32026L0002", type=["DIR"], adopts=[])
    result = normalize([], [act(adopts=[]), directive], [measure])
    assert result["eu-32026R0001"].relations == []
    (relation,) = result["eu-32026L0002"].relations
    assert (relation.kind, relation.note) == ("nederlandse-omzetting", "Staatsblad, 449")


@pytest.mark.parametrize("last", ["2027-12-31", "9999-12-31"])
def test_deels_vervallen_handeling_blijft_in_werking(last):
    """Zoals 32025R0202, met een eigen einddatum per onderdeel."""
    dossier = only([], [act(adopts=[], end_of_validity=["2026-11-30", last])])
    assert dossier.status.phase == Phase.IN_FORCE
    first = next(event for event in dossier.events if event.kind == "einde-geldigheid")
    assert first.label == "Einde van de geldigheid van een deel"


def test_nieuw_voorstel_zonder_gebeurtenissen_heeft_een_begin():
    dossier = only([proposal()])
    assert [(event.kind, event.date) for event in dossier.events] == [("voorstel", "2025-01-10")]
    assert dossier.status.phase == Phase.PROPOSED


def test_voorstellen_met_dezelfde_procedure_worden_een_dossier():
    step = ("2025-01-10", "ADP_PROPLEG_byCOM")
    first = proposal(step)
    second = proposal(
        step,
        ("2025-05-01", "DELIB_WP_byCONSIL"),
        celex="52025PC0099",
        document_date=["2025-04-01"],
        titles={"NLD": "Gewijzigd voorstel"},
    )
    dossier = only([second, first])
    assert dossier.id == "eu-2025-0001-cod"
    assert dossier.title == "Gewijzigd voorstel"
    assert dossier.identifiers["celex"] == ["52025PC0001", "52025PC0099"]
    assert [document.id for document in dossier.documents] == ["52025PC0001", "52025PC0099"]
    assert [event.kind for event in dossier.events] == ["ADP_PROPLEG_byCOM", "DELIB_WP_byCONSIL"]
    assert dossier.status.phase is Phase.EU_PENDING
    assert "52025PC0001, 52025PC0099" in dossier.quality_notes[0]

    withdrawn = {"flag_withdrawn": ["1"], "flag_pending": ["0"]}
    assert only([first | withdrawn, second]).status.phase is Phase.EU_PENDING
    assert only([first, second | withdrawn]).status.phase is Phase.WITHDRAWN


def test_twee_handelingen_uit_een_procedure_blijven_allebei_zichtbaar():
    later = act(celex="32026R0002", published=["2026-03-10"], in_force=["2027-01-01"])
    dossier = only([proposal()], [later, act()])
    assert dossier.identifiers["celex"] == ["52025PC0001", "32026R0001", "32026R0002"]
    assert dossier.status.phase is Phase.PARTLY_IN_FORCE
    assert dossier.status.date == "2026-02-01"
