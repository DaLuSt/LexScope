from datetime import date

import pytest

from lexscope import ingest
from lexscope.http import SourceError

NEW = "2026-01-05T00:00:00"  # Een voorstel van na de begindatum


@pytest.fixture
def sources(monkeypatch):
    monkeypatch.setattr(
        ingest.tweede_kamer,
        "fetch_bills",
        lambda since, known: [{"Id": "a", "Datum": NEW, "known": known}],
    )
    monkeypatch.setattr(
        ingest.staatsblad,
        "fetch_publications",
        lambda since: [{"id": "stb-2026-1", "published": NEW[:10]}],
    )
    monkeypatch.setattr(ingest.staatsblad, "fetch_earlier", lambda numbers, since: [])
    monkeypatch.setattr(ingest.tweede_kamer, "fetch_voorhang", lambda since: [])
    monkeypatch.setattr(ingest.staatsblad, "add_advice", lambda items, previous, since: None)
    monkeypatch.setattr(ingest.cellar, "fetch_proposals", lambda since, known: {})
    monkeypatch.setattr(ingest.cellar, "fetch_acts", lambda since, known, proposals: {})
    monkeypatch.setattr(ingest.cellar, "fetch_upcoming_rules", lambda today, known: known)
    monkeypatch.setattr(ingest.cellar, "fetch_english", lambda acts, codes, previous: {})
    monkeypatch.setattr(ingest.bwb, "fetch_all", lambda ids, **options: {"ids": list(ids)})
    return monkeypatch


def fail(*args, **kwargs):
    raise SourceError("HTTP 503")


def outcomes(previous=None):
    return ingest.ingest(date(2024, 12, 24), previous or {}, date(2026, 12, 31))


def test_alle_bronnen(sources):
    result = outcomes()
    assert {name: o.error for name, o in result.items()} == dict.fromkeys(
        [
            "tweede-kamer",
            "voorhang",
            "officiele-publicaties",
            "eu-cellar",
            "bwb",
            "uitvoeringsregels",
        ]
    )
    assert result["bwb"].data == {"ids": ["stb-2026-1"]}


def test_bekende_handelingen_gaan_mee(sources):
    act = {"celex": "32026R0001", "type": ["REG"], "amends": []}
    sources.setattr(ingest.cellar, "fetch_acts", lambda since, known, proposals: known)
    sources.setattr(ingest.cellar, "fetch_labels", lambda codes: {})
    data = outcomes({"eu-cellar": {"proposals": {}, "acts": {"32026R0001": act}}})["eu-cellar"].data
    assert data["acts"] == {"32026R0001": act}


def test_storing_bij_een_bron_raakt_andere_niet(sources):
    sources.setattr(ingest.cellar, "fetch_acts", fail)
    result = outcomes()
    assert result["eu-cellar"].error == "HTTP 503"
    assert result["eu-cellar"].data is None
    # De uitvoeringsregels staan bij dezelfde dienst. Eén storing geeft zo één melding.
    assert result["uitvoeringsregels"].skipped
    separate = {"eu-cellar", "uitvoeringsregels"}
    assert all(o.error is None for name, o in result.items() if name not in separate)


def test_uitvoeringsregels_raken_andere_bronnen_niet(sources):
    known = [{"id": "32026R0900"}]
    assert outcomes({"uitvoeringsregels": known})["uitvoeringsregels"].data == known
    sources.setattr(ingest.cellar, "fetch_upcoming_rules", fail)
    assert [name for name, o in outcomes().items() if o.error] == ["uitvoeringsregels"]


@pytest.mark.parametrize(
    ("function", "source"), [("fetch_voorhang", "voorhang"), ("fetch_bills", "tweede-kamer")]
)
def test_voorhang_en_wetsvoorstellen_raken_elkaar_niet(sources, function, source):
    sources.setattr(ingest.tweede_kamer, function, fail)
    assert [name for name, outcome in outcomes().items() if outcome.error] == [source]


def test_onverwachte_fout_raakt_andere_niet(sources):
    sources.setattr(ingest.bwb, "fetch_all", lambda ids, **options: 1 / 0)
    result = outcomes()
    assert result["bwb"].error == "onverwachte fout: ZeroDivisionError: division by zero"
    assert all(o.error is None for name, o in result.items() if name != "bwb")


def test_bwb_wacht_op_staatsblad(sources):
    sources.setattr(ingest.staatsblad, "fetch_publications", fail)
    result = outcomes()
    assert result["bwb"].error == "overgeslagen: Staatsblad is niet opgehaald"
    assert [name for name, outcome in result.items() if outcome.skipped] == ["bwb"]


def test_gelezen_brief_van_de_eerste_kamer_blijft_bewaard(sources):
    letter = {"Id": "b", "Soort": "Brief Eerste Kamer"}
    sources.setattr(
        ingest.tweede_kamer,
        "fetch_bills",
        lambda since, known: [{"Id": "a", "Datum": NEW, "Document": [letter]}],
    )
    previous = {"Id": "a", "Datum": NEW, "Document": [{**letter, "Uitkomst": "verworpen"}]}
    result = outcomes({"tweede-kamer": [previous]})
    assert result["tweede-kamer"].data == [previous]


def case(number, day, addition=None, kind="Wetgeving"):
    dossier = {"Nummer": number, "Toevoeging": addition}
    return {"Id": str(number), "Soort": kind, "Datum": day, "Kamerstukdossier": [dossier]}


@pytest.mark.parametrize("failing", [False, True])
def test_wetten_van_voor_de_begindatum_worden_gezocht_bij_oudere_voorstellen(sources, failing):
    """Valt de Tweede Kamer uit, dan gelden de voorstellen van de vorige keer."""
    bills = [
        case(36618, "2024-09-20T00:00:00"),
        case(36002, "2022-01-01T00:00:00", "(R2160)"),
        case(36600, "2024-09-17T00:00:00", "IV", "Begroting"),
        case(36700, "2025-03-01T00:00:00"),
    ]
    sources.setattr(
        ingest.tweede_kamer, "fetch_bills", fail if failing else lambda since, known: bills
    )
    found = [{"id": "stb-2024-369", "published": "2024-12-01", "earlier": True}]
    asked = []
    sources.setattr(
        ingest.staatsblad, "fetch_earlier", lambda numbers, since: asked.append(numbers) or found
    )
    result = outcomes({"tweede-kamer": bills if failing else []})
    assert sorted(asked[0]) == ["36002", "36600-IV", "36618"]
    ids = [item["id"] for item in result["officiele-publicaties"].data]
    assert ids == ["stb-2026-1", "stb-2024-369"]
    assert result["bwb"].data == {"ids": ids}


def test_een_voorstel_dat_wegvalt_telt_ook_mee(sources):
    """Keurt een latere controle het antwoord af, dan blijven de vorige voorstellen staan."""
    asked = []
    sources.setattr(
        ingest.staatsblad, "fetch_earlier", lambda numbers, since: asked.append(numbers) or []
    )
    outcomes({"tweede-kamer": [case(36618, "2024-09-20T00:00:00")]})
    assert asked == [{"36618"}]


def test_handelingen_worden_gezocht_bij_de_opgehaalde_voorstellen(sources):
    proposals = {"52024PC0386": {"events": []}}
    seen = []
    sources.setattr(ingest.cellar, "fetch_proposals", lambda since, known: proposals)
    sources.setattr(
        ingest.cellar, "fetch_acts", lambda since, known, proposals: seen.append(proposals) or {}
    )
    outcomes()
    assert seen == [proposals]


def test_adviezen_gaan_uit_van_de_vorige_publicaties(sources):
    def add_advice(items, previous, since):
        items[0]["advice_documents"] = previous

    sources.setattr(ingest.staatsblad, "add_advice", add_advice)
    (item,) = outcomes()["officiele-publicaties"].data
    assert item["advice_documents"] == []
    (item,) = outcomes({"officiele-publicaties": [{"id": "oud"}]})["officiele-publicaties"].data
    assert item["advice_documents"] == [{"id": "oud"}]


def test_titels_gaan_uit_van_de_vorige_gegevens(sources):
    sources.setattr(ingest.cellar, "fetch_amended_titles", lambda acts, known: known)
    assert outcomes()["eu-cellar"].data["amended"] == {}
    previous = {"eu-cellar": {"proposals": {}, "acts": {}, "amended": {"32020R0001": "Titel"}}}
    assert outcomes(previous)["eu-cellar"].data["amended"] == {"32020R0001": "Titel"}


def test_engels_staat_naast_het_nederlands_en_gaat_uit_van_de_vorige_gegevens(sources):
    act = {"type": ["REG"], "amends": [], "subjects": ["TRAN"], "authors": ["EP"]}
    sources.setattr(
        ingest.cellar, "fetch_acts", lambda since, known, proposals: {"32026R0001": act}
    )
    sources.setattr(ingest.cellar, "fetch_labels", lambda codes: {"dutch": sorted(codes)})
    seen = []

    def fetch_english(acts, codes, previous):
        seen.append((list(acts), codes, previous))
        return {"amended_en": {}, "labels_en": {"corporate-body/EP": "European Parliament"}}

    sources.setattr(ingest.cellar, "fetch_english", fetch_english)
    previous = {"proposals": {}, "acts": {}, "labels_en": {}}
    data = outcomes({"eu-cellar": previous})["eu-cellar"].data
    assert data["labels_en"] == {"corporate-body/EP": "European Parliament"}
    own = {"corporate-body/EP", "subject-matter/TRAN"}
    assert data["labels"] == {"dutch": sorted(own)}
    ((acts, codes, known),) = seen
    assert (acts, known) == (["32026R0001"], previous)
    # De trefwoorden waar de sectorpagina een naam van toont, komen erbij.
    assert {code.partition("/")[0] for code in codes - own} == {"eurovoc"}
    assert "eurovoc/4658" in codes


def test_bekende_dossiers_blijven_gevolgd(sources):
    seen = {}
    sources.setattr(
        ingest.cellar, "fetch_proposals", lambda since, known: seen.update(eu=known) or {}
    )
    previous = {
        "tweede-kamer": [{"Id": "oud", "Datum": NEW}],
        "eu-cellar": {"proposals": {"52019PC0001": {}}, "acts": {}},
    }
    result = outcomes(previous)
    assert result["tweede-kamer"].data == [{"Id": "a", "Datum": NEW, "known": ["oud"]}]
    assert seen == {"eu": {"52019PC0001": {}}}


def test_alleen_publicaties_van_twee_jaar_terug_zijn_oud(sources):
    published = {"stb-2024-1": "2024-01-02", "stb-2024-2": "2024-12-30", "stb-2025-1": "2024-12-31"}
    items = [{"id": key, "published": day} for key, day in published.items()]
    sources.setattr(ingest.staatsblad, "fetch_publications", lambda since: items)
    sources.setattr(ingest.bwb, "fetch_all", lambda ids, **options: options)
    known = {"regulations": {}}
    assert outcomes({"bwb": known})["bwb"].data == {
        "old": {"stb-2024-1", "stb-2024-2"},
        "known": known,
        "today": date(2026, 12, 31),
    }
