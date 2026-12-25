import pytest

from lexscope.connectors import handelingen
from lexscope.http import SourceError

SEARCH = "overheid/handelingen-zoeken.xml"
HAMMERED = "h-ek-20252026-27-3"  # Afgedaan als hamerstuk, met drie wetsvoorstellen.
ROLL_CALL = "h-ek-20252026-27-6"
OTHER_WORDS = "h-ek-20252026-18-6"
FOLDER = "https://repository.overheid.nl/frbr/officielepublicaties/h-ek/20252026"


def bill(number, *outcomes, suffix=None):
    letters = [{"Soort": "Brief Eerste Kamer", "Uitkomst": outcome} for outcome in outcomes]
    chamber = {"Nummer": number, "Toevoeging": suffix}
    return {"Id": f"zaak-{number}", "Kamerstukdossier": [chamber], "Document": letters}


class Source:
    """Antwoordt met de fixtures en onthoudt wat er is gevraagd."""

    def __init__(self, fixture_bytes, broken=()):
        self.read, self.broken, self.queries, self.files = fixture_bytes, broken, [], []

    def __call__(self, url, params=None, **limits):
        if params:
            self.queries.append(params["query"])
            return self.read(SEARCH)
        name = url.rpartition("/")[2]
        self.files.append(url)
        if name.removesuffix(".xml") in self.broken:
            raise SourceError("HTTP 503")
        return self.read(f"overheid/{name}")


@pytest.mark.parametrize(
    ("name", "number", "outcome"),
    [
        (ROLL_CALL, 36704, "verworpen"),
        ("h-ek-20252026-22-6", 35646, "verworpen"),
        ("h-ek-20252026-34-8", 36643, "aangenomen"),
        (HAMMERED, 36797, "aangenomen"),
        (HAMMERED, 36838, "aangenomen"),
        (OTHER_WORDS, 36671, None),
    ],
)
def test_leest_de_vaste_zin(fixture_bytes, name, number, outcome):
    assert handelingen.outcome(fixture_bytes(f"overheid/{name}.xml"), number) == outcome


@pytest.mark.parametrize(
    ("name", "number"),
    # De zoekdienst geeft ook stukken die een dossier alleen noemen. 36800 is geen 36800-VII.
    [(ROLL_CALL, 36703), (ROLL_CALL, 3670), (HAMMERED, 36800)],
)
def test_alleen_het_dossier_waarover_het_stuk_gaat(fixture_bytes, name, number):
    assert handelingen.outcome(fixture_bytes(f"overheid/{name}.xml"), number) is None


SENTENCE = (
    b"<al>Ik constateer dat dit wetsvoorstel met 31 stemmen voor en 44 stemmen tegen is "
    b"verworpen.</al>"
)


@pytest.mark.parametrize(
    ("old", "new"),
    [
        (SENTENCE, SENTENCE + SENTENCE),
        (SENTENCE, SENTENCE.replace(b"dit wetsvoorstel", b"deze motie")),
        (SENTENCE, SENTENCE.replace(b"<al>Ik", b"<al>De heer X (Y): Ik")),
        (b"</onderwerp>", b'<extref doc="dossier/36855"/></onderwerp>'),
    ],
    ids=["twee uitslagen", "motie", "in een betoog", "twee wetsvoorstellen, een uitslag"],
)
def test_bij_twijfel_geen_uitkomst(fixture_bytes, old, new):
    body = fixture_bytes(f"overheid/{ROLL_CALL}.xml")
    assert old in body
    assert handelingen.outcome(body.replace(old, new), 36704) is None


def test_vraagt_alleen_naar_voorstellen_zonder_leesbare_brief(fixture_bytes):
    bills = [
        bill(36704, None),
        bill(36838, None, suffix="(R2212)"),
        bill(36937, "aangenomen"),
        bill(36932, None, "aangenomen"),
        bill(36777),
    ]
    source = Source(fixture_bytes)
    handelingen.add_votes(bills, [], get=source)
    (query,) = source.queries
    assert [n for n in ("36704", "36838", "36937", "36932", "36777") if n in query] == [
        "36704",
        "36838",
    ]
    assert '"36838-(R2212)"' in query
    assert bills[0]["Handelingen"] == [
        {
            "Id": ROLL_CALL,
            "Datum": "2026-04-21",
            "Url": f"https://zoek.officielebekendmakingen.nl/{ROLL_CALL}.html",
            "Uitkomst": "verworpen",
        }
    ]
    assert [item["Uitkomst"] for item in bills[1]["Handelingen"]] == ["aangenomen"]
    assert not any("Handelingen" in item for item in bills[2:])


def test_haalt_elk_stuk_een_keer_op(fixture_bytes):
    source = Source(fixture_bytes)
    first = [bill(36704, None), bill(36671, None), bill(36784, None)]
    handelingen.add_votes(first, [], get=source)
    assert sorted(source.files) == [
        f"{FOLDER}/{name}/1/xml/{name}.xml" for name in (OTHER_WORDS, ROLL_CALL)
    ]
    assert [item["Uitkomst"] for item in first[1]["Handelingen"]] == [None]

    second = [bill(36704, None), bill(36671, None), bill(36784, None)]
    handelingen.add_votes(second, first, get=source)
    assert second == first
    assert len(source.files) == 2
    assert "36704" not in source.queries[1]  # Daarvan is de uitkomst al bekend.


def test_zonder_onleesbare_brief_geen_aanvraag(fixture_bytes):
    source = Source(fixture_bytes)
    handelingen.add_votes([bill(36937, "aangenomen")], [], get=source)
    assert source.queries == []


def test_begroting_zoekt_niet_in_de_handelingen(fixture_bytes):
    """Haar nummer is zonder toevoeging niet van één voorstel."""
    source = Source(fixture_bytes)
    budget = bill(36797, None, suffix="XV") | {"Soort": "Begroting"}
    handelingen.add_votes([budget], [], get=source)
    assert source.queries == []


def test_mislukt_stuk_houdt_de_rest_niet_tegen(fixture_bytes, capsys):
    bills = [bill(36704, None), bill(36671, None), bill(36797, None)]
    source = Source(fixture_bytes, broken=[OTHER_WORDS])
    handelingen.add_votes(bills, [], get=source)
    assert "Handelingen van de Eerste Kamer: HTTP 503" in capsys.readouterr().out
    # Zonder het veld probeert de volgende run het opnieuw.
    assert ["Handelingen" in item for item in bills] == [True, False, True]


def test_storing_bewaart_wat_al_bekend_was(capsys):
    def get(url, *args, **limits):
        raise SourceError("HTTP 503")

    known = bill(36671, None) | {"Handelingen": [{"Id": OTHER_WORDS, "Uitkomst": None}]}
    bills = [bill(36671, None)]
    handelingen.add_votes(bills, [known], get=get)
    assert bills == [known]
    assert "HTTP 503" in capsys.readouterr().out
