import io
import json
import re
from datetime import date
from itertools import count

import pytest

from lexscope.connectors import cellar
from lexscope.http import SourceError

SINCE = date(2024, 12, 24)
CDM = "http://publications.europa.eu/ontology/cdm#"
OLD, NEW = "32026R0001", "32026L0002"
KIND = "{%s|http://publications.europa.eu/resource/authority/fd_335/%s}"


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(cellar, "PAUSES", (0, 0, 0))


def csv_of(header, *rows):
    return "\n".join(",".join(f'"{v}"' for v in row) for row in (header, *rows)).encode()


class FakeCellar:
    """Twee servers om en om; de tweede kent `NEW` nog niet."""

    def __init__(self, stale=(False, True), without_details=(), changed=None):
        self.stale = stale
        self.changed = changed or {}  # Per nummer andere kenmerken; None laat er een weg.
        self.without_details = without_details
        self.turn = count()

    def __call__(self, url, params):
        query = params["query"]
        known = {OLD} if self.stale[next(self.turn) % len(self.stale)] else {OLD, NEW}
        facts = {
            c: {"type": "REG", "published": "2026-01-03"} | self.changed.get(c, {}) for c in known
        }
        # De selectie van handelingen, of die uit een lijst met nummers.
        if "VALUES ?celex" not in query or "act_date_publication ?day" in query:
            asked = set(re.findall(r'"(3\d{4}[RL]\d{4})"', query)) or known
            chosen = [
                c for c in asked & known if facts[c]["type"] == "REG" and facts[c]["published"]
            ]
            return csv_of(["celex"], *[[c] for c in chosen])
        asked = set(re.findall(r'"(3\d{4}[RL]\d{4})"', query))
        ids = sorted((asked & known) - set(self.without_details))
        if "?name ?value" in query:
            rows = [[c, f"{CDM}work_date_document", "2026-01-02"] for c in ids]
            for c in ids:
                rows.append(
                    [c, f"{CDM}work_has_resource-type", f"{cellar.TYPE}/{facts[c]['type']}"]
                )
                if facts[c]["published"]:
                    name = f"{CDM}official-journal-act_date_publication"
                    rows.append([c, name, facts[c]["published"]])
            return csv_of(["celex", "name", "value"], *rows)
        if "?title" in query:
            language = f"{cellar.AUTHORITY}/language/NLD"
            return csv_of(["celex", "language", "title"], *[[c, language, f"T {c}"] for c in ids])
        if "?relation" in query:
            adopts, amends = f"{CDM}{cellar.ADOPTS}", f"{CDM}{cellar.AMENDS}"
            rows = [[c, adopts, "52025PC0001"] for c in ids]
            rows += [[c, amends, "32020R0001"] for c in ids]
            return csv_of(["celex", "relation", "other"], *rows)
        dates = [("2026-02-01", "EV"), ("2027-01-01", "MA"), ("2028-01-01", "XX")]
        rows = [[c, day, KIND % (code, code)] for c in ids for day, code in dates]
        return csv_of(["celex", "date", "kind"], *rows)


@pytest.fixture(autouse=True)
def one_worker(monkeypatch):
    monkeypatch.setattr(cellar, "WORKERS", 1)  # Vaste volgorde van de nagebootste servers.


def replay(answers, kind, celex):
    """Speel vastgelegde antwoorden af, herkend aan de gevraagde kolommen."""

    def get(url, params):
        query = params["query"]
        if "VALUES ?celex" not in query:
            return csv_of(["celex"], [celex])
        columns = re.search(r"SELECT DISTINCT (.*?) WHERE", query)[1]
        if columns == "?celex ?w":
            return csv_of(["celex", "w"], [celex, f"http://bron/{celex}"])
        dossier = " dossier" if "?dossier . ?dossier" in query else ""
        return "\n".join(answers[f"{kind} {columns}{dossier}"]).encode()

    return get


def test_leest_echte_richtlijn(fixture_bytes):
    answers = json.loads(fixture_bytes("eu/koppeling.json"))
    act = cellar.fetch_acts(SINCE, runs=1, get=replay(answers, "act", "32024L3237"))["32024L3237"]
    assert act["type"] == ["DIR"]
    assert act["published"] == ["2024-12-30"]
    assert act["in_force"] == ["2025-01-19"]
    assert act["transposition_deadlines"] == ["2027-07-20"]
    assert act["adopts"] == ["52023PC0126"]
    assert act["amends"] == ["32015L0413"]
    assert act["titles"]["NLD"].startswith("Richtlijn (EU) 2024/3237")


def amending(*numbers):
    return {OLD: {"amends": list(numbers)}}


def test_leest_echte_titel_van_gewijzigde_handeling(fixture_bytes):
    get = replay(json.loads(fixture_bytes("eu/koppeling.json")), "amended", "")
    titles = cellar.fetch_amended_titles(amending("32015L0413"), {}, runs=1, get=get)
    assert list(titles) == ["32015L0413"]
    assert titles["32015L0413"].startswith("Richtlijn (EU) 2015/413 van het Europees Parlement")


def test_bekende_titels_worden_niet_opnieuw_gevraagd():
    def get(url, params):
        raise AssertionError("onnodige vraag")

    known = {"32020R0001": "Verordening", "32019R0001": "Niet meer nodig"}
    titles = cellar.fetch_amended_titles(amending("32020R0001"), known, runs=1, get=get)
    assert titles == {"32020R0001": "Verordening"}


def test_ontbrekende_titel_is_geen_fout(capsys):
    """Zonder Nederlandse titel, en ook als de vraag mislukt, gaan de handelingen gewoon door."""
    acts, known = amending("32020R0001", "32020R0002"), {"32020R0001": "Verordening"}
    english = ["32020R0002", f"{cellar.AUTHORITY}/language/ENG", "Regulation"]
    for body in (csv_of(["celex", "language", "title"], english), b""):
        titles = cellar.fetch_amended_titles(acts, known, runs=1, get=lambda url, params, b=body: b)
        assert titles == known
    assert "titels van gewijzigde handelingen" in capsys.readouterr().out


TITLE = ["celex", "language", "title"]
LABEL = ["code", "label"]


def english(acts=None, codes=(), previous=None, *, get):
    return cellar.fetch_english(acts or {}, codes, previous or {}, get=get)


def in_english(celex):
    return [celex, f"{cellar.AUTHORITY}/language/ENG", f"Regulation {celex}"]


def test_leest_echte_engelse_titel_en_namen(fixture_bytes):
    answers = {
        "?title": "\n".join(
            json.loads(fixture_bytes("eu/koppeling.json"))["amended ?celex ?language ?title"]
        ).encode(),
        "?label": fixture_bytes("eu/engelse-namen.csv"),
    }

    def get(url, params, **options):
        query = params["query"]
        assert "?title" in query or "<http://eurovoc.europa.eu/4658>" in query
        return answers["?title" if "?title" in query else "?label"]

    codes = ["corporate-body/EP", "event/PUB_OJ", "eurovoc/4658"]
    found = english(amending("32015L0413"), codes, get=get)
    assert found["amended_en"]["32015L0413"].startswith("Directive (EU) 2015/413 of the European")
    assert found["labels_en"] == {
        "corporate-body/EP": "European Parliament",
        "event/PUB_OJ": "Publication in the Official Journal",
        "eurovoc/4658": "commercial vehicle",
    }


def test_bekend_engels_wordt_niet_opnieuw_gevraagd():
    def get(url, params, **options):
        raise AssertionError("onnodige vraag")

    previous = {
        "amended_en": {"32020R0001": "Regulation", "32019R0001": "Niet meer nodig"},
        "labels_en": {"event/A": "Event", "event/B": "Niet meer nodig"},
    }
    assert english(amending("32020R0001"), ["event/A"], previous, get=get) == {
        "amended_en": {"32020R0001": "Regulation"},
        "labels_en": {"event/A": "Event"},
    }


def test_half_engels_antwoord_wordt_de_volgende_keer_aangevuld():
    """Wat al bewaard is, blijft. Alleen wat ontbreekt, wordt opnieuw gevraagd."""
    acts = amending("32020R0001", "32020R0002", "32020R0003")
    asked = []

    def get(url, params, **options):
        asked.append(re.findall(r'"(3\d{4}R\d{4})"', params["query"]))
        return csv_of(TITLE, in_english(asked[-1][0]))

    found = english(acts, previous={"amended_en": {"32020R0001": "Bewaard"}}, get=get)
    assert found["amended_en"] == {"32020R0001": "Bewaard", "32020R0002": "Regulation 32020R0002"}
    found = english(acts, previous=found, get=get)
    assert asked == [["32020R0002", "32020R0003"], ["32020R0003"]]
    assert len(found["amended_en"]) == 3


@pytest.mark.parametrize(
    "body", [csv_of(TITLE), b"", b"<html>", SourceError("HTTP 202"), KeyError()]
)
def test_mislukt_engels_wist_niets_en_houdt_niet_op(monkeypatch, body):
    """Er zijn geen lange pauzes, want de Nederlandse gegevens wachten hierop."""
    monkeypatch.setattr(cellar, "PAUSES", (600,))
    asked = []

    def get(url, params, **options):
        asked.append(options["attempts"])
        if isinstance(body, Exception):
            raise body
        return body

    previous = {"amended_en": {"32020R0001": "Bewaard"}, "labels_en": {"event/A": "Event"}}
    found = english(amending("32020R0001", "32020R0002"), ["event/A"], previous, get=get)
    assert found == previous
    assert asked == [2]


def test_mislukte_engelse_titels_houden_de_rest_niet_tegen(monkeypatch, capsys):
    """Wat voor de fout kwam, blijft. Na de fout volgt geen vraag om titels meer, wel om namen."""
    monkeypatch.setattr(cellar, "BATCH", 1)
    label = csv_of(LABEL, [f"{cellar.AUTHORITY}/event/A", "Event"])
    answers = [csv_of(TITLE, in_english("32020R0001")), b"", label]
    found = english(
        amending("32020R0001", "32020R0002", "32020R0003"),
        ["event/A"],
        get=lambda url, params, **options: answers.pop(0),
    )
    assert found == {
        "amended_en": {"32020R0001": "Regulation 32020R0001"},
        "labels_en": {"event/A": "Event"},
    }
    assert "amended_en: geen CSV-antwoord" in capsys.readouterr().out


def test_leest_echt_voorstel(fixture_bytes):
    get = replay(json.loads(fixture_bytes("eu/koppeling.json")), "proposal", "52025PC0027")
    proposal = cellar.fetch_proposals(SINCE, runs=1, get=get)["52025PC0027"]
    assert proposal["procedure"] == ["2025/0012/COD"]
    assert proposal["flag_adopted"] == ["1"]
    events = [(event["date"], event["type"]) for event in proposal["events"]]
    assert len(events) == 12
    assert events[0] == ("2025-02-03", "ADP_PROPLEG_byCOM")
    assert events[-1] == ("2025-04-22", "PUB_OJ")


def test_vaststelling_van_voor_de_begindatum_komt_mee():
    plain, asked = FakeCellar(stale=(False,)), []

    def get(url, params):
        query = params["query"]
        if "?act WHERE" in query:
            asked.append(re.findall(r'"(5\d{4}PC\d{4})"', query))
            return csv_of(["celex", "act"], ["52024PC0386", NEW], ["52024PC0386", "32024D0009"])
        if "VALUES ?celex" not in query:
            return csv_of(["celex"], [OLD])
        return plain(url, params)

    proposals = {
        "52024PC0386": {"celex": "52024PC0386", "document_date": ["2024-08-26"]},
        "52025PC0001": {"celex": "52025PC0001", "document_date": ["2025-01-02"]},
    }
    assert set(cellar.fetch_acts(SINCE, runs=1, get=get)) == {OLD}
    acts = cellar.fetch_acts(SINCE, proposals=proposals, runs=1, get=get)
    assert set(acts) == {OLD, NEW}
    assert asked == [["52024PC0386"]]  # Een nieuwer voorstel kan niet eerder zijn vastgesteld.
    again = cellar.fetch_acts(SINCE, known=acts, proposals=proposals, runs=1, get=get)
    assert again == acts


@pytest.mark.parametrize(("published", "expected"), [("2026-01-03", 3), ("2024-11-19", 0)])
def test_naar_een_oudere_handeling_wordt_niet_vergeefs_gevraagd(published, expected):
    known = known_acts()
    known[NEW]["published"] = [published]
    server, repeated = FakeCellar(stale=(True,)), []

    def get(url, params):
        if "VALUES ?celex" in params["query"] and "act_date_publication ?day" in params["query"]:
            repeated.append(params["query"])
        return server(url, params)

    acts = cellar.fetch_acts(SINCE, known=known, runs=1, get=get)
    assert acts[NEW]["missing"] == 1
    assert len(repeated) == expected


def test_achterlopende_server_verbergt_niets():
    acts = cellar.fetch_acts(SINCE, runs=2, get=FakeCellar())
    assert set(acts) == {OLD, NEW}
    assert acts[NEW]["titles"] == {"NLD": f"T {NEW}"}
    assert acts[NEW]["type"] == ["REG"]
    assert acts[NEW]["adopts"] == ["52025PC0001"]
    assert acts[NEW]["amends"] == ["32020R0001"]


def known_acts():
    return cellar.fetch_acts(SINCE, runs=1, get=FakeCellar(stale=(False,)))


def test_bekende_handeling_wordt_nagevraagd():
    """Alleen de lijst komt van een achterlopende server, zoals op 25 december 2026."""
    fresh, stale = FakeCellar(stale=(False,)), FakeCellar(stale=(True,))

    def get(url, params):
        return (fresh if "VALUES ?celex" in params["query"] else stale)(url, params)

    assert set(cellar.fetch_acts(SINCE, runs=1, get=get)) == {OLD}
    assert cellar.fetch_acts(SINCE, known=known_acts(), runs=1, get=get) == known_acts()


@pytest.mark.parametrize("column", ["relation", "date"])
def test_bekende_relatie_of_ingangsdatum_wordt_nagevraagd(column):
    fresh, asked = FakeCellar(stale=(False,)), []

    def get(url, params):
        body = fresh(url, params)
        if f"DISTINCT ?celex ?{column}" not in params["query"]:
            return body
        asked.append(params)
        # De eerste keer ontbreekt per handeling de laatste regel.
        cut = [line for line in body.splitlines() if b'R0001"' not in line and b"MA" not in line]
        return body if len(asked) > 1 else b"\n".join(cut)

    assert cellar.fetch_acts(SINCE, known=known_acts(), runs=1, get=get) == known_acts()
    assert len(asked) == 2


def test_bekende_gebeurtenis_wordt_nagevraagd(fixture_bytes):
    """Mist de laatste stap, dan zou een voorstel een fase terugvallen."""
    answers = json.loads(fixture_bytes("eu/koppeling.json"))
    full = replay(answers, "proposal", "52025PC0027")
    known = cellar.fetch_proposals(SINCE, runs=1, get=full)
    asked = []

    def get(url, params):
        body = full(url, params)
        if "?event ?date ?kind" not in params["query"]:
            return body
        asked.append(params)
        return body if len(asked) > 1 else b"\n".join(body.splitlines()[:6])

    short = cellar.fetch_proposals(SINCE, runs=1, get=get)
    assert len(short["52025PC0027"]["events"]) < 12
    asked.clear()
    assert cellar.fetch_proposals(SINCE, known=known, runs=1, get=get) == known
    assert len(asked) == 2


def test_procedure_en_status_worden_opnieuw_gevraagd(fixture_bytes):
    """Ook bij een nieuw voorstel: zonder deze kenmerken wordt de hele bron geweigerd."""
    full = replay(json.loads(fixture_bytes("eu/koppeling.json")), "proposal", "52025PC0027")
    asked = []

    def get(url, params):
        body = full(url, params)
        if "?dossier ?name ?value" not in params["query"]:
            return body
        asked.append(params)
        return body if len(asked) > 1 else body.splitlines()[0]

    proposals = cellar.fetch_proposals(SINCE, runs=1, get=get)
    assert proposals == cellar.fetch_proposals(SINCE, runs=1, get=full)
    assert len(asked) == 2


@pytest.mark.parametrize("change", [{"type": "REG_IMPL"}, {"published": None}])
def test_handeling_die_niet_meer_past_houdt_de_rest_niet_tegen(change):
    """Zo'n handeling telt als ontbrekend. Zonder soort of datum loopt de verwerking vast."""
    get = FakeCellar(stale=(False,), changed={NEW: change})
    acts = known_acts()
    for times in (1, 2, 3):
        acts = cellar.fetch_acts(SINCE, known=acts, runs=1, get=get)
        assert acts[NEW] == known_acts()[NEW] | {"missing": times}
        assert acts[OLD] == known_acts()[OLD]
    assert set(cellar.fetch_acts(SINCE, known=acts, runs=1, get=get)) == {OLD}


@pytest.mark.parametrize("known", [{}, {NEW: {"celex": NEW, "amends": []}}])
def test_handeling_met_onvolledige_kenmerken_wacht(known):
    """De lijst noemt haar, maar de server met de kenmerken kent de publicatiedatum nog niet."""
    whole = FakeCellar(stale=(False,))
    part = FakeCellar(stale=(False,), changed={NEW: {"published": None}})

    def get(url, params):
        return (part if "?name ?value" in params["query"] else whole)(url, params)

    acts = cellar.fetch_acts(SINCE, known=known, runs=1, get=get)
    assert acts[OLD] == known_acts()[OLD]
    assert acts.get(NEW, {}).get("missing") == (1 if known else None)
    assert (NEW in acts) == bool(known)


def test_echt_verdwenen_gegevens_worden_overgenomen():
    known = known_acts()
    known[OLD]["adopts"] = ["52025PC0001", "52025PC0009"]
    acts = cellar.fetch_acts(SINCE, known=known, runs=1, get=FakeCellar(stale=(False,)))
    assert acts == known_acts()


def test_volledige_lijst_kost_geen_extra_vragen():
    def asked(known):
        get = FakeCellar(stale=(False,))
        cellar.fetch_acts(SINCE, known=known, runs=1, get=get)
        return next(get.turn)

    assert asked(known_acts()) == asked({})


def test_onvindbare_bekende_handeling_blijft_drie_keer_bewaard(capsys):
    acts, stale = known_acts(), FakeCellar(stale=(True,))
    for times in (1, 2, 3):
        acts = cellar.fetch_acts(SINCE, known=acts, runs=1, get=stale)
        assert acts[NEW] == known_acts()[NEW] | {"missing": times}
        assert "missing" not in acts[OLD]
        assert NEW in capsys.readouterr().out
    assert set(cellar.fetch_acts(SINCE, known=acts, runs=1, get=stale)) == {OLD}
    again = cellar.fetch_acts(SINCE, known=acts, runs=1, get=FakeCellar(stale=(False,)))
    assert again == known_acts()


def test_details_worden_opnieuw_gevraagd_tot_ze_er_zijn():
    get = FakeCellar(stale=(False, True, True, False))
    assert NEW in cellar.fetch_acts(SINCE, runs=1, get=get)


def test_namen_worden_per_code_teruggegeven():
    row = [f"{cellar.AUTHORITY}/event/PUB_OJ", "Publicatie in het Publicatieblad"]
    labels = cellar.fetch_labels(
        ["event/PUB_OJ"], runs=1, get=lambda url, params: csv_of(["code", "label"], row)
    )
    assert labels == {"event/PUB_OJ": "Publicatie in het Publicatieblad"}


def test_ontbrekende_details_zijn_een_fout():
    with pytest.raises(SourceError, match=f"documentdatum ontbreekt bij {NEW}"):
        cellar.fetch_acts(SINCE, runs=1, get=FakeCellar(stale=(False,), without_details=[NEW]))


def test_inwerkingtreding_en_toepassing_blijven_gescheiden():
    act = cellar.fetch_acts(SINCE, runs=1, get=FakeCellar(stale=(False,)))[OLD]
    assert act["in_force"] == ["2026-02-01"]
    assert act["application"] == ["2027-01-01"]


@pytest.mark.parametrize("body", [b"<html>", b"", b'"a","b"\n"1"\n', b"\xff"])
def test_onverwacht_antwoord_is_een_fout(body):
    client = cellar._Client(1, lambda url, params: body)
    with pytest.raises(SourceError):
        client.details([OLD], ("relation", "other"), cellar.RELATIONS)


def test_ontbrekende_ingangsdatum_wordt_opnieuw_gevraagd():
    """Alleen het eerste antwoord met datums komt van de achterlopende server."""
    fresh, stale = FakeCellar(stale=(False,)), FakeCellar(stale=(True,))
    asked = []

    def get(url, params):
        if "?date ?kind" not in params["query"]:
            return fresh(url, params)
        asked.append(params)
        return (stale if len(asked) == 1 else fresh)(url, params)

    acts = cellar.fetch_acts(SINCE, runs=1, get=get)
    assert acts[NEW]["in_force"] == acts[OLD]["in_force"] == ["2026-02-01"]
    assert len(asked) == 2


def test_echt_ontbrekende_ingangsdatum_is_geen_fout():
    fresh = FakeCellar(stale=(False,))

    def get(url, params):
        if "?date ?kind" in params["query"]:
            return csv_of(["celex", "date", "kind"])
        return fresh(url, params)

    assert cellar.fetch_acts(SINCE, runs=1, get=get)[OLD]["in_force"] == []


def test_niet_reagerende_server_wordt_herhaald_geprobeerd():
    """Drie keer achter elkaar een time-out liet eerder de hele koppeling mislukken."""
    timeouts = []

    def open_url(request, timeout):
        if len(timeouts) < 5:
            timeouts.append(timeout)
            raise TimeoutError("The read operation timed out")
        response = io.BytesIO(b"celex")
        response.headers = {}
        return response

    waits = []
    body = cellar.fetch_any_server(cellar.URL, open_url=open_url, sleep=waits.append)
    assert body == b"celex"
    assert len(timeouts) == 5
    assert max(waits) <= 8


@pytest.mark.parametrize("bad", [b"", b"\xff\xfe", b"<html>Onderhoud</html>"])
def test_onbruikbaar_antwoord_wordt_opnieuw_gevraagd(bad):
    good, answers = FakeCellar(stale=(False,)), [bad, bad]
    waits = []

    def get(url, params):
        return answers.pop() if answers else good(url, params)

    client = cellar._Client(1, get, waits.append)
    assert client.members("", SINCE) == {OLD, NEW}
    assert len(waits) == 2


def test_weigering_van_de_bron_krijgt_een_langere_pauze():
    good, refusals = FakeCellar(stale=(False,)), ["HTTP 202", "HTTP 202"]
    waits = []

    def get(url, params):
        if refusals:
            raise SourceError(refusals.pop())
        return good(url, params)

    assert cellar._Client(1, get, waits.append).members("", SINCE) == {OLD, NEW}
    assert len(waits) == 2


def test_blijvende_weigering_is_een_fout():
    def get(url, params):
        raise SourceError("HTTP 202")

    with pytest.raises(SourceError, match="HTTP 202"):
        cellar._Client(1, get, lambda _: None).members("", SINCE)


def test_vragen_worden_over_de_tijd_verdeeld():
    now, waits = [100.0], []

    def sleep(seconds):
        waits.append(seconds)
        now[0] += seconds

    pace = cellar._Pace(0.25, clock=lambda: now[0], sleep=sleep)
    for _ in range(3):
        pace()
    assert waits == [0.25, 0.25]
    now[0] += 10
    pace()
    assert len(waits) == 2


def test_blijvend_onbruikbaar_antwoord_geeft_een_fout():
    client = cellar._Client(1, lambda url, params: b"", lambda _: None)
    with pytest.raises(SourceError, match="geen CSV-antwoord"):
        client.members("", SINCE)


WAITING, READY = "52026PC0704", "52026PC0001"


def proposals_with_titles(languages):
    """Een bron met twee voorstellen. `languages` geeft per nummer de talen met een titel."""

    def get(url, params):
        query = params["query"]
        if "VALUES ?celex" not in query:
            return csv_of(["celex"], *[[c] for c in languages])
        ids = re.findall(r'"(5\d{4}PC\d{4})"', query)
        columns = re.search(r"SELECT DISTINCT (.*?) WHERE", query)[1].replace("?", "").split()
        if "language" in columns:
            codes = [(c, code) for c in ids for code in languages[c]]
            if "VALUES ?language" in query:
                codes = [(c, code) for c, code in codes if code in ("NLD", "ENG")]
            rows = [[c, f"{cellar.AUTHORITY}/language/{code}", f"{code} {c}"] for c, code in codes]
            return csv_of(columns, *[row[: len(columns)] for row in rows])
        if columns[-1] == "value":
            return csv_of(columns, *[[c, f"{CDM}work_date_document", "2026-12-21"] for c in ids])
        return csv_of(columns, *[[c, *["x"] * (len(columns) - 1)] for c in ids])

    return get


def test_voorstel_zonder_vertaalde_titel_houdt_de_rest_niet_tegen(capsys):
    """Zoals 52026PC0704 op 29 en 30 december 2026: alleen een Franse titel."""
    found = cellar.fetch_proposals(
        SINCE, runs=1, get=proposals_with_titles({WAITING: ["FRA"], READY: ["NLD"]})
    )
    assert set(found) == {READY}
    assert f"{WAITING} heeft nog geen Nederlandse of Engelse titel" in capsys.readouterr().out
    # Komt er een vertaling, dan staat het er gewoon bij.
    later = cellar.fetch_proposals(
        SINCE,
        known=found,
        runs=1,
        get=proposals_with_titles({WAITING: ["FRA", "ENG"], READY: ["NLD"]}),
    )
    assert later[WAITING]["titles"] == {"ENG": f"ENG {WAITING}"}


def test_zonder_enige_titel_blijft_het_een_fout():
    """Dan kan het antwoord van de bron onvolledig zijn."""
    with pytest.raises(SourceError, match=f"titel ontbreekt bij {WAITING}"):
        cellar.fetch_proposals(
            SINCE, runs=1, get=proposals_with_titles({WAITING: [], READY: ["NLD"]})
        )


def test_bekend_voorstel_verliest_zijn_titel_niet_stil():
    known = {WAITING: {"celex": WAITING, "document_date": ["2026-12-21"], "events": []}}
    get = proposals_with_titles({WAITING: ["FRA"], READY: ["NLD"]})
    with pytest.raises(SourceError, match=f"titel ontbreekt bij {WAITING}"):
        cellar.fetch_proposals(SINCE, known=known, runs=1, get=get)
