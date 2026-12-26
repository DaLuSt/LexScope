import time
from datetime import date

import pytest

from lexscope.connectors import bwb, staatsblad
from lexscope.connectors.sru import search
from lexscope.http import SourceError

SINCE = date(2024, 12, 24)


def sru_page(total, *ids, extra=""):
    records = "".join(f"<recordData><identifier>{i}</identifier></recordData>" for i in ids)
    return f"<r><numberOfRecords>{total}</numberOfRecords>{records}{extra}</r>".encode()


def answers(*bodies):
    requests = []

    def get(url, params):
        requests.append(params)
        return bodies[len(requests) - 1]

    get.requests = requests
    return get


def test_sru_haalt_alle_paginas_op():
    get = answers(sru_page(3, "a", "b"), sru_page(3, "c"))
    assert len(list(search("u", {}, "q", page_size=2, get=get))) == 3
    assert [request["startRecord"] for request in get.requests] == ["1", "3"]


def test_sru_onvolledige_lijst_is_een_fout():
    with pytest.raises(SourceError, match="2 records ontvangen, 3 verwacht"):
        list(search("u", {}, "q", get=answers(sru_page(3, "a", "b"), sru_page(3))))


def test_sru_genegeerd_filter_is_een_fout():
    extra = "<diagnostic><message>SEARCH-IGNOREDQTEXT</message></diagnostic>"
    with pytest.raises(SourceError, match="SEARCH-IGNOREDQTEXT"):
        list(search("u", {}, "q", get=answers(sru_page(1, "a", extra=extra))))


def test_sru_leeg_resultaat_is_geen_fout():
    assert list(search("u", {}, "q", get=answers(sru_page(0)))) == []


def test_staatsblad_leest_echt_antwoord(fixture_bytes):
    get = answers(fixture_bytes("overheid/staatsblad-wet-amvb.xml"))
    items = {item["id"]: item for item in staatsblad.fetch_publications(SINCE, get=get)}
    assert {key: item["type"] for key, item in items.items()} == {
        "stb-2026-334": "Wet",
        "stb-2026-338": "AMvB",
        "stb-2026-484": "Wet",
    }
    act = items["stb-2026-484"]
    assert sorted({d.partition(";")[0] for d in act["dossiers"]}) == ["36748", "36947", "37022"]
    assert items["stb-2026-338"]["signed"] == "2026-10-19"
    assert items["stb-2026-338"]["url"].endswith("/stb-2026-338.html")


def test_staatsblad_van_voor_de_begindatum(fixture_bytes):
    get = answers(fixture_bytes("overheid/staatsblad-wet-amvb.xml"))
    items = staatsblad.fetch_earlier(["36800-IV", "36618"], SINCE, get=get)
    assert [(item["id"], item["earlier"]) for item in items] == [
        ("stb-2026-334", True),
        ("stb-2026-338", True),
        ("stb-2026-484", True),
    ]
    (request,) = get.requests
    assert request["query"].endswith(
        "w.publicatienaam==Staatsblad AND dt.date<2024-12-24 AND "
        '(w.behandeldDossier=="36618" OR w.behandeldDossier=="36800-IV"'
        ' OR w.behandeldDossier=="36800;IV" OR w.behandeldDossier=="kst-36618"'
        ' OR w.behandeldDossier=="kst-36800-IV")'
    )


def test_staatsblad_van_voor_de_begindatum_vraagt_in_delen():
    get = answers(*[sru_page(0)] * 2)
    assert staatsblad.fetch_earlier([str(n) for n in range(36000, 36026)], SINCE, get=get) == []
    assert [r["query"].count("behandeldDossier") for r in get.requests] == [50, 2]
    assert staatsblad.fetch_earlier([], SINCE, get=answers()) == []


def test_staatsblad_ontbrekend_veld_is_een_fout():
    with pytest.raises(SourceError, match="veld ontbreekt: title"):
        staatsblad.fetch_publications(SINCE, get=answers(sru_page(1, "stb-2026-1")))


def test_staatsblad_wijzigingsfilter():
    get = answers(sru_page(0))
    staatsblad.fetch_publications(SINCE, modified_since=date(2026, 12, 15), get=get)
    assert get.requests[0]["query"].endswith("dt.date>=2024-12-24 AND dt.modified>=2026-12-15")


ADVICE = "overheid/staatscourant-adviezen.xml"


def test_advies_hoort_bij_de_publicatie_met_hetzelfde_adviesnummer(fixture_bytes):
    get = answers(fixture_bytes(ADVICE))
    decree = {"id": "stb-2025-388", "advice": ["W13.25.00174/III"], "dossiers": []}
    other = {"id": "stb-2026-338", "advice": ["W04.25.00375/I"], "dossiers": []}
    bare = {"id": "stb-2026-1", "advice": [], "dossiers": []}
    staatsblad.add_advice([decree, other, bare], [], SINCE, get=get)
    assert [(a["id"], a["published"]) for a in decree["advice_documents"]] == [
        ("stcrt-2025-41036", "2025-12-02"),
        ("stcrt-2026-24869", "2026-07-13"),
    ]
    assert all(a["title"].startswith("Advies Raad van State") for a in decree["advice_documents"])
    assert decree["advice_documents"][0]["url"].endswith("/stcrt-2025-41036.html")
    # Het advies zonder nummer in de fixture hoort nergens bij, ook niet bij `bare`.
    assert other["advice_documents"] == bare["advice_documents"] == []
    (request,) = get.requests
    assert request["query"].endswith('dt.type=="advies Raad van State" AND dt.date>=2024-12-24')


@pytest.mark.parametrize(
    ("dossiers", "expected"),
    [
        (["29515;397"], ["stcrt-2025-41036"]),
        (["25295;1"], ["stcrt-2026-24869"]),
        ([], ["stcrt-2025-41036", "stcrt-2026-24869"]),
    ],
)
def test_advies_over_andere_kamerstukken_hoort_er_niet_bij(fixture_bytes, dossiers, expected):
    """Een echte fout in de bron: stcrt-2026-24869 draagt het nummer van een ander advies."""
    decree = {"id": "stb-2025-388", "advice": ["W13.25.00174/III"], "dossiers": dossiers}
    staatsblad.add_advice([decree], [], SINCE, get=answers(fixture_bytes(ADVICE)))
    assert [item["id"] for item in decree["advice_documents"]] == expected


@pytest.mark.parametrize(
    "body",
    [
        sru_page(0),
        sru_page(1, "stcrt-2025-1"),
        sru_page(1, "a", extra="<diagnostic><message>SEARCH-IGNOREDQTEXT</message></diagnostic>"),
    ],
    ids=["leeg", "veld-ontbreekt", "genegeerd-filter"],
)
def test_mislukte_adviezen_houden_het_staatsblad_niet_tegen(body, capsys):
    known = {"id": "stb-2025-388", "advice": ["W1"], "advice_documents": [{"id": "stcrt-2025-1"}]}
    fresh = [{"id": "stb-2025-388", "advice": ["W1"]}, {"id": "stb-2026-1", "advice": ["W2"]}]
    staatsblad.add_advice(fresh, [known], SINCE, get=answers(body))
    # Zonder veld is er niets bekend. Een lege lijst zou zeggen dat er wel is gezocht.
    assert fresh == [known, {"id": "stb-2026-1", "advice": ["W2"]}]
    assert "adviezen van de Raad van State" in capsys.readouterr().out


def test_bwb_vindt_regeling_een_keer(fixture_bytes):
    body = fixture_bytes("bwb/sru-stb-2026-27.xml").replace(
        b"<numberOfRecords>20<", b"<numberOfRecords>2<"
    )
    assert bwb.fetch_regulations("stb-2026-27", get=answers(body)) == ["BWBR0037522"]


def test_bwb_leest_ingangsdatum_en_inwerkingtredingsbesluit(fixture_bytes):
    get = answers(fixture_bytes("bwb/BWBR0052660.WTI"))
    dates = bwb.fetch_regulation("BWBR0052660", get=get)["changes"]
    assert {(d["publication"], d["date"]) for d in dates} == {("stb-2026-123", "2026-07-01")}
    assert all(d["commencement"] for d in dates)


@pytest.mark.parametrize(
    ("body", "message"),
    [
        (b"<html/>", "geen wetstechnische"),
        (b"<wetstechnische-informatie>", "ongeldige XML"),
        (b"<!DOCTYPE x><wetstechnische-informatie/>", "DTD"),
    ],
)
def test_bwb_onbruikbaar_bestand_is_een_fout(body, message):
    with pytest.raises(SourceError, match=message):
        bwb.fetch_regulation("BWBR0052660", get=answers(body))


def test_bwb_houdt_wijzigingen_op_dezelfde_datum_uit_elkaar():
    def details(change, source, order):
        return (
            f"<details><betreft>{change}</betreft>"
            f'<ontstaansbron><bron><bekendmaking urlidentifier="{source}"/></bron></ontstaansbron>'
            f'<inwerkingtreding><bron><bekendmaking urlidentifier="{order}"/></bron>'
            "</inwerkingtreding></details>"
        )

    body = (
        '<wetstechnische-informatie><datum waarde="2027-01-01">'
        + details("wijziging", "stb-2026-250", "stb-2026-397")
        + details("nieuw", "stb-2026-159", "stb-2026-376")
        + "</datum></wetstechnische-informatie>"
    )
    dates = bwb.fetch_regulation("BWBR0005537", get=answers(body.encode()))["changes"]
    assert [(d["publication"], d["change"], d["commencement"]) for d in dates] == [
        ("stb-2026-159", "nieuw", ["stb-2026-376"]),
        ("stb-2026-250", "wijziging", ["stb-2026-397"]),
    ]


@pytest.mark.parametrize(
    ("regulation", "title", "status"),
    [
        ("BWBR0052753", "Wet versterking regie volkshuisvesting", "officieel"),
        (
            "BWBR0052660",
            "Wijzigingsbesluit Schepenbesluit 2004 (aanpassen bepalingen betreffende het "
            "nationaal veiligheidscertificaat en enige andere wijzigingen)",
            "redactioneel",
        ),
    ],
)
def test_bwb_leest_de_citeertitel_met_haar_status(fixture_bytes, regulation, title, status):
    found = bwb.fetch_regulation(regulation, get=answers(fixture_bytes(f"bwb/{regulation}.WTI")))
    assert found["title"] == {"text": title, "status": status}


def test_bwb_neemt_alleen_de_huidige_titel_van_de_regeling_zelf():
    body = b"""<wetstechnische-informatie><algemene-informatie><citeertitels>
      <citeertitel status="officieel">Oude titel</citeertitel></citeertitels></algemene-informatie>
      <gerelateerde-regelgeving><citeertitel status="officieel">Andere regeling</citeertitel>
      </gerelateerde-regelgeving></wetstechnische-informatie>"""
    assert bwb.fetch_regulation("BWBR0000001", get=answers(body)) == {
        "title": None,
        "grounds": None,
        "changes": [],
    }


@pytest.mark.parametrize(
    ("name", "grounds"),
    [
        (
            "BWBR0052660",
            {
                "visible": "2026-07-01",
                "publications": ["stb-2026-123"],
                "laws": {"BWBR0001876": "Schepenwet"},
            },
        ),
        (
            "BWBR0052001",  # De tweede versie, van 1 januari 2026, mist het Besluit.
            {
                "visible": "2025-12-20",
                "publications": ["stb-2025-439"],
                "laws": {
                    "BWBR0020871": "Besluit financieel toetsingskader pensioenfondsen",
                    "BWBR0020809": "Pensioenwet",
                    "BWBR0018831": "Wet verplichte beroepspensioenregeling",
                    "BWBR0002368": "Algemene Kinderbijslagwet",
                },
            },
        ),
        # Zonder BWB-nummer.
        ("BWBR0052870-ingekort", {"visible": "2026-09-22", "publications": [], "laws": {}}),
        ("BWBR0052753", None),  # Een wet.
    ],
)
def test_bwb_leest_de_eerste_versie_van_de_grondslag(fixture_bytes, name, grounds):
    get = answers(fixture_bytes(f"bwb/{name}.WTI"))
    assert bwb.fetch_regulation(name.partition("-")[0], get=get)["grounds"] == grounds


def test_bwb_grondslag_zonder_naam_houdt_het_nummer():
    body = b"""<wetstechnische-informatie><gerelateerde-regelgeving><grondslagen>
      <grondslag bwb-id="BWBR0000002" zichtbaar-van="2026-01-01">Artikel 1</grondslag>
      </grondslagen></gerelateerde-regelgeving></wetstechnische-informatie>"""
    found = bwb.fetch_regulation("BWBR0000001", get=answers(body))["grounds"]
    assert found["laws"] == {"BWBR0000002": "BWBR0000002"}


def test_bwb_geeft_dossier_en_onbekende_ingangsdatum():
    body = b"""<wetstechnische-informatie><datum>
      <details><betreft>Aanhangig</betreft><ontstaansbron><bron>
        <dossiernummer>36991</dossiernummer></bron></ontstaansbron></details>
      <details><betreft>wijziging</betreft><ontstaansbron><bron>
        <dossiernummer>36395</dossiernummer><bekendmaking urlidentifier="stb-2025-141"/>
      </bron></ontstaansbron></details></datum></wetstechnische-informatie>"""
    assert bwb.fetch_regulation("BWBR0031788", get=answers(body))["changes"] == [
        {
            "publication": "stb-2025-141",
            "date": None,
            "change": "wijziging",
            "commencement": [],
            "dossiers": ["36395"],
        }
    ]


def test_bwb_houdt_een_novelle_en_verval_van_rechtswege_apart(fixture_bytes):
    get = answers(fixture_bytes("bwb/BWBR0052753.WTI"))
    changes = bwb.fetch_regulation("BWBR0052753", get=get)["changes"]
    # Stb. 2026/155 is een novelle: die voerde de wet niet in, maar wijzigde wel enkele artikelen.
    flags = {(c["publication"], c["change"], c.get("juncto", False)) for c in changes}
    assert flags == {
        ("stb-2026-155", "nieuwe-regeling", True),
        ("stb-2026-155", "nieuw", False),
        ("stb-2026-155", "wijziging", False),
        ("stb-2026-156", "nieuwe-regeling", False),
        ("stb-2026-156", "wijziging", False),
    }

    def details(remark=""):
        return (
            "<details><betreft>intrekking-regeling</betreft><ontstaansbron><bron>"
            '<bekendmaking urlidentifier="stb-2025-94"/></bron></ontstaansbron>'
            f"<opmerkingen><opmerking><al>{remark}</al></opmerking></opmerkingen></details>"
        )

    remark = "Regeling van\n rechtswege vervallen door het vervallen van de grondslag."
    body = details() + details(remark) + details("Artikel 7 bevat overgangsrecht.")
    body = f'<wetstechnische-informatie><datum waarde="2025-07-01">{body}</datum>'
    body += "</wetstechnische-informatie>"
    found = bwb.fetch_regulation("BWBR0008713", get=answers(body.encode()))["changes"]
    assert [c.get("lapsed", False) for c in found] == [False, True]


def test_bwb_grondslag_met_een_ongeldig_nummer_telt_niet():
    body = b"""<wetstechnische-informatie><grondslagen>
      <grondslag bwb-id="niet een nummer" zichtbaar-van="2026-01-01">Artikel 1</grondslag>
      </grondslagen></wetstechnische-informatie>"""
    assert bwb.fetch_regulation("BWBR0000001", get=answers(body))["grounds"]["laws"] == {}


def test_bwb_accepteert_verbeterblad():
    assert bwb.fetch_regulations("stb-2025-188-n1", get=answers(sru_page(0))) == []


@pytest.mark.parametrize("value", ['stb-2026-1" or x=="', "stcrt-2026-1", ""])
def test_bwb_weigert_onbekend_nummer(value):
    with pytest.raises(ValueError, match="geen Staatsbladnummer"):
        bwb.fetch_regulations(value)


def test_bwb_leest_elke_regeling_een_keer(fixture_bytes):
    files = []

    def get(url, params):
        if url == bwb.SEARCH_URL:
            return sru_page(1, "BWBR0052660")
        files.append(url)
        return fixture_bytes("bwb/BWBR0052660.WTI")

    result = bwb.fetch_all(["stb-2026-123", "stb-2026-999"], get=get)
    assert len(files) == 1
    assert result["regulations"]["stb-2026-999"] == ["BWBR0052660"]
    assert {d["publication"] for d in result["changes"]["BWBR0052660"]} == {"stb-2026-123"}
    assert result["titles"]["BWBR0052660"]["status"] == "redactioneel"
    assert result["grounds"]["BWBR0052660"]["laws"] == {"BWBR0001876": "Schepenwet"}


def test_bwb_bewaart_alleen_de_grondslag_van_nieuwe_regelingen(fixture_bytes):
    def get(url, params):
        if url == bwb.SEARCH_URL:
            return sru_page(1, "BWBR0052660")
        return fixture_bytes("bwb/BWBR0052660.WTI").replace(b"nieuwe-regeling", b"wijziging")

    result = bwb.fetch_all(["stb-2026-123"], get=get)
    assert result["changes"].keys() == {"BWBR0052660"}
    assert result["grounds"] == {}


def flaky(fixture_bytes, failing):
    """Een bron die de eerste `failing` aanvragen van bestanden niet beantwoordt."""
    left = [failing]

    def get(url, params):
        if url == bwb.SEARCH_URL:
            return sru_page(1, "BWBR0052660")
        if left[0]:
            left[0] -= 1
            raise SourceError("onbereikbaar")
        return fixture_bytes("bwb/BWBR0052660.WTI")

    return get


def test_bwb_probeert_mislukte_aanvragen_later_opnieuw(fixture_bytes):
    waits = []
    result = bwb.fetch_all(["stb-2026-123"], get=flaky(fixture_bytes, 2), sleep=waits.append)
    assert result["changes"]["BWBR0052660"]
    assert waits == list(bwb.PAUSES)


def test_bwb_blijvende_storing_geeft_de_fout(fixture_bytes):
    with pytest.raises(SourceError, match="onbereikbaar"):
        bwb.fetch_all(["stb-2026-123"], get=flaky(fixture_bytes, 99), sleep=lambda _: None)


def test_bwb_stopt_snel_als_alles_mislukt():
    asked = []

    def get(url, params):
        asked.append(url)
        time.sleep(0.002)  # Zoals een echte aanvraag: niet alles is al klaar bij de eerste fout.
        raise SourceError("onbereikbaar")

    with pytest.raises(SourceError):
        bwb.fetch_all([f"stb-2026-{n}" for n in range(1, 900)], get=get, sleep=lambda _: None)
    assert len(asked) < 450
