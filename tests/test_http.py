import io
import urllib.error

import pytest

from lexscope.http import SourceError, _CheckedRedirects, fetch

URL = "https://publications.europa.eu/webapi/rdf/sparql"


class FakeServer:
    """Geeft per aanvraag het volgende antwoord: bytes, of een fout."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.urls = []

    def __call__(self, request, timeout):
        self.urls.append(request.full_url)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return io.BytesIO(answer)


def http_error(code):
    return urllib.error.HTTPError(URL, code, "", {}, None)


def test_parameters_worden_veilig_gecodeerd():
    server = FakeServer(b"ok")
    assert fetch(URL, {"query": "a b&c"}, open_url=server) == b"ok"
    assert server.urls == [f"{URL}?query=a+b%26c"]


@pytest.mark.parametrize("fault", [http_error(503), TimeoutError("traag"), ConnectionResetError()])
def test_tijdelijke_fout_wordt_opnieuw_geprobeerd(fault):
    waits = []
    assert fetch(URL, open_url=FakeServer(fault, b"ok"), sleep=waits.append) == b"ok"
    assert waits == [2]


def test_blijvende_fout_wordt_niet_herhaald():
    server = FakeServer(http_error(404), b"ok")
    with pytest.raises(SourceError, match="HTTP 404"):
        fetch(URL, open_url=server)
    assert len(server.urls) == 1


def test_aanhoudende_storing_geeft_laatste_fout():
    server = FakeServer(*[http_error(503)] * 3)
    with pytest.raises(SourceError, match="HTTP 503"):
        fetch(URL, open_url=server, sleep=lambda _: None)


def test_te_groot_antwoord_wordt_geweigerd():
    with pytest.raises(SourceError, match="groter dan 3"):
        fetch(URL, open_url=FakeServer(b"1234"), max_bytes=3)


@pytest.mark.parametrize(
    "url",
    [
        "http://publications.europa.eu/",
        "https://example.org/",
        "file:///etc/passwd",
        "https://publications.europa.eu@example.org/",
    ],
)
def test_onbekend_adres_wordt_geweigerd(url):
    server = FakeServer(b"ok")
    with pytest.raises(SourceError, match="niet toegestaan"):
        fetch(url, open_url=server)
    assert server.urls == []


def test_doorverwijzing_naar_onbekend_adres_wordt_geweigerd():
    with pytest.raises(SourceError, match="niet toegestaan"):
        _CheckedRedirects().redirect_request(None, None, 302, "", {}, "https://example.org/")
