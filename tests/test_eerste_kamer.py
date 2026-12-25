import re
import zlib

import pytest

from lexscope.connectors import eerste_kamer
from lexscope.http import SourceError

ADOPTED = "tweedekamer/brief-36937-aangenomen.pdf"
REJECTED = "tweedekamer/brief-35646-verworpen.pdf"
IMAGE = "tweedekamer/brief-36704-alleen-beeld.pdf"


def rewrite(pdf, change):
    """Pas de uitgepakte onderdelen van een brief aan."""

    def replace(match):
        return match[1] + zlib.compress(change(zlib.decompress(match[2]))) + b"\nendstream"

    return re.sub(rb"(stream\n)(.*?)\nendstream", replace, pdf, flags=re.DOTALL)


def bill(number, *letters, kind="Brief Eerste Kamer"):
    documents = [{"Id": letter, "Soort": kind} for letter in letters]
    return {"Id": f"zaak-{number}", "Kamerstukdossier": [{"Nummer": number}], "Document": documents}


@pytest.mark.parametrize(
    ("name", "number", "outcome"),
    [(ADOPTED, 36937, "aangenomen"), (REJECTED, 35646, "verworpen"), (IMAGE, 36704, None)],
)
def test_leest_echte_brief(fixture_bytes, name, number, outcome):
    assert eerste_kamer.outcome(fixture_bytes(name), number) == outcome


def test_brief_over_een_ander_dossier_telt_niet(fixture_bytes):
    assert eerste_kamer.outcome(fixture_bytes(ADOPTED), 36938) is None


def test_begroting_vraagt_ook_de_juiste_toevoeging(fixture_bytes):
    """Een hele reeks begrotingen deelt één nummer, dus dat is niet genoeg."""

    def letter(suffix):
        found = bill(36937, "a") | {"Soort": "Begroting"}
        found["Kamerstukdossier"][0]["Toevoeging"] = suffix
        eerste_kamer.add_outcomes([found], [], get=lambda url, **limits: body)
        return found["Document"][0]["Uitkomst"]

    text = eerste_kamer._text(fixture_bytes(ADOPTED))
    body = text.replace("betreffende 36 937 ", "betreffende 36 937 XV ").encode()
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(eerste_kamer, "_text", bytes.decode)
        assert [letter(suffix) for suffix in ("XV", "XVI", "V", "X")] == [
            *("aangenomen", None, None, None)
        ]


@pytest.mark.parametrize(
    "change",
    [
        lambda part: part + b"<0003><0003><0041>" if b"begincmap" in part else part,
        lambda part: part + part if b"Tj" in part else part,
        # Een onleesbaar woord vóór "aangenomen".
        lambda part: part.replace(b"004400440051004A", b">Tj (niet)Tj <004400440051004A"),
        lambda part: part + b" " * eerste_kamer.MAX_PART,
        lambda part: b"",
    ],
    ids=["tekenlijsten spreken elkaar tegen", "twee brieven", "andere codering", "groot", "leeg"],
)
def test_afwijkende_brief_heeft_geen_uitkomst(fixture_bytes, change):
    assert eerste_kamer.outcome(rewrite(fixture_bytes(ADOPTED), change), 36937) is None


@pytest.mark.parametrize("body", [b"", b"<html>", b"/FlateDecode>>stream\nkapot"])
def test_iets_anders_dan_een_brief_heeft_geen_uitkomst(body):
    assert eerste_kamer.outcome(body, 36937) is None


def test_haalt_elke_brief_een_keer_op(fixture_bytes):
    requests = []

    def get(url, **limits):
        requests.append(url)
        assert limits["max_bytes"] <= 2_000_000
        return fixture_bytes(ADOPTED if "a" in url[-14:] else IMAGE)

    first = [bill(36937, "a"), bill(36704, "b"), bill(1, "c", kind="Voorstel van wet")]
    eerste_kamer.add_outcomes(first, [], get=get)
    assert requests == [f"{eerste_kamer.URL}({letter})/resource" for letter in "ab"]
    assert [b["Document"][0].get("Uitkomst", "-") for b in first] == ["aangenomen", None, "-"]

    second = [bill(36937, "a"), bill(36704, "b")]
    eerste_kamer.add_outcomes(second, first, get=get)
    assert len(requests) == 2
    assert second == first[:2]


def test_mislukte_brief_houdt_de_bron_niet_tegen(fixture_bytes, capsys):
    def get(url, **limits):
        if "(x)" in url:
            raise SourceError("HTTP 500")
        return fixture_bytes(ADOPTED)

    bills = [bill(36937, "x", "a")]
    eerste_kamer.add_outcomes(bills, [], get=get)
    broken, good = bills[0]["Document"]
    assert "Uitkomst" not in broken  # De volgende run probeert het opnieuw.
    assert good["Uitkomst"] == "aangenomen"
    assert "brief x: HTTP 500" in capsys.readouterr().out


def test_stopt_na_enkele_mislukkingen_op_rij():
    requests = []

    def get(url, **limits):
        requests.append(url)
        raise SourceError("tijd verstreken")

    eerste_kamer.add_outcomes([bill(36937, *"abcdefgh")], [], get=get)
    assert len(requests) == eerste_kamer.MAX_FAILURES


def test_losse_mislukkingen_stoppen_niet(fixture_bytes):
    def get(url, **limits):
        if "(x" in url:
            raise SourceError("HTTP 404")
        return fixture_bytes(ADOPTED)

    bills = [bill(36937, "x1", "a", "x2", "b", "x3", "c")]
    eerste_kamer.add_outcomes(bills, [], get=get)
    assert [d["Id"] for d in bills[0]["Document"] if "Uitkomst" in d] == ["a", "b", "c"]
