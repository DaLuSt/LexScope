from pathlib import Path

import pytest

from lexscope.http import SourceError
from lexscope.monitor import reachability as r

FIXTURES = Path(__file__).parent / "fixtures"
DIAGNOSTIC = (
    b'<r xmlns:d="urn:d"><identifier>stb-2026-1</identifier>'
    b"<d:diagnostic><d:message>SEARCH-IGNOREDQTEXT</d:message></d:diagnostic></r>"
)


@pytest.mark.parametrize(
    ("check", "path"),
    [
        (r.check_tweede_kamer, "tweedekamer/zaak-36932-aangenomen.json"),
        (r.check_staatsblad, "overheid/staatsblad-wet-amvb.xml"),
        (r.check_bwb, "bwb/sru-stb-2026-27.xml"),
    ],
)
def test_echt_bronantwoord_voldoet(check, path):
    check((FIXTURES / path).read_bytes())


def test_cellar_antwoord_voldoet():
    r.check_cellar(b'"celex"\n"32024R1689"\n')


@pytest.mark.parametrize(
    ("check", "body", "message"),
    [
        (r.check_tweede_kamer, b"<html>", "geen OData"),
        (r.check_tweede_kamer, b'{"value": []}', "geen zaken"),
        (r.check_tweede_kamer, b'{"value": [{"Id": "1", "GestartOp": "x"}]}', "ontbreken.*Datum"),
        (r.check_staatsblad, DIAGNOSTIC, "SEARCH-IGNOREDQTEXT"),
        (r.check_staatsblad, b"<r/>", "identificatie ontbreekt"),
        (r.check_staatsblad, b"<r>", "ongeldige XML"),
        (r.check_bwb, b'<!DOCTYPE r [<!ENTITY a "b">]><r/>', "DTD"),
        (r.check_cellar, b'"celex"\n', "CELEX"),
        (r.check_cellar, b"<html>", "CELEX"),
    ],
)
def test_afwijkend_antwoord_wordt_afgekeurd(check, body, message):
    with pytest.raises(SourceError, match=message):
        check(body)


def test_foutantwoord_tweede_kamer_wordt_afgekeurd():
    with pytest.raises(SourceError, match="geen OData"):
        r.check_tweede_kamer((FIXTURES / "tweedekamer/fout-top-limiet.json").read_bytes())


def test_storing_bij_een_bron_blokkeert_andere_niet(monkeypatch, capsys):
    def probe(source):
        return r.Result(source, "HTTP 503" if source.id == "bwb" else None, 0.1)

    monkeypatch.setattr(r, "probe", probe)
    assert r.main() == 1
    output = capsys.readouterr().out
    assert output.count("in orde") == 3
    assert "Basiswettenbestand (SRU): HTTP 503" in output


def test_probe_legt_fout_vast():
    def get(url, params):
        raise SourceError("HTTP 503")

    assert r.probe(r.SOURCES[0], get).error == "HTTP 503"
