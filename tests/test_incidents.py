"""Storingsissues, tegen een nagebootste GitHub-API."""

import io
import json
import re
import urllib.error

import pytest

from lexscope.monitor import incidents
from lexscope.monitor.signals import Signal, write
from lexscope.normalize import EU_RULES, VOORHANG
from lexscope.update import SOURCES

RUN = "https://github.com/DaLuSt/LexScope/actions/runs/1"
DOWN = Signal("bwb", "storing", True, "HTTP 503")
UP = Signal("bwb", "storing", False)


class GitHub:
    """Zoals GitHub: de nieuwste issues eerst, honderd per pagina. `broken` geeft een storing."""

    def __init__(self):
        self.issues, self.comments, self.labels, self.calls = [], [], set(), []
        self.broken = lambda method, path: False

    def add(self, login=incidents.BOT, labels=(incidents.LABEL,), **data):
        issue = {"number": len(self.issues) + 1, "state": "open", "body": None, **data}
        self.issues.append(issue | {"user": {"login": login}, "labels": list(labels)})

    def __call__(self, method, path, data=None):
        self.calls.append((method, path))
        if self.broken(method, path):
            raise urllib.error.HTTPError(path, 502, "", {}, io.BytesIO())
        if method == "GET":
            query = "/issues?state=open&labels=storing&per_page=100&page="
            assert path.startswith(query)
            page = int(path.removeprefix(query))
            found = [i for i in self.issues if i["state"] == "open" and "storing" in i["labels"]]
            return found[::-1][(page - 1) * 100 : page * 100]
        if path == "/labels":
            if data["name"] in self.labels:
                raise urllib.error.HTTPError(path, 422, "", {}, io.BytesIO())
            self.labels.add(data["name"])
        elif path == "/issues":
            self.add(**data)
        elif match := re.fullmatch(r"/issues/(\d+)/comments", path):
            self.comments.append((int(match[1]), data["body"]))
        else:
            self.issues[int(path.removeprefix("/issues/")) - 1].update(data)
        return {}


@pytest.fixture
def github():
    return GitHub()


def test_openen_bijwerken_en_sluiten(github):
    incidents.sync([DOWN], RUN, github)
    (issue,) = github.issues
    assert issue["title"] == "Storing bij bron: Basiswettenbestand"
    assert issue["labels"] == ["storing"]
    assert issue["body"].startswith("<!-- lexscope: bwb/storing -->\n")

    incidents.sync([Signal("bwb", "storing", True, "HTTP 500")], RUN, github)
    (issue,) = github.issues
    assert "HTTP 500" in issue["body"] and "HTTP 503" not in issue["body"]
    assert github.comments == []

    for _ in range(2):  # De tweede keer is er niets meer te sluiten.
        incidents.sync([UP], RUN, github)
        assert issue["state"] == "closed"
        assert [number for number, _ in github.comments] == [1]

    incidents.sync([DOWN], RUN, github)
    assert [i["state"] for i in github.issues] == ["closed", "open"]


def test_elk_probleem_een_eigen_issue(github):
    signals = [Signal(source, kind, True) for source, kind in incidents.TITLES]
    for _ in range(2):
        incidents.sync(signals, RUN, github)
    assert len(github.issues) == len({i["title"] for i in github.issues}) == len(signals)


def test_zonder_signaal_verandert_er_niets(github):
    incidents.sync([DOWN], RUN, github)
    incidents.sync([Signal("eu-cellar", "storing", False)], RUN, github)
    assert github.issues[0]["state"] == "open"
    assert github.calls[-1][0] == "GET"


@pytest.mark.parametrize(
    "fake",
    [
        {"login": "iemand"},
        {"labels": ["bug"]},
        {"body": "Tekst\n<!-- lexscope: bwb/storing -->"},
        {"body": None},
    ],
)
def test_vervalst_issue_telt_niet_mee(github, fake):
    github.add(**{"body": "<!-- lexscope: bwb/storing -->\n", "title": "nep"} | fake)
    before = dict(github.issues[0])
    incidents.sync([DOWN], RUN, github)
    incidents.sync([UP], RUN, github)
    assert github.issues[0] == before
    assert [i["state"] for i in github.issues] == ["open", "closed"]


def test_vijandige_foutmelding_blijft_platte_tekst(github):
    message = "a\r\n```\n@iedereen <!-- lexscope: eu-cellar/storing -->\x1b\u202e" + "x" * 5000
    incidents.sync([Signal("bwb", "storing", True, message)], RUN, github)
    body = github.issues[0]["body"]
    before, text, after = body.split("```")
    assert text.startswith("text\na\n'''\n@iedereen")
    assert "@" not in before + after
    assert "\x1b" not in body and "\u202e" not in body and "\r" not in body
    assert len(body) < incidents.MAX_MESSAGE + 500
    incidents.sync([Signal("eu-cellar", "storing", False)], RUN, github)
    assert github.issues[0]["state"] == "open"


def test_fout_bij_een_signaal_houdt_andere_niet_tegen(github, capsys):
    incidents.sync([DOWN], RUN, github)
    github.broken = lambda method, path: path == "/issues/1"
    other = Signal("eu-cellar", "storing", True)
    assert not incidents.sync([Signal("iets", "anders", True), DOWN, other], RUN, github)
    assert [i["title"] for i in github.issues][1:] == [incidents.TITLES["eu-cellar", "storing"]]
    errors = capsys.readouterr().err
    assert "iets/anders: KeyError" in errors and "bwb/storing: HTTPError" in errors


def test_ook_na_honderd_andere_issues_geen_dubbele(github):
    incidents.sync([DOWN], RUN, github)
    for _ in range(100):
        github.add(login="iemand")
    incidents.sync([DOWN], RUN, github)
    assert len(github.issues) == 101
    incidents.sync([UP], RUN, github)
    assert github.issues[0]["state"] == "closed"


def test_overtollige_issues_gaan_dicht(github):
    incidents.sync([DOWN], RUN, github)
    for state, signal in (("open", DOWN), ("closed", UP)):
        github.add(title="dubbel", body=github.issues[0]["body"])
        incidents.sync([signal], RUN, github)
        assert github.issues[0]["state"] == state
        assert {i["state"] for i in github.issues[1:]} == {"closed"}


def test_hooguit_een_reactie_als_sluiten_mislukt(github):
    incidents.sync([DOWN], RUN, github)
    github.broken = lambda method, path: method == "PATCH"
    for _ in range(3):
        assert not incidents.sync([UP], RUN, github)
    github.broken = lambda method, path: False
    assert incidents.sync([UP], RUN, github)
    assert len(github.comments) == 1


def test_elke_bron_heeft_een_titel():
    assert list(incidents.SOURCES) == [*SOURCES, VOORHANG, EU_RULES]


@pytest.fixture
def run(monkeypatch, github):
    def start(*arguments, result="success"):
        base = ["incidents", "--workflow", "dagelijks", "--result", result, "--run-url", RUN]
        monkeypatch.setattr("sys.argv", [*base, *map(str, arguments)])
        monkeypatch.setattr(incidents, "_api", github)
        return incidents.main()

    return start


def test_mislukte_en_herstelde_workflow(tmp_path, run, github):
    run("--signals", tmp_path / "ontbreekt.json", result="failure")
    assert github.issues[0]["title"] == "Dagelijkse workflow mislukt"
    path = tmp_path / "signalen.json"
    write(path, [DOWN])
    run("--signals", path)
    assert [i["state"] for i in github.issues] == ["closed", "open"]


def test_ontbrekend_signaalbestand_is_een_fout_als_alles_slaagde(tmp_path, run, github):
    with pytest.raises(FileNotFoundError):
        run("--signals", tmp_path / "ontbreekt.json")
    assert github.calls == []


def test_afsluitcode_na_een_mislukt_signaal(run, github):
    assert run() == 0
    github.broken = lambda method, path: path == "/issues"
    assert run(result="failure") == 1


def test_zonder_label_geen_issue(github):
    """Een issue zonder label wordt later niet herkend en komt dan elke dag opnieuw."""
    github.broken = lambda method, path: path == "/labels"
    assert not incidents.sync([DOWN], RUN, github)
    assert github.issues == []


def test_proefdraaien_verandert_niets(run, github, capsys):
    run("--dry-run", result="failure")
    assert github.calls == [("GET", "/issues?state=open&labels=storing&per_page=100&page=1")]
    assert "POST /issues {" in capsys.readouterr().out


def test_aanvraag_aan_github(monkeypatch):
    seen = []

    def urlopen(request, timeout):
        seen.append(request)
        return io.BytesIO(b"[]")

    monkeypatch.setenv("GITHUB_TOKEN", "geheim")
    monkeypatch.setenv("GITHUB_REPOSITORY", "DaLuSt/LexScope")
    monkeypatch.setattr(incidents.urllib.request, "urlopen", urlopen)
    assert incidents._api("PATCH", "/issues/1", {"state": "closed"}) == []
    (request,) = seen
    assert request.full_url == "https://api.github.com/repos/DaLuSt/LexScope/issues/1"
    assert (request.method, json.loads(request.data)) == ("PATCH", {"state": "closed"})
    assert request.get_header("Authorization") == "Bearer geheim"
