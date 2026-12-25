import io
import socket
import threading
import urllib.error
import urllib.request

import pytest
import urllib3

from lexscope.http import SourceError, _Connections, fetch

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
        response = io.BytesIO(answer)
        response.headers = {}
        return response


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


class LocalServer:
    """Een echte server op deze computer. Elke verbinding krijgt de volgende reeks antwoorden."""

    def __init__(self, *connections):
        self.server = socket.create_server(("127.0.0.1", 0))
        self.address = f"http://127.0.0.1:{self.server.getsockname()[1]}/"
        self.thread = threading.Thread(target=self.serve, args=(connections,))
        self.thread.start()
        self.open = _Connections(urllib3.PoolManager())

    def serve(self, connections):
        for answers in connections:
            connection, _ = self.server.accept()
            for answer in answers:
                connection.recv(4096)
                connection.sendall(b"HTTP/1.1 " + answer)
            connection.close()

    def fetch(self, **options):
        def open_url(_, timeout):
            return self.open(urllib.request.Request(self.address), timeout)

        return fetch(URL, open_url=open_url, timeout=5, **options)

    def close(self):
        self.thread.join(5)
        self.server.close()


OK = b"200 OK\r\nContent-Length: 8\r\n\r\nhelemaal"


def test_afgebroken_antwoord_wordt_opnieuw_geprobeerd():
    server = LocalServer([b"200 OK\r\nContent-Length: 8\r\n\r\nhalf"], [OK])
    waits = []
    assert server.fetch(sleep=waits.append) == b"helemaal"
    assert waits == [2]
    server.close()


def test_verbinding_wordt_hergebruikt():
    server = LocalServer([OK, OK, OK])
    assert [server.fetch() for _ in range(3)] == [b"helemaal"] * 3
    server.close()


def test_doorverwijzing_naar_onbekend_adres_wordt_geweigerd():
    redirect = b"302 Found\r\nLocation: https://example.org/\r\nContent-Length: 0\r\n\r\n"
    server = LocalServer([redirect])
    with pytest.raises(SourceError, match="niet toegestaan"):
        server.fetch()
    server.close()


def test_code_202_zonder_gegevens_wordt_opnieuw_geprobeerd():
    """Zo'n antwoord lijkt geslaagd, maar is leeg."""
    server = LocalServer([b"202 Accepted\r\nContent-Length: 0\r\n\r\n"], [OK])
    assert server.fetch(sleep=lambda _: None) == b"helemaal"
    server.close()


def test_onbereikbare_server_geeft_een_leesbare_fout():
    server = LocalServer()
    server.close()
    with pytest.raises(SourceError, match="Connection refused"):
        server.fetch(attempts=1)
