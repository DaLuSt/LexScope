"""De wekelijkse controles van de opgeslagen dataset en van links naar de bronnen."""

import io
import json
import urllib.error
import urllib.request
from datetime import timedelta
from urllib.robotparser import RobotFileParser

import pytest

from lexscope.monitor import dataset, links
from lexscope.store import files
from tests.test_update import START, run

HOST = "eur-lex.europa.eu"
ROBOTS = f"https://{HOST}/robots.txt"


@pytest.fixture
def stored(tmp_path, raw):
    run(tmp_path / "data", raw)
    return files.read(tmp_path / "data")


def test_dataset_in_orde(stored):
    assert dataset.check(stored, START + timedelta(days=3)) == []


def test_dataset_te_oud(stored):
    assert dataset.check(stored, START + timedelta(days=3, hours=1)) == [
        "de dataset is van 2026-12-24, ouder dan 3 dagen"
    ]


def test_dataset_ongeldig(stored):
    stored.records["nl-stb-2026-1"]["url"] = "javascript:alert(1)"
    (problem,) = dataset.check(stored, START)
    assert problem.startswith("nl-stb-2026-1: $.url")


def test_dataset_ontbreekt():
    assert dataset.check(files.Dataset(), START) == ["er is nog geen dataset opgeslagen"]


def test_dataset_opdracht(tmp_path, monkeypatch, capsys):
    path = tmp_path / "signalen/dataset.json"
    arguments = ["dataset", "--data", str(tmp_path / "leeg"), "--signals", str(path)]
    monkeypatch.setattr("sys.argv", arguments)
    assert dataset.main() == 3
    (signal,) = json.loads(path.read_text())
    assert (signal["source"], signal["kind"], signal["active"]) == ("dossiers", "dataset", True)
    assert capsys.readouterr().out == "er is nog geen dataset opgeslagen\n"


class Website:
    """Geeft per adres een status, of 200 als het adres niet genoemd is."""

    def __init__(self, statuses=(), robots=""):
        self.statuses, self.robots = dict(statuses), robots
        self.asked, self.pauses = [], []

    def __call__(self, request, timeout):
        url = request.full_url
        self.asked.append(url)
        status = self.statuses.get(url, 200)
        if isinstance(status, Exception):
            raise status
        if status >= 300:
            raise urllib.error.HTTPError(url, status, "", {}, io.BytesIO())
        response = io.BytesIO(self.robots.encode() if url == ROBOTS else b"pagina")
        response.status = status
        return response

    def check(self, amount=3, **options):
        urls = {f"eu-{n}": address(n) for n in range(amount)}
        return links.check_host(HOST, urls, open_url=self, sleep=self.pauses.append, **options)


def address(number):
    return f"https://{HOST}/{number}"


def test_alle_links_goed():
    website = Website()
    result = website.check()
    assert result.signal() == links.Signal("eu-cellar", "links", False)
    assert website.asked == [ROBOTS, address(0), address(1), address(2)]
    assert website.pauses == [1, 1, 1]


def test_dode_links():
    website = Website({address(0): 404, address(1): 410, address(2): 500})
    signal = website.check().signal()
    assert signal.active
    assert signal.message.splitlines() == [
        f"eu-0: {address(0)} (HTTP 404)",
        f"eu-1: {address(1)} (HTTP 410)",
    ]


@pytest.mark.parametrize("answer", [202, 302, 403, 503, TimeoutError()])
def test_ander_antwoord_is_niet_vast_te_stellen(answer):
    result = Website({address(1): answer}).check()
    assert (result.good, result.dead) == (2, [])
    # De ronde is wel afgemaakt, zonder dode links.
    assert result.signal() == links.Signal("eu-cellar", "links", False)
    assert Website({address(n): answer for n in range(3)}).check().signal() is None


def test_elke_week_een_ander_begin():
    urls = {str(n): address(n) for n in range(100)}
    starts = [next(iter(links.rotate(urls, week))) for week in range(1, 54)]
    assert len(set(starts)) == 53
    assert (starts[0], starts[-1]) == ("1", "98")
    assert all(links.rotate(urls, week) == urls for week in range(1, 54))


def test_stopt_na_vijf_onbruikbare_antwoorden_op_rij():
    website = Website({address(n): 202 for n in range(20) if n != 3})
    result = website.check(20)
    assert result.signal() is None
    assert website.asked[-1] == address(8)
    assert "5 onbruikbare antwoorden" in result.note


def test_robots_wordt_gevolgd():
    robots = "User-agent: *\nCrawl-delay: 10\nDisallow: /*1$"
    website = Website(robots=robots)
    assert website.check().signal() == links.Signal("eu-cellar", "links", False)
    assert website.asked == [ROBOTS, address(0), address(2)]
    assert website.pauses == [10, 10]


def test_robots_niet_op_te_halen():
    website = Website({ROBOTS: 503})
    assert website.check().signal() is None
    assert website.asked == [ROBOTS]
    assert Website({ROBOTS: 404}).check().signal() is not None


def test_stopt_als_het_te_lang_duurt():
    times = iter([0, 1, links.MAX_SECONDS + 1])
    website = Website()
    assert website.check(clock=lambda: next(times)).signal() is None
    assert website.asked == [ROBOTS, address(0)]


@pytest.mark.parametrize(
    ("target", "follows"),
    [
        (f"https://{HOST}/nieuw", True),
        (f"https://{HOST}/geheim", False),
        (f"http://{HOST}/nieuw", False),
        ("https://example.com/", False),
    ],
)
def test_doorverwijzing_blijft_binnen_de_website(target, follows):
    robots = RobotFileParser()
    robots.parse(["User-agent: *", "Disallow: /geheim"])
    request = urllib.request.Request(address(1))
    found = links._Redirects(robots).redirect_request(request, None, 302, "", {}, target)
    assert (found is not None) == follows


def test_links_opdracht(tmp_path, stored, monkeypatch, capsys):
    def check_host(host, urls):
        dead = [f"{key}: dood" for key in urls] if host == HOST else []
        return links.Result(host, len(urls), good=len(urls) - len(dead), dead=dead)

    monkeypatch.setattr(links, "check_host", check_host)
    path = tmp_path / "links.json"
    monkeypatch.setattr(
        "sys.argv", ["links", "--data", str(tmp_path / "data"), "--signals", str(path)]
    )
    assert links.main() == 3
    found = {signal["source"]: signal["active"] for signal in json.loads(path.read_text())}
    assert found == {"tweede-kamer": False, "officiele-publicaties": False, "eu-cellar": True}
    assert f"{HOST}: 2 van 2 vastgesteld, 2 dood" in capsys.readouterr().out
