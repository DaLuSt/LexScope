"""Elke Nederlandse tekst heeft een Engelse, met dezelfde invulplekken en opmaak."""

import copy
import re
import tomllib

import pytest

from lexscope.model import Phase
from lexscope.normalize import texts as record_texts
from lexscope.site import english, keys
from lexscope.site import texts as site_texts
from lexscope.store import files
from lexscope.update import SOURCES
from tests.test_normalize_europe import act, proposal
from tests.test_update import run

PARTS = tomllib.loads(english.TEXTS.read_text("utf-8"))
# Invulplekken van de website en van de dossiers, tags met hun attributen, en tekens als `&amp;`.
FIXED = re.compile(r"%\(\w+\)s|\{\w+\}|<[^>]*>|&\w+;|%(?!\()")


def fault(dutch: str, text: str) -> str | None:
    """Wat er mis is met een vertaling, of niets."""
    if not text.strip() or text != text.strip():
        return "leeg, of met spaties aan het begin of eind"
    if sorted(FIXED.findall(dutch)) != sorted(FIXED.findall(text)):
        return "andere invulplekken of opmaak"
    if ("<" in FIXED.sub("", text)) or (">" in FIXED.sub("", text)):
        return "losse punthaak"
    return None


def test_elke_tekst_van_de_website_heeft_een_vertaling_en_andersom():
    assert PARTS["website"].keys() == keys.collect().keys()


def test_elke_tekst_in_een_dossier_heeft_een_vertaling():
    own = {value for name, value in vars(record_texts).items() if name.isupper()}
    sources = {text for name, _, content in SOURCES.values() for text in (name, content)}
    assert own | sources | {str(phase) for phase in Phase} <= english.load().keys()


def test_geen_tekst_staat_er_twee_keer_met_een_andere_vertaling():
    assert not PARTS["website"].keys() & PARTS["dossiers"].keys()


def test_vertalingen_houden_hun_invulplekken_en_opmaak():
    faults = {dutch: fault(dutch, text) for dutch, text in english.load().items()}
    assert {dutch: found for dutch, found in faults.items() if found} == {}


@pytest.mark.parametrize(
    "text",
    [
        "",
        " Based on %(regeling)s",
        "Based on",
        "Based on %(rule)s",
        "Based on <b>%(regeling)s</b>",
        "Based on %(regeling)s <",
        "Based on %(regeling)s and %(regeling)s",
    ],
)
def test_een_foute_vertaling_valt_op(text):
    assert fault("Rust op %(regeling)s", text)


def test_maanden_blijven_twaalf_in_dezelfde_volgorde():
    for dutch in (site_texts.MONTHS, site_texts.BROWSER["tijdlijn"]["shortMonths"]):
        assert len(english.translate(dutch).split()) == 12
    assert english.translate(site_texts.MONTHS).split()[4] == "May"


def test_een_onbekende_tekst_is_een_fout():
    with pytest.raises(KeyError):
        english.translate("Deze tekst bestaat niet")


VOTE = "Stemming in de plenaire vergadering van het EP"
EU, PENDING, LAW = "eu-2025-0001-cod", "eu-2025-0002-cod", "nl-stb-2026-1"
FIELDS = "id origin kind identifiers eurovoc transposition_deadlines sources quality".split()


@pytest.fixture
def make(tmp_path, raw):
    """Een dataset uit de pijplijn, met een voorstel en handeling die alles in het Engels hebben."""
    eu = raw["eu-cellar"]
    eu["proposals"]["52025PC0001"] = proposal(
        ("2025-03-01", "VOTE_byEP"),
        titles={"NLD": "Voorstel", "ENG": "Proposal"},
        subjects=["TVA", "MARI"],
        service=["TAXUD"],
        authors=["COM"],
        eurovoc=["http://eurovoc.europa.eu/4658"],
    )
    eu["acts"]["32026R0001"] = act(
        titles={"NLD": "Verordening", "ENG": "Regulation"}, amends=["32020R0001", "32020R0002"]
    )
    eu["amended"] = {"32020R0001": "Verordening van toen"}
    eu["amended_en"] = {"32020R0001": "Regulation of then"}
    eu["labels"] = {
        "event/VOTE_byEP": VOTE,
        "subject-matter/TVA": "Btw",
        "subject-matter/MARI": "Zeevervoer",
        "corporate-body/TAXUD": "Belastingen",
        "corporate-body/COM": "Europese Commissie",
    }
    eu["labels_en"] = {
        "event/VOTE_byEP": "Vote in plenary",
        "subject-matter/TVA": "Value added tax",
        "subject-matter/MARI": "Maritime transport",
        "corporate-body/TAXUD": "Taxation",
        "corporate-body/COM": "European Commission",
        "eurovoc/4658": "commercial vehicle",
    }

    def build(**changes):
        eu.update(changes)
        run(tmp_path / "data", raw)
        return files.read(tmp_path / "data")

    return build


def test_eu_dossier_krijgt_de_officiele_engelse_teksten(make):
    shown, dutch = english.localize(make())
    record = shown.records[EU]
    assert (record["title"], record["language"]) == ("Regulation", "en")
    assert record["alternative_titles"] == ["Proposal"]
    assert {(d["title"], d["kind"], d["language"]) for d in record["documents"]} == {
        ("Proposal", "Commission proposal", "en"),
        ("Regulation", "Adopted regulation", "en"),
    }
    assert set(record["subjects"]) == {"Value added tax", "Maritime transport"}
    assert (record["responsible"], record["institutions"]) == (
        ["Taxation"],
        ["European Commission"],
    )
    labels = {event["kind"]: event["label"] for event in record["events"]}
    assert labels["VOTE_byEP"] == "Vote in plenary"
    assert labels["gepubliceerd"] == "Published in the Official Journal"
    notes = {item["target"]: item["note"] for item in record["relations"]}
    # Zonder titel staat er het nummer. Dat is geen Nederlands.
    assert notes["32020R0001"] == "Regulation of then"
    assert notes["32020R0002"] == "32020R0002"
    assert not dutch & {"Verordening", VOTE, "Btw", "Belastingen", "32020R0002"}


def test_zonder_engels_blijft_het_nederlands_en_staat_het_in_de_lijst(make):
    before = make(labels_en={}, amended_en={})
    del before.raw["eu-cellar"]["labels_en"], before.raw["eu-cellar"]["amended_en"]
    shown, dutch = english.localize(before)
    record = shown.records[PENDING]
    assert (record["title"], record["language"]) == ("Voorstel", "nl")
    assert record["documents"][0]["title"] == "Voorstel"
    assert record["documents"][0]["language"] == "nl"
    assert shown.records[EU]["subjects"] == before.records[EU]["subjects"]
    assert {"Voorstel", VOTE, "Btw", "Belastingen", "Verordening van toen"} <= dutch
    assert "bedrijfsvoertuig" in dutch  # Een trefwoord uit de sectortabel.


def test_titel_volgt_de_handeling_ook_als_het_voorstel_net_zo_heet(make):
    dataset = make()
    items = dataset.raw["eu-cellar"]
    items["proposals"]["52025PC0001"]["titles"] = {"NLD": "Verordening", "ENG": "Proposal"}
    for document in dataset.records[EU]["documents"]:
        document["title"] = "Verordening"
    assert english.localize(dataset)[0].records[EU]["title"] == "Regulation"
    del items["acts"]["32026R0001"]["titles"]["ENG"]
    shown, dutch = english.localize(dataset)
    assert (shown.records[EU]["title"], shown.records[EU]["language"]) == ("Verordening", "nl")
    assert "Verordening" in dutch


def test_titel_die_al_engels_was_is_geen_nederlands(make):
    dataset = make()
    dataset.records[PENDING] |= {"title": "Only English", "language": "en"}
    dataset.records[PENDING]["documents"][0] |= {"title": "Only English", "language": "en"}
    del dataset.raw["eu-cellar"]["proposals"]["52025PC0002"]
    shown, dutch = english.localize(dataset)
    assert shown.records[PENDING]["language"] == "en"
    assert "Only English" not in dutch


def test_naam_met_twee_betekenissen_blijft_nederlands(make):
    """Twee codes met dezelfde Nederlandse naam. Bij een stap is de code bekend, hier niet."""
    dataset = make()
    eu = dataset.raw["eu-cellar"]
    eu["labels"] |= {"subject-matter/IVAT": "Btw", "event/DIS_byEP": VOTE}
    eu["labels_en"] |= {"subject-matter/IVAT": "Value Added Tax", "event/DIS_byEP": "Discussion"}
    shown, _ = english.localize(dataset)
    assert "Value added tax" in shown.records[EU]["subjects"]
    assert "Vote in plenary" in [event["label"] for event in shown.records[EU]["events"]]
    eu["labels_en"]["subject-matter/IVAT"] = "Something else"
    shown, dutch = english.localize(dataset)
    assert "Btw" in shown.records[EU]["subjects"]
    assert "Btw" in dutch


def test_nederlands_dossier_houdt_de_woorden_van_de_bron(make):
    dataset = make()
    before = dataset.records[LAW]
    before |= {"subjects": ["Btw"], "responsible": ["Ministerie", "Leden van de Tweede Kamer"]}
    before["status"]["uncertainty"] = "De ingangsdatum is nog niet bekend."
    before["quality_notes"] = [
        "De bron meldt op 2026-02-01 goedkeuring door de Raad van een standpunt van het Parlement, "
        "maar dat standpunt ontbreekt. Dit telt niet als vaststelling.",
        "Het BWB noemt meer dan één dossier: 36800, 36801.",
    ]
    before["documents"][0]["kind"] = "Onbekende soort"
    before["relations"] = [
        {
            "kind": "wijzigt",
            "target": "BWBR0000002",
            "note": "Regeling (redactionele titel)",
            "url": "",
        },
        {"kind": "wijzigt", "target": "BWBR0000003", "note": "BWBR0000003", "url": ""},
        {
            "kind": "genoemd-kamerstuk",
            "target": "36800",
            "note": "Genoemd bij de publicatie. Dit is geen bewijs van een inhoudelijke relatie.",
            "url": "",
        },
    ]
    shown, dutch = english.localize(dataset)
    record = shown.records[LAW]
    assert (record["title"], record["language"]) == (before["title"], "nl")
    assert record["subjects"] == ["Btw"]
    assert record["responsible"] == ["Ministerie", "Members of the House of Representatives"]
    assert record["status"]["uncertainty"] == "The start date is not yet known."
    assert record["quality_notes"][1] == (
        "The Basiswettenbestand mentions more than one dossier: 36800, 36801."
    )
    assert record["status"]["phase"] == before["status"]["phase"]
    assert "on 2026-02-01, but" in record["quality_notes"][0]
    assert [item["note"] for item in record["relations"]] == [
        "Regeling (redactionele titel)",
        "BWBR0000003",
        "Mentioned in the publication. This is not evidence of a substantive relationship.",
    ]
    labels = [event["label"] for event in record["events"]]
    assert "Published in the Bulletin of Acts and Decrees (stb-2026-1)" in labels
    assert {before["title"], "Btw", "Ministerie", "Onbekende soort"} <= dutch
    assert "Regeling (redactionele titel)" in dutch
    assert not dutch & {"", "BWBR0000003", "Leden van de Tweede Kamer"}


def test_omzetting_houdt_nummer_en_datum(make):
    dataset = make()
    notes = ["Publicatieblad niet vermeld, 186, 2026-06-10", "Staatsblad, stb-2025-449"]
    dataset.records[EU]["relations"] = [
        {"kind": "nederlandse-omzetting", "target": "7", "note": note, "url": ""} for note in notes
    ]
    shown, dutch = english.localize(dataset)
    assert [item["note"] for item in shown.records[EU]["relations"]] == [
        "Official Journal not specified, 186, 2026-06-10",
        "Staatsblad, stb-2025-449",
    ]
    assert notes[1] in dutch
    assert notes[0] not in dutch


def test_bronnen_en_voorhang(make):
    dataset = make()
    dataset.sources["bwb"]["last_error"] = {"message": "Te weinig dossiers"}
    dataset.voorhang = {
        "items": [
            {"subject": "Ontwerpbesluit", "article": "Artikel 1"},
            {"subject": "Voornemen", "article": ""},
        ]
    }
    shown, dutch = english.localize(dataset)
    assert shown.sources["bwb"]["content"] == "Entry into force"
    assert shown.sources["bwb"]["last_error"] == {"message": "Te weinig dossiers"}
    assert {"Te weinig dossiers", "Ontwerpbesluit", "Artikel 1"} <= dutch
    assert "" not in dutch


def test_invoer_en_vaste_waarden_veranderen_niet(make):
    dataset = make()
    before = copy.deepcopy(dataset)
    shown, _ = english.localize(dataset)
    assert dataset == before
    assert list(shown.records) == list(before.records)
    for key, record in before.records.items():
        assert record.keys() == shown.records[key].keys()
        assert [record[name] for name in FIELDS] == [shown.records[key][name] for name in FIELDS]
        for name, fixed in (
            ("events", ("kind", "date", "date_status", "source")),
            ("documents", ("id", "date", "source")),
            ("relations", ("kind", "target", "source")),
        ):
            assert [[item[f] for f in fixed] for item in record[name]] == [
                [item[f] for f in fixed] for item in shown.records[key][name]
            ]


def test_namen_bij_een_sector(make):
    names = english.subject_names(make())
    assert names["Btw"] == "Value added tax"
    assert names["bedrijfsvoertuig"] == "commercial vehicle"


def test_link_naar_eur_lex_is_engels_als_dat_stuk_een_engelse_titel_heeft(make):
    def link(language, celex):
        return f"https://eur-lex.europa.eu/legal-content/{language}/TXT/?uri=CELEX:{celex}"

    corrected = "32020R0003R(01)"
    handling = act(
        titles={"NLD": "Verordening", "ENG": "Regulation"},
        amends=["32020R0001", "32020R0002", corrected],
    )
    dataset = make(
        acts={"32026R0001": handling},
        amended_en={"32020R0001": "Regulation of then", corrected: "Corrigendum"},
    )
    shown, _ = english.localize(dataset)
    record = shown.records[EU]
    assert record["url"] == link("EN", "32026R0001")
    assert {item["id"]: item["url"] for item in record["documents"]} == {
        celex: link("EN", celex) for celex in ("52025PC0001", "32026R0001")
    }
    assert {event["url"] for event in record["events"]} <= {
        link("EN", "52025PC0001"),
        link("EN", "32026R0001"),
    }
    # Van twee gewijzigde handelingen is er een Engelse titel, van de derde niet.
    assert {item["target"]: item["url"] for item in record["relations"]} == {
        "32020R0001": link("EN", "32020R0001"),
        "32020R0002": link("NL", "32020R0002"),
        "32020R0003R(01)": link("EN", "32020R0003R%2801%29"),
    }
    pending = shown.records[PENDING]
    for item in (pending, *pending["documents"], *pending["events"]):
        assert item["url"] == link("NL", "52025PC0002")


def test_andere_adressen_blijven_gelijk(make):
    dataset = make()
    urls = ["https://wetten.overheid.nl/NL/TXT/", "https://eur-lex.europa.eu/oj/NL/TXT/"]
    dataset.records[EU]["documents"][0]["url"] = urls[0]
    dataset.records[EU]["documents"][1]["url"] = urls[1]
    shown, _ = english.localize(dataset)
    assert [item["url"] for item in shown.records[EU]["documents"]] == urls
    for before, after in zip(
        dataset.records[LAW]["events"], shown.records[LAW]["events"], strict=True
    ):
        assert after["url"] == before["url"]
    assert shown.records[LAW]["url"] == dataset.records[LAW]["url"]


def test_goedgekeurde_teksten_die_makkelijk_verwisselen():
    """Een mens keurde deze goed. Wie ze wijzigt, moet dat bewust doen."""
    expected = {
        site_texts.MONTHS: "January February March April May June July August September October "
        "November December",
        "besluit Eerste Kamer genomen": "Senate decision taken, outcome not known",
        "aangenomen door de Eerste Kamer": "passed by the Senate",
        "verworpen": "rejected",
        record_texts.HOUSE_ADOPTED: "Passed by the House of Representatives",
        record_texts.HOUSE_REJECTED: "Rejected by the House of Representatives",
        record_texts.SENATE_REPORTED: "Senate decision reported",
        record_texts.SENATE_REPORTED_ADOPTED: "Senate decision reported: passed",
        record_texts.SENATE_REPORTED_REJECTED: "Senate decision reported: rejected",
        record_texts.SENATE_ADOPTED: "Senate decision: passed",
        record_texts.SENATE_REJECTED: "Senate decision: rejected",
    }
    assert {dutch: english.translate(dutch) for dutch in expected} == expected


def test_elke_eigen_tekst_hoort_bij_een_veld():
    """Anders blijft een nieuwe tekst Nederlands op de Engelse website."""
    own = {value for name, value in vars(record_texts).items() if name.isupper()}
    apart = {record_texts.UNOFFICIAL_TITLE, record_texts.NO_JOURNAL}
    # Deze staan alleen bij de uitvoeringsregels, die geen dossiers zijn.
    apart |= {record_texts.IN_FORCE_PARTLY, record_texts.APPLICABLE_PARTLY}
    assert frozenset().union(*english.OWN.values()) == own - apart


def test_leidend_stuk_volgt_uit_het_adres(make):
    """Twee handelingen met dezelfde Nederlandse titel. De datum zegt niet welke leidend is."""
    first = act(
        titles={"NLD": "Verordening", "ENG": "First"},
        adopts=["52025PC0003"],
        published=["2026-01-10"],
    )
    later = proposal(celex="52025PC0003", document_date=["2025-06-01"])
    dataset = make(
        proposals={"52025PC0001": proposal(), "52025PC0003": later},
        acts={
            "32026R0001": first,
            "32026R0002": first
            | {
                "celex": "32026R0002",
                "titles": {"NLD": "Verordening", "ENG": "Second"},
                "adopts": ["52025PC0001"],
                "published": ["2026-01-12"],
            },
        },
    )
    assert dataset.records[EU]["url"].endswith("32026R0001")
    record = english.localize(dataset)[0].records[EU]
    assert record["title"] == "First"
    titles = {item["id"]: item["title"] for item in record["documents"]}
    assert (titles["32026R0001"], titles["32026R0002"]) == ("First", "Second")
    # Heeft het leidende stuk geen Engelse titel, dan telt die van het andere niet.
    del dataset.raw["eu-cellar"]["acts"]["32026R0001"]["titles"]["ENG"]
    record = english.localize(dataset)[0].records[EU]
    assert (record["title"], record["language"]) == ("Verordening", "nl")


def test_woord_van_een_bron_blijft_ook_als_het_op_een_vaste_tekst_lijkt(make):
    dataset = make()
    law = dataset.records[LAW]
    names = ["Nieuw", "Nederland", "Leden van de Tweede Kamer"]
    law["institutions"] = names
    law["responsible"] = ["Nieuw", "Inwerkingtreding", "Onbekend"]
    law["quality_notes"] = ["Dossier Zorg loopt volgens de Tweede Kamer nog."]
    law["events"] = [
        law["events"][0] | {"label": label, "note": note}
        for label, note in (
            ("Eindtekst", "Ondertekend"),
            ("Van toepassing", "Betreft gevangenen"),
            ("Ondertekend", "Betreft BWBR0000001, BWBR0000002"),
            ("Ondertekend.", "NB Betreft BWBR0000001"),
        )
    ]
    kinds = ["Betreft gevangenen", "Ondertekend", "Nieuw", "Staatsblad", "Voorstel van wet"]
    law["documents"] = [law["documents"][0] | {"kind": kind} for kind in kinds]
    shown, dutch = english.localize(dataset)
    record = shown.records[LAW]
    assert record["institutions"] == names
    assert record["responsible"] == ["Nieuw", "Inwerkingtreding", "Unknown"]
    assert record["quality_notes"] == law["quality_notes"]
    assert [(event["label"], event["note"]) for event in record["events"]] == [
        ("Eindtekst", "Ondertekend"),
        ("Van toepassing", "Betreft gevangenen"),
        ("Signed", "Concerns BWBR0000001, BWBR0000002"),
        ("Ondertekend.", "NB Betreft BWBR0000001"),
    ]
    assert [item["kind"] for item in record["documents"]] == [
        *kinds[:3],
        english.translate("Staatsblad"),
        "Bill",
    ]
    assert {"Nieuw", "Betreft gevangenen", "Van toepassing", "Ondertekend."} <= dutch


def test_eu_stap_van_de_bron_krijgt_geen_vaste_tekst(make):
    dataset = make()
    step = dataset.records[EU]["events"][0]
    dataset.raw["eu-cellar"]["labels"]["event/XX_byEP"] = "Inwerkingtreding"
    dataset.records[EU]["events"] = [
        step | {"kind": "XX_byEP", "label": "Inwerkingtreding"},
        step | {"kind": "YY_byEP", "label": "Inwerkingtreding"},  # Ook de Nederlandse naam is weg.
        step | {"kind": "in-werking", "label": "Inwerkingtreding"},
        step | {"kind": "stap", "label": "Ondertekend"},
    ]
    shown, dutch = english.localize(dataset)
    labels = [event["label"] for event in shown.records[EU]["events"]]
    assert labels == ["Inwerkingtreding"] * 2 + ["Entry into force", "Ondertekend"]
    assert "Inwerkingtreding" in dutch


@pytest.mark.parametrize("empty", ["", "  "])
def test_leeg_engels_telt_als_ontbrekend(make, empty):
    dataset = make()
    eu = dataset.raw["eu-cellar"]
    eu["acts"]["32026R0001"]["titles"]["ENG"] = empty
    eu["amended_en"]["32020R0001"] = empty
    eu["labels_en"] = dict.fromkeys(eu["labels_en"], empty)
    shown, dutch = english.localize(dataset)
    record, before = shown.records[EU], dataset.records[EU]
    assert (record["title"], record["language"]) == ("Verordening", "nl")
    assert record["url"] == before["url"]
    for name in ("subjects", "responsible", "institutions", "relations"):
        assert record[name] == before[name]
    assert VOTE in [event["label"] for event in record["events"]]
    assert {"Verordening", "Verordening van toen", VOTE, "Btw", "bedrijfsvoertuig"} <= dutch


def test_namen_komen_uit_hun_eigen_lijst(make):
    """Dezelfde naam kan een onderwerp, een instelling en een trefwoord zijn."""
    dataset = make()
    eu = dataset.raw["eu-cellar"]
    name = "bedrijfsvoertuig"
    eu["labels"] |= {"subject-matter/X": name, "corporate-body/X": name}
    eu["labels_en"] |= {"subject-matter/X": "as subject", "corporate-body/X": "as body"}
    dataset.records[EU] |= {"subjects": [name], "responsible": [name], "institutions": [name]}
    dataset.records[LAW] |= {"subjects": [name], "responsible": [name], "institutions": [name]}
    shown, _ = english.localize(dataset)
    record = shown.records[EU]
    assert record["subjects"] == ["as subject"]
    assert record["responsible"] == record["institutions"] == ["as body"]
    for field in ("subjects", "responsible", "institutions"):
        assert shown.records[LAW][field] == [name]
