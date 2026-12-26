import json

import pytest

from lexscope.model import DateStatus, Phase, Status
from lexscope.normalize import STAATSBLAD, netherlands

TODAY = "2026-12-24"


@pytest.fixture
def bill(fixture_bytes):
    """Een echt wetsvoorstel, zonder de stappen vanaf de stemming."""
    row = json.loads(fixture_bytes("tweedekamer/zaak-36932-aangenomen.json"))["value"][0]
    row["Besluit"] = [b for b in row["Besluit"] if not b["Soort"].startswith("Stemmen")]
    row["Document"] = [d for d in row["Document"] if d["Soort"] != "Brief Eerste Kamer"]
    row["Afgedaan"] = False
    return row


def law(identifier="stb-2026-1", dossiers=("36932",), **changes):
    return {
        "id": identifier,
        "title": "Wet van 1 oktober 2026 tot wijziging van iets",
        "type": "Wet",
        "creator": "Ministerie van Financiën",
        "published": "2026-10-19",
        "modified": "2026-10-19",
        "url": f"https://zoek.officielebekendmakingen.nl/{identifier}.html",
        "signed": "2026-10-07",
        "alternative_title": None,
        "subjects": [],
        "dossiers": list(dossiers),
        **changes,
    }


def bwb(*dates, publication="stb-2026-1", dossiers=()):
    changes = [
        {
            "publication": publication,
            "date": day,
            "change": "wijziging",
            "commencement": [],
            "dossiers": list(dossiers),
        }
        for day in dates
    ]
    return {"changes": {"BWBR0000001": changes}}


def normalize(bills=(), publications=(), changes=None, today=TODAY):
    result = netherlands.normalize(
        list(bills), list(publications), changes or {"changes": {}}, today
    )
    return {dossier.id: dossier for dossier in result}


def test_echt_aangenomen_voorstel(fixture_bytes):
    rows = json.loads(fixture_bytes("tweedekamer/zaak-36932-aangenomen.json"))["value"]
    dossier = normalize(rows)["nl-36932"]
    assert dossier.status.phase is Phase.EK_DECIDED
    assert dossier.status.date == "2026-10-06"
    assert dossier.status.uncertainty == "De uitkomst is niet automatisch uit de brief te lezen."
    assert [(e.date, e.kind) for e in dossier.events] == [
        ("2026-04-20", "ingediend"),
        ("2026-04-20", "rvs-advies"),
        ("2026-05-12", "tk-commissie"),
        ("2026-06-04", "tk-vergadering"),
        ("2026-09-17", "tk-aangenomen"),
        ("2026-10-06", "ek-besluit"),
    ]


def test_echt_verworpen_voorstel(fixture_bytes):
    rows = json.loads(fixture_bytes("tweedekamer/zaak-36777-verworpen.json"))["value"]
    assert normalize(rows)["nl-36777"].status.phase is Phase.REJECTED


def test_voorstel_in_behandeling(bill):
    assert normalize([bill])["nl-36932"].status.phase is Phase.TK_PENDING


def test_afgedaan_zonder_uitkomst_is_niet_actief(bill):
    status = normalize([{**bill, "Afgedaan": True}])["nl-36932"].status
    assert status.phase is Phase.ENDED
    assert status.uncertainty


@pytest.mark.parametrize(
    ("state", "day", "expected"),
    [
        ("Gepland", "2027-01-20T10:00:00+01:00", [("2027-01-20", DateStatus.EXPECTED)]),
        ("Gepland", None, [(None, DateStatus.UNKNOWN)]),
        ("Gepland", "2026-12-01T10:00:00+01:00", []),
        ("Geannuleerd", "2026-12-01T10:00:00+01:00", []),
    ],
)
def test_geplande_vergadering(bill, state, day, expected):
    bill["Besluit"] = [
        {
            "Soort": "Stemmen - aangenomen",
            "Status": "Besluit",
            "Agendapunt": {
                "Activiteit": {
                    "Nummer": "2027A00001",
                    "Soort": "Plenair debat (wetgeving)",
                    "Status": state,
                    "Datum": day,
                }
            },
        }
    ]
    dossier = normalize([bill])["nl-36932"]
    events = [(e.date, e.date_status) for e in dossier.events if e.kind == "tk-vergadering"]
    assert events == expected
    assert dossier.status.phase is Phase.SUBMITTED


@pytest.mark.parametrize(
    ("dates", "phase", "day"),
    [
        ([], Phase.PUBLISHED, "2026-10-19"),
        ([None], Phase.PUBLISHED, "2026-10-19"),
        (["2027-01-01"], Phase.PUBLISHED, "2026-10-19"),
        (["2026-11-01"], Phase.IN_FORCE, "2026-11-01"),
        (["2026-11-01", "2027-01-01"], Phase.PARTLY_IN_FORCE, "2026-11-01"),
        (["2026-11-01", None], Phase.PARTLY_IN_FORCE, "2026-11-01"),
    ],
)
def test_inwerkingtreding_volgt_uit_bwb(bill, dates, phase, day):
    bill["Afgedaan"] = True
    dossier = normalize([bill], [law()], bwb(*dates))["nl-36932"]
    assert (dossier.status.phase, dossier.status.date) == (phase, day)
    unknown = phase is Phase.PUBLISHED and not any(dates)
    assert bool(dossier.status.uncertainty) == unknown


def test_bwb_bepaalt_het_eigen_dossier(bill):
    """Het Staatsblad noemt ook 36932, maar de wet komt uit 36881."""
    bill["Afgedaan"] = True
    other = {**bill, "Kamerstukdossier": [{"Nummer": 36881, "Toevoeging": None}]}
    dossiers = normalize(
        [bill, other],
        [law(dossiers=["36932;5", "36881"])],
        bwb("2026-11-01", dossiers=["36881"]),
    )
    assert set(dossiers) == {"nl-36932", "nl-36881"}
    assert dossiers["nl-36881"].status.phase is Phase.IN_FORCE
    relations = [(r.kind, r.target) for r in dossiers["nl-36881"].relations]
    assert relations == [("genoemd-kamerstuk", "36932"), ("wijzigt", "BWBR0000001")]
    assert "staatsblad" not in dossiers["nl-36932"].identifiers


@pytest.mark.parametrize(("closed", "dossiers"), [(True, ["36932", "36881"]), (False, ["36932"])])
def test_onbevestigd_dossier_wordt_niet_gekoppeld(bill, closed, dossiers):
    bill["Afgedaan"] = closed
    result = normalize([bill], [law(dossiers=dossiers)])
    assert set(result) == {"nl-36932", "nl-stb-2026-1"}
    assert result["nl-stb-2026-1"].quality_notes
    assert result["nl-36932"].status.phase is not Phase.PUBLISHED


def test_klein_koninklijk_besluit_hoort_er_niet_bij():
    assert normalize([], [law(type="Klein Koninklijk Besluit")]) == {}


BUDGET = "begrotingswet"
BUDGET_SUBJECT = "Financiën | Begroting"


@pytest.fixture
def budget(fixture_bytes):
    """Een echte begrotingswet, met Kamerstukdossier 36945-IIA."""
    return json.loads(fixture_bytes("tweedekamer/zaak-36945-IIA-begroting.json"))["value"][0]


def renumbered(budget, number, suffix):
    chamber = {**budget["Kamerstukdossier"][0], "Nummer": number, "Toevoeging": suffix}
    return {**budget, "Kamerstukdossier": [chamber]}


def test_echte_begrotingswet(budget):
    dossier = normalize([budget])["nl-36945-IIA"]
    assert dossier.kind == BUDGET
    assert dossier.title == "Jaarverslag en slotwet Staten-Generaal 2025"
    assert dossier.identifiers == {"kamerstuk": ["36945-IIA"], "zaak": ["2026Z08507"]}
    assert dossier.status == Status(
        Phase.EK_DECIDED,
        "2026-09-22",
        "tweede-kamer",
        "De uitkomst is niet automatisch uit de brief te lezen.",
    )


def test_begrotingswet_met_publicatie_in_het_staatsblad(budget):
    published = law("stb-2026-364", ["36945-IIA"], subjects=[BUDGET_SUBJECT])
    ((identifier, dossier),) = normalize([budget], [published]).items()
    assert (identifier, dossier.kind) == ("nl-36945-IIA", BUDGET)
    assert dossier.identifiers["staatsblad"] == ["stb-2026-364"]
    assert dossier.relations == []
    assert dossier.quality_notes == []
    assert dossier.status.phase is Phase.PUBLISHED
    assert dossier.status.uncertainty == (
        "LexScope kent de ingangsdatum niet: bij een begrotingswet staat die alleen in de wettekst."
    )


def test_begrotingen_met_hetzelfde_nummer_blijven_apart(budget):
    """Eén nummer hoort bij een hele reeks begrotingen; de toevoeging maakt het verschil."""
    bills = [renumbered(budget, 36800, suffix) for suffix in ("XV", "XVI", "V")]
    result = normalize(bills, [law(dossiers=["36800-XV"]), law("stb-2026-2", ["36800"])])
    assert set(result) == {"nl-36800-XV", "nl-36800-XVI", "nl-36800-V", "nl-stb-2026-2"}
    published = {key for key, item in result.items() if item.status.phase is Phase.PUBLISHED}
    assert published == {"nl-36800-XV", "nl-stb-2026-2"}


def test_nummer_met_een_ander_leesteken_is_hetzelfde_nummer(budget):
    """De bron schrijft bij stb-2026-377 '37035;XV'."""
    bills = [renumbered(budget, 37035, suffix) for suffix in ("XV", "V")]
    result = normalize(bills, [law(dossiers=["37035;XV"], subjects=[BUDGET_SUBJECT])])
    assert "staatsblad" in result["nl-37035-XV"].identifiers
    assert result["nl-37035-XV"].relations == []
    assert len(result) == 2


def test_incidentele_begroting_heeft_geen_toevoeging(budget):
    bill = renumbered(budget, 36757, None)
    published = [law("stb-2025-287", ["36757"]), law("stb-2025-330", ["36757"])]
    (dossier,) = normalize([bill], published).values()
    assert (dossier.id, dossier.kind) == ("nl-36757", BUDGET)
    assert dossier.identifiers["staatsblad"] == ["stb-2025-287", "stb-2025-330"]


def test_raming_van_de_kamer_is_geen_wet(budget):
    """De zaken 36714 en 36919 heten 'Begroting', maar hebben geen voorstel van wet."""
    documents = [d for d in budget["Document"] if d["Soort"] != "Voorstel van wet"]
    assert normalize([{**budget, "Document": documents}]) == {}


@pytest.mark.parametrize(
    ("changes", "notes"),
    [
        ({"subjects": [BUDGET_SUBJECT]}, 0),
        ({"title": "Wet tot vaststelling van de begrotingsstaat van Financiën"}, 1),
        ({"title": "Wet houdende jaarverslag en slotwet Staten-Generaal 2025"}, 1),
    ],
)
def test_begrotingswet_zonder_zaak_zegt_als_alleen_de_titel_het_bewijs_is(budget, changes, notes):
    dossier = normalize([budget], [law(dossiers=["36625-XIII"], **changes)])["nl-stb-2026-1"]
    assert dossier.kind == BUDGET
    assert [(r.kind, r.target) for r in dossier.relations] == [("genoemd-kamerstuk", "36625-XIII")]
    note = (
        "Het Staatsblad geeft bij deze wet een ander onderwerp dan begroting, en LexScope heeft "
        "geen bijbehorende zaak van de Tweede Kamer. Het type volgt alleen uit de titel."
    )
    assert dossier.quality_notes == [note][:notes]


@pytest.mark.parametrize(
    "changes",
    [
        {"subjects": [BUDGET_SUBJECT]},
        {"title": "Wet tot wijziging van de Comptabiliteitswet over de slotwet"},
    ],
)
def test_soort_van_de_zaak_wint_van_onderwerp_en_titel(bill, budget, changes):
    """Noemt de Tweede Kamer het wetgeving, dan is het geen begrotingswet."""
    bill["Afgedaan"] = True
    dossier = normalize([bill, budget], [law(**changes)])["nl-36932"]
    assert (dossier.kind, dossier.identifiers["staatsblad"]) == ("wet", ["stb-2026-1"])
    assert dossier.status.uncertainty == "De ingangsdatum is nog niet bekend."


def test_onderwerp_telt_wel_als_de_koppeling_niet_zeker_is(bill, budget):
    """Zolang de zaak loopt, is niet zeker dat de publicatie daarbij hoort."""
    published = law(subjects=[BUDGET_SUBJECT])
    result = normalize([bill, budget], [published])
    assert "staatsblad" not in result["nl-36932"].identifiers
    assert result["nl-stb-2026-1"].kind == BUDGET
    assert result["nl-stb-2026-1"].quality_notes == [
        "Dossier 36932 loopt volgens de Tweede Kamer nog."
    ]


def test_begroting_koppelt_alleen_op_het_hele_nummer(budget):
    bill = renumbered(budget, 36757, None)
    result = normalize([bill], [law(dossiers=["36757-XV"], subjects=[BUDGET_SUBJECT])])
    assert set(result) == {"nl-36757", "nl-stb-2026-1"}
    assert "staatsblad" not in result["nl-36757"].identifiers


def test_begrotingswet_verandert_andere_dossiers_niet(bill, budget):
    """Zij delen hun nummer met niemand, ook niet als de cijfers gelijk zijn."""
    budget = renumbered(budget, 36932, "XV")
    laws = [law(dossiers=["36932"]), law("stb-2026-2", ["36932-XV"])]
    bill["Afgedaan"] = True
    alone, both = normalize([bill], laws[:1]), normalize([bill, budget], laws)
    assert both.keys() - alone.keys() == {"nl-36932-XV"}
    assert both["nl-36932"] == alone["nl-36932"]


def test_wachten_op_de_begrotingen_van_de_tweede_kamer(bill):
    """Zonder die zaken zouden ze eerst onder hun Staatsbladnummer staan en later verhuizen."""
    published = law("stb-2026-364", ["36945-IIA"], subjects=[BUDGET_SUBJECT])
    assert set(normalize([bill], [published])) == {"nl-36932"}


def test_wet_over_overheidsfinancien_is_geen_begrotingswet(budget):
    title = "Wet tot wijziging van de Wet houdbare overheidsfinanciën"
    assert normalize([budget], [law(title=title)])["nl-stb-2026-1"].kind == "wet"


def test_amvb_blijft_los_van_genoemd_kamerstuk(bill):
    result = normalize([bill], [law(type="AMvB")])
    assert result["nl-stb-2026-1"].kind == "amvb"
    assert [r.kind for r in result["nl-stb-2026-1"].relations] == ["genoemd-kamerstuk"]
    assert "staatsblad" not in result["nl-36932"].identifiers


def touching(titles=None, **regulations):
    """Eén publicatie die de genoemde regelingen raakt, met per regeling de soorten wijziging."""
    (change,) = bwb("2027-01-01")["changes"]["BWBR0000001"]
    changes = {key: [{**change, "change": c} for c in found] for key, found in regulations.items()}
    return {"changes": changes} | ({} if titles is None else {"titles": titles})


def test_gewijzigde_en_ingetrokken_regelingen_zijn_relaties():
    titles = {
        "BWBR0000003": {"text": "Wet drie", "status": "officieel"},
        "BWBR0000001": {"text": "Besluit een", "status": "redactioneel"},
        "BWBR0000002": {"text": "Wet twee", "status": "officieel"},
    }
    changes = touching(
        titles,
        BWBR0000003=["vervallen", "nieuw"],
        BWBR0000002=["wijziging", "intrekking-regeling"],
        BWBR0000001=["wijziging", "wijziging"],
        BWBR0000004=["nieuwe-regeling", "wijziging"],
        BWBR0000005=["nieuwe-regeling", "intrekking-regeling"],
    )
    (dossier,) = normalize([], [law(dossiers=["36932", "36881"])], changes).values()
    assert [(r.kind, r.target, r.note) for r in dossier.relations if r.source == "bwb"] == [
        ("trekt-in", "BWBR0000002", "Wet twee"),
        ("wijzigt", "BWBR0000001", "Besluit een (redactionele titel)"),
        ("wijzigt", "BWBR0000003", "Wet drie"),
    ]
    assert dossier.relations[-1].url == "https://wetten.overheid.nl/BWBR0000003"
    assert [r.kind for r in dossier.relations[:2]] == ["genoemd-kamerstuk"] * 2


def test_alleen_wat_de_publicatie_zelf_doet_is_een_relatie():
    changes = touching(
        BWBR0000001=["wijziging"],
        BWBR0000002=["wijziging", "nieuw"],
        BWBR0000003=["nieuwe-regeling"],
        BWBR0000004=["intrekking-regeling", "intrekking-regeling"],
        BWBR0000005=["intrekking-regeling"],
        BWBR0000006=["wijziging", "vervallen"],
        BWBR0000007=["", "iets-nieuws"],
    )
    found = changes["changes"]
    found["BWBR0000001"][0]["juncto"] = True
    found["BWBR0000002"][0]["juncto"] = True
    found["BWBR0000003"][0]["juncto"] = True
    found["BWBR0000004"][1]["lapsed"] = True  # De bron zegt dit alleen bij de artikelen.
    found["BWBR0000006"][1]["lapsed"] = True
    (dossier,) = normalize([], [law(dossiers=[])], changes).values()
    assert [(r.kind, r.target) for r in dossier.relations] == [
        ("trekt-in", "BWBR0000005"),
        ("vervalt-van-rechtswege", "BWBR0000004"),
        ("wijzigt", "BWBR0000002"),
        ("wijzigt", "BWBR0000006"),
    ]
    # Anders lijkt het of dit dossier de andere regelingen invoerde.
    assert dossier.identifiers["bwb"] == ["BWBR0000002", "BWBR0000005", "BWBR0000006"]
    # Ook de datum zegt alleen iets over de regelingen die de publicatie zelf raakt. Een soort die
    # we niet kennen telt mee, want de datum klopt dan nog wel.
    (moment,) = [e for e in dossier.events if e.kind == "in-werking"]
    assert moment.note == "Betreft BWBR0000002, BWBR0000005, BWBR0000006, BWBR0000007"


def lapsing(*changes, titles=None):
    """Een publicatie die op 2027-01-01 ingaat en waardoor BWBR0000009 op deze manier vervalt."""
    data = bwb("2027-01-01")
    (template,) = data["changes"]["BWBR0000001"]
    data["changes"]["BWBR0000009"] = [{**template, **change} for change in changes]
    return data if titles is None else {**data, "titles": titles}


LAPSED = {"change": "intrekking-regeling", "date": "2028-01-01", "lapsed": True}
REPEALED = {"change": "intrekking-regeling", "date": "2028-01-01"}


@pytest.mark.parametrize(("day", "expected"), [("2028-01-01", {"date": "2028-01-01"}), (None, {})])
def test_verval_van_rechtswege_is_een_eigen_soort_relatie(day, expected):
    titles = {"BWBR0000009": {"text": "Regeling negen", "status": "redactioneel"}}
    changes = lapsing({**REPEALED, "date": day}, {**LAPSED, "date": day}, titles=titles)
    (dossier,) = normalize([], [law(dossiers=[])], changes).values()
    relation, amended = dossier.to_dict()["relations"]
    # Een onbekende dag staat er niet, net als bij andere soorten.
    assert relation == {
        "kind": "vervalt-van-rechtswege",
        "target": "BWBR0000009",
        "source": "bwb",
        "url": "https://wetten.overheid.nl/BWBR0000009",
        "note": "Regeling negen (redactionele titel)",
        **expected,
    }
    assert amended["kind"] == "wijzigt" and "date" not in amended


@pytest.mark.parametrize("day", ["2020-01-01", "2028-01-01", None])
def test_verval_van_rechtswege_verandert_verder_niets_aan_het_dossier(day):
    (plain,) = normalize([], [law(dossiers=[])], bwb("2027-01-01")).values()
    changes = lapsing({**REPEALED, "date": day}, {**LAPSED, "date": day})
    (dossier,) = normalize([], [law(dossiers=[])], changes).values()
    assert dossier.relations[0].note == "BWBR0000009"
    dossier.relations.pop(0)
    assert dossier == plain


@pytest.mark.parametrize(
    "changes",
    [
        [REPEALED],
        [{**LAPSED, "change": "vervallen"}],
        [{**LAPSED, "juncto": True}],
        [LAPSED, REPEALED, {"change": "nieuwe-regeling", "date": "2027-01-01"}],
    ],
    ids=["zonder melding", "alleen een artikel", "via een andere wet", "eigen regeling"],
)
def test_geen_verval_van_rechtswege(changes):
    (dossier,) = normalize([], [law(dossiers=[])], lapsing(*changes)).values()
    assert "vervalt-van-rechtswege" not in [r.kind for r in dossier.relations]


@pytest.mark.parametrize("other", [LAPSED, REPEALED], ids=["met melding", "zonder melding"])
def test_verval_op_meer_dan_een_dag_krijgt_geen_datum(other):
    changes = lapsing(LAPSED, {**other, "date": "2029-01-01"})
    (dossier,) = normalize([], [law(dossiers=[])], changes).values()
    assert [(r.kind, r.date) for r in dossier.relations] == [
        ("vervalt-van-rechtswege", None),
        ("wijzigt", None),
    ]


@pytest.mark.parametrize("other", [None, "2040-01-01"])
def test_datum_van_een_andere_wet_maakt_een_novelle_niet_gedeeltelijk_van_kracht(other):
    changes = bwb("2026-11-01", other)
    changes["changes"]["BWBR0000001"][1]["juncto"] = True
    (dossier,) = normalize([], [law(dossiers=[])], changes).values()
    assert [e.date for e in dossier.events if e.kind == "in-werking"] == ["2026-11-01"]
    assert dossier.status.phase == Phase.IN_FORCE


def founded(*changes, visible="2027-01-01", kind="AMvB"):
    """De grondslagen bij een publicatie die BWBR0000001 raakt met deze (soort, dag, publicatie)."""
    (template,) = bwb("2027-01-01")["changes"]["BWBR0000001"]
    found = [
        {**template, "change": change, "date": day, "publication": publication}
        for change, day, publication in changes
    ]
    first = {
        "visible": visible,
        "publications": sorted({item[2] for item in changes if item[1] == visible}),
        "laws": {"BWBR0000009": "Wet negen", "BWBR0000008": "BWBR0000008"},
    }
    # Net als de koppeling: wijzigingen door de Staatscourant staan er niet in.
    found = [item for item in found if item["publication"].startswith("stb-")]
    data = {"changes": {"BWBR0000001": found}, "grounds": {"BWBR0000001": first}}
    (dossier,) = normalize([], [law(type=kind, dossiers=[])], data).values()
    return [r for r in dossier.relations if r.kind == "grondslag"]


NEW = ("nieuwe-regeling", "2027-01-01", "stb-2026-1")


def test_grondslag_van_een_amvb_met_een_eigen_regeling():
    relations = founded(NEW, ("wijziging", "2027-01-01", "stb-2026-1"))
    assert [(r.target, r.source, r.url, r.note) for r in relations] == [
        ("BWBR0000008", "bwb", "https://wetten.overheid.nl/BWBR0000008", "BWBR0000008"),
        ("BWBR0000009", "bwb", "https://wetten.overheid.nl/BWBR0000009", "Wet negen"),
    ]
    assert relations == founded(NEW, kind="RijksAMvB")


@pytest.mark.parametrize(
    ("changes", "options"),
    [
        ([NEW], {"kind": "Wet"}),
        ([("wijziging", "2027-01-01", "stb-2026-1")], {}),
        ([NEW], {"visible": "2027-07-01"}),
        ([NEW, ("wijziging", "2027-07-01", "stb-2026-2")], {"visible": "2027-07-01"}),
        ([NEW, ("wijziging", "2027-01-01", "stb-2026-2")], {}),
        ([NEW, ("wijziging", "2027-01-01", "stcrt-2026-2")], {}),
        ([NEW, ("nieuwe-regeling", "2027-01-01", "stb-2026-2")], {}),
        ([("nieuwe-regeling", None, "stb-2026-1")], {}),
    ],
    ids=[
        "wet",
        "alleen wijziging",
        "later toegevoegd",
        "door een andere publicatie",
        "andere wijziging op dezelfde dag",
        "ministeriële wijziging op dezelfde dag",
        "twee publicaties voeren in",
        "datum onbekend",
    ],
)
def test_grondslag_die_niet_zeker_bij_deze_publicatie_hoort_valt_weg(changes, options):
    assert founded(*changes, **options) == []


def test_dezelfde_grondslag_van_twee_regelingen_staat_er_een_keer():
    changes = touching(BWBR0000001=["nieuwe-regeling"], BWBR0000002=["nieuwe-regeling"])
    first = {"visible": "2027-01-01", "publications": ["stb-2026-1"]}
    changes["grounds"] = {
        "BWBR0000001": first | {"laws": {"BWBR0000009": "Wet negen"}},
        "BWBR0000002": first | {"laws": {"BWBR0000009": "Wet  9"}},
    }
    (dossier,) = normalize([], [law(type="AMvB", dossiers=[])], changes).values()
    assert [(r.kind, r.target, r.note) for r in dossier.relations] == [
        ("grondslag", "BWBR0000009", "Wet negen")
    ]


def test_gegevens_zonder_grondslag_blijven_bruikbaar():
    data = {"changes": bwb("2027-01-01")["changes"]}
    (dossier,) = normalize([], [law(type="AMvB", dossiers=[])], data).values()
    assert [r.kind for r in dossier.relations] == ["wijzigt"]


@pytest.mark.parametrize("titles", [None, {}, {"BWBR0000001": {"text": "Iets", "status": ""}}])
def test_zonder_bruikbare_titel_staat_het_nummer_er(titles):
    """Zoals bij gegevens die nog zonder titels zijn opgeslagen."""
    changes = touching(titles, BWBR0000001=["wijziging"])
    (dossier,) = normalize([], [law(dossiers=[])], changes).values()
    assert [r.note for r in dossier.relations] == ["BWBR0000001"]


def test_twee_publicaties_in_een_dossier_geven_een_relatie_per_regeling(bill):
    bill["Afgedaan"] = True
    first, second = bwb("2027-01-01"), bwb("2027-01-01", publication="stb-2026-2")
    both = first["changes"]["BWBR0000001"] + second["changes"]["BWBR0000001"]
    laws = [law(), law("stb-2026-2")]
    (dossier,) = normalize([bill], laws, {"changes": {"BWBR0000001": both}}).values()
    assert [(r.kind, r.target) for r in dossier.relations] == [("wijzigt", "BWBR0000001")]


def advice(identifier="stcrt-2026-1", day="2026-10-26"):
    return {
        "id": identifier,
        "title": "Advies Raad van State inzake het ontwerp van een algemene maatregel van bestuur",
        "published": day,
        "url": f"https://zoek.officielebekendmakingen.nl/{identifier}.html",
    }


@pytest.mark.parametrize("day", ["2026-09-01", "2026-10-26"], ids=["eerder", "later"])
def test_advies_is_een_document_en_verandert_verder_niets(day):
    decree = law(type="AMvB", dossiers=[])
    (without,) = normalize(publications=[decree]).values()
    decree["advice_documents"] = [advice(day=day)]
    (dossier,) = normalize(publications=[decree]).values()
    found = next(d for d in dossier.documents if d.id == "stcrt-2026-1")
    assert found.kind == "Advies Raad van State (Staatscourant)"
    assert (found.date, found.source) == (day, "officiele-publicaties")
    assert found.url.endswith("/stcrt-2026-1.html")
    # De datum is die van de publicatie, niet die van het advies. Er is dus geen gebeurtenis.
    dossier.documents.remove(found)
    assert dossier == without


def test_advies_staat_alleen_bij_amvbs():
    """Bij een wetsvoorstel komt het advies al uit de stukken van de Tweede Kamer."""
    (dossier,) = normalize(publications=[law(advice_documents=[advice()])]).values()
    assert [d.id for d in dossier.documents] == ["stb-2026-1"]


def test_verbeterblad_hoort_bij_de_publicatie():
    correction = law("stb-2026-1-n1", type="Verbeterblad")
    result = normalize([], [law(type="AMvB"), correction])
    assert set(result) == {"nl-stb-2026-1"}
    assert [d.id for d in result["nl-stb-2026-1"].documents] == ["stb-2026-1", "stb-2026-1-n1"]


def test_links_wijzen_naar_bestaande_officiele_paginas(bill):
    """De pagina per wetsvoorstel bestaat vaak niet; die van het stuk en de vergadering wel."""
    dossier = normalize([bill])["nl-36932"]
    proposal = next(d for d in dossier.documents if d.kind == "Voorstel van wet")
    assert dossier.url == proposal.url
    meetings = {b["Agendapunt"]["Activiteit"]["Nummer"] for b in bill["Besluit"] if b["Agendapunt"]}
    linked = {e.url.rpartition("=")[2] for e in dossier.events if e.kind.startswith("tk-")}
    assert linked and linked <= meetings


def test_voorstel_zonder_documenten_houdt_een_officiele_link(bill):
    bill["Document"] = []
    dossier = normalize([bill])["nl-36932"]
    assert dossier.url == "https://zoek.officielebekendmakingen.nl/dossier/36932"


def test_gepubliceerde_wet_linkt_naar_het_staatsblad(bill):
    dossier = normalize([{**bill, "Afgedaan": True}], [law()], bwb(None))["nl-36932"]
    assert dossier.url == "https://zoek.officielebekendmakingen.nl/stb-2026-1.html"


@pytest.mark.parametrize(
    ("outcome", "phase"), [("aangenomen", Phase.EK_ADOPTED), ("verworpen", Phase.REJECTED)]
)
@pytest.mark.parametrize("subject", ["Besluit Eerste Kamer inzake een wet", "Een wet"])
def test_uitkomst_uit_de_brief_van_de_eerste_kamer(fixture_bytes, outcome, phase, subject):
    row = json.loads(fixture_bytes("tweedekamer/zaak-36932-aangenomen.json"))["value"][0]
    (letter,) = [d for d in row["Document"] if d["Soort"] == "Brief Eerste Kamer"]
    letter |= {"Onderwerp": subject, "Uitkomst": outcome}
    dossier = normalize([row])["nl-36932"]
    assert (dossier.status.phase, dossier.status.uncertainty) == (phase, "")
    (event,) = [e for e in dossier.events if e.kind == "ek-besluit"]
    assert event.label == f"Besluit van de Eerste Kamer gemeld: {outcome}"
    assert letter["Nummer"] in event.url


@pytest.mark.parametrize(("day", "uncertain"), [("2026-07-15", True), ("2026-06-01", False)])
def test_latere_brief_van_de_eerste_kamer_maakt_de_status_onzeker(fixture_bytes, day, uncertain):
    """Zo'n brief kan het besluit zijn, maar niet elke brief zegt dat."""
    (row,) = json.loads(fixture_bytes("tweedekamer/zaak-36777-verworpen.json"))["value"]
    for decision in row["Besluit"]:
        decision["Soort"] = decision["Soort"].replace("verworpen", "aangenomen")
    letter = {"Id": "x", "Nummer": "2026D1", "Soort": "Brief Eerste Kamer", "Ondernummer": None}
    row["Document"].append({**letter, "Titel": "Een wet", "Onderwerp": None, "Datum": day})
    status = normalize([row])["nl-36777"].status
    assert status.phase is Phase.TK_ADOPTED
    assert bool(status.uncertainty) == uncertain


VOTE = {"Id": "h-ek-1-2-3", "Datum": "2026-10-05", "Url": "https://voorbeeld.nl/h-ek-1-2-3.html"}


def with_unread_letter(fixture_bytes, *outcomes, letter=None):
    (row,) = json.loads(fixture_bytes("tweedekamer/zaak-36932-aangenomen.json"))["value"]
    (found,) = [d for d in row["Document"] if d["Soort"] == "Brief Eerste Kamer"]
    found["Uitkomst"] = letter
    row["Handelingen"] = [VOTE | {"Uitkomst": outcome} for outcome in outcomes]
    return normalize([row])["nl-36932"]


@pytest.mark.parametrize(
    ("outcome", "phase"), [("aangenomen", Phase.EK_ADOPTED), ("verworpen", Phase.REJECTED)]
)
def test_uitkomst_uit_de_handelingen_vervangt_een_onleesbare_brief(fixture_bytes, outcome, phase):
    dossier = with_unread_letter(fixture_bytes, None, outcome)
    (event,) = [e for e in dossier.events if e.kind == "ek-besluit"]
    assert event.label == f"Besluit van de Eerste Kamer: {outcome}"
    assert (event.date, event.url, event.source) == (VOTE["Datum"], VOTE["Url"], STAATSBLAD)
    assert dossier.status == Status(phase, VOTE["Datum"], STAATSBLAD)


@pytest.mark.parametrize("outcomes", [(), (None,), ("aangenomen", "verworpen")])
def test_zonder_eenduidige_uitkomst_blijft_de_status_neutraal(fixture_bytes, outcomes):
    status = with_unread_letter(fixture_bytes, *outcomes).status
    assert (status.phase, status.source) == (Phase.EK_DECIDED, "tweede-kamer")
    assert status.uncertainty


def test_leesbare_brief_gaat_voor(fixture_bytes):
    dossier = with_unread_letter(fixture_bytes, "verworpen", letter="aangenomen")
    assert dossier.status.phase is Phase.EK_ADOPTED


def test_wet_van_voor_de_begindatum_telt_bij_een_bekend_voorstel(bill):
    bill["Afgedaan"] = True
    early = law(published="2024-12-02", signed="2024-11-20", earlier=True)
    result = normalize([bill], [early], bwb("2025-01-01"))
    assert list(result) == ["nl-36932"]
    assert result["nl-36932"].status.phase is Phase.IN_FORCE


@pytest.mark.parametrize("kind", ["Wet", "AMvB"])
def test_publicatie_van_voor_de_begindatum_wordt_geen_eigen_dossier(bill, kind, capsys):
    early = law(dossiers=["36932", "35001"], type=kind, earlier=True)
    assert list(normalize([bill], [early])) == ["nl-36932"]
    assert ("let op: stb-2026-1 " in capsys.readouterr().out) == (kind == "Wet")
