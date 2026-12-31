"""EU-voorstellen, handelingen en gebeurtenissen uit Cellar (SPARQL).

Achter dit adres staan servers die niet allemaal even ver bijgewerkt zijn, en elke vraag komt
willekeurig bij een ervan uit. Dezelfde vraag gaf op 24 december 2026 nu eens 24 en dan weer
47 oudere lopende voorstellen. Daarom:

1. halen we eerst met een lichte, herhaalde vraag alle CELEX-nummers op;
2. vragen we daarna de details per blok nummers, ook herhaald en samengevoegd;
3. vragen we ontbrekende details opnieuw. Zonder datum of titel volgt een fout; zonder
   gebeurtenissen of ingangsdatum niet, want dat kan in de bron echt zo zijn.

Eén grote vraag voor alles werkt niet: die liep op één server steeds vast, waarna de herhaling
ongemerkt het onvolledige antwoord van de andere gaf. Door het samenvoegen kan een kenmerk meer
dan één waarde hebben; de normalisatie beslist wat dat betekent.
"""

import csv
import io
import re
import threading
import time
from collections import defaultdict
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from functools import partial

from lexscope.http import SourceError, fetch

URL = "https://publications.europa.eu/webapi/rdf/sparql"
RUNS = 8
EXTRA_ROUNDS = 3
WORKERS = 4
BATCH = 100
INTERVAL = 0.25  # Seconden tussen twee vragen. Een run stelt er honderden.
PAUSES = (5, 20, 60)  # Seconden wachten na een weigering of een onbruikbaar antwoord
KEEP = 3  # Zoveel runs blijft een handeling bewaard die de bron niet meer noemt.

AUTHORITY = "http://publications.europa.eu/resource/authority"
EUROVOC = "http://eurovoc.europa.eu"
TYPE = f"{AUTHORITY}/resource-type"
PREFIXES = """
PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
PREFIX ann: <http://publications.europa.eu/ontology/annotation#>
PREFIX owl: <http://www.w3.org/2002/07/owl#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
"""

# De patronen sluiten rectificaties uit, zoals 32014L0035R(04).
PROPOSALS = f"""
?w cdm:work_has_resource-type ?type ; cdm:work_date_document ?day ;
   cdm:resource_legal_id_celex ?celex .
FILTER(?type IN (<{TYPE}/PROP_REG>, <{TYPE}/PROP_DIR>))
FILTER(regex(?celex, '^5[0-9]{{4}}PC[0-9]{{4}}$'))
"""
NEW_PROPOSALS = PROPOSALS + 'FILTER(?day >= "SINCE"^^xsd:date)'
PENDING_PROPOSALS = f"""{PROPOSALS}
FILTER(?day >= "2010-01-01"^^xsd:date && ?day < "SINCE"^^xsd:date)
?w cdm:work_part_of_dossier ?dossier . ?dossier cdm:dossier_pending-proposal ?pending .
FILTER(str(?pending) IN ('1', 'true'))
"""
ACTS = f"""
?w cdm:work_has_resource-type ?type ; cdm:official-journal-act_date_publication ?day ;
   cdm:resource_legal_id_celex ?celex .
FILTER(?type IN (<{TYPE}/REG>, <{TYPE}/DIR>))
FILTER(?day >= "SINCE"^^xsd:date)
FILTER(regex(?celex, '^3[0-9]{{4}}[RL][0-9]{{4}}$'))
"""
ACT_NUMBER = re.compile(r"3\d{4}[RL]\d{4}")
WORK_FACTS = {
    "work_has_resource-type": "type",
    "work_date_document": "document_date",
    "work_id_document": "identifiers",
    "work_created_by_agent": "authors",
    "resource_legal_service_responsible": "service",
    "resource_legal_is_about_subject-matter": "subjects",
    "work_is_about_concept_eurovoc": "eurovoc",
    "official-journal-act_date_publication": "published",
    "directive_date_transposition": "transposition_deadlines",
    "resource_legal_date_end-of-validity": "end_of_validity",
}
DOSSIER_FACTS = {
    "procedure_code_interinstitutional_reference_procedure": "procedure",
    "dossier_pending-proposal": "flag_pending",
    "dossier_adopted-proposal": "flag_adopted",
    "dossier_not-adopted-proposal": "flag_not_adopted",
    "dossier_withdrawn-proposal": "flag_withdrawn",
}
# Bij een gewoon antwoord heeft elk voorstel deze velden. Zonder procedurenummer zou een dossier een
# ander adres krijgen, en zonder status een verkeerde fase.
PROPOSAL_FIELDS = ("procedure", "flag_pending", "flag_adopted", "flag_withdrawn")
FACT_NAMES = WORK_FACTS | DOSSIER_FACTS
DATE_KINDS = {"EV": "in_force", "MA": "application"}

# Gedelegeerde en uitvoeringshandelingen met een ingangs- of toepassingsdatum vanaf `SINCE`.
RULE_TYPES = {"REG_IMPL", "REG_DEL", "DIR_IMPL", "DIR_DEL"}
UPCOMING_RULES = f"""
?w cdm:resource_legal_date_entry-into-force ?day ; cdm:work_has_resource-type ?type ;
   cdm:resource_legal_id_celex ?celex .
FILTER(?type IN ({", ".join(f"<{TYPE}/{name}>" for name in sorted(RULE_TYPES))}))
FILTER(?day >= "SINCE"^^xsd:date)
FILTER(regex(?celex, '^3[0-9]{{4}}[RL][0-9]{{4}}$'))
"""
RULE_FACTS = {
    name: field
    for name, field in WORK_FACTS.items()
    if field in {"type", "document_date", "published", "end_of_validity"}
}
# Alleen de toelichting zegt of een datum voor de hele handeling geldt, zoals `{MA/PART|…}`.
RULE_DATES = """
?note owl:annotatedSource ?w ; owl:annotatedTarget ?date ; ann:type_of_date ?kind ;
      owl:annotatedProperty cdm:resource_legal_date_entry-into-force .
OPTIONAL { ?note ann:comment_on_date ?comment }
"""
RULE_BASES = """
?w cdm:resource_legal_based_on_resource_legal ?b . ?b cdm:resource_legal_id_celex ?base .
"""

EVENTS = """
?w cdm:work_part_of_dossier ?dossier .
?event cdm:event_legal_part_of_dossier ?dossier ; cdm:event_legal_date ?date ;
       cdm:event_legal_type ?kind .
"""
EFFECTIVE_DATES = """
?note owl:annotatedSource ?w ; owl:annotatedTarget ?date ; ann:type_of_date ?kind ;
      owl:annotatedProperty cdm:resource_legal_date_entry-into-force .
"""
ADOPTS = "resource_legal_adopts_resource_legal"
AMENDS = "resource_legal_amends_resource_legal"
RELATIONS = f"""
VALUES ?relation {{ cdm:{ADOPTS} cdm:{AMENDS} }}
?w ?relation ?p . ?p cdm:resource_legal_id_celex ?other .
"""
MEASURES = f"""
?m cdm:measure_national_implementing_implements_resource_legal ?w ;
   cdm:measure_national_implementing_implemented_by_country <{AUTHORITY}/country/NLD> ;
   cdm:resource_legal_id_celex ?measure .
OPTIONAL {{ ?m cdm:measure_national_implementing_name_official_journal ?journal }}
OPTIONAL {{ ?m cdm:measure_national_implementing_number_official_journal ?number }}
OPTIONAL {{ ?m cdm:measure_national_implementing_date_official_journal ?date }}
"""
ADOPTING = f"?a cdm:{ADOPTS} ?w ; cdm:resource_legal_id_celex ?act ."
TITLE_LANGUAGES = {"NLD", "ENG"}
TITLES = f"""
VALUES ?language {{ <{AUTHORITY}/language/NLD> <{AUTHORITY}/language/ENG> }}
?x cdm:expression_belongs_to_work ?w ; cdm:expression_uses_language ?language ;
   cdm:expression_title ?title .
"""
ANY_LANGUAGE = """
?x cdm:expression_belongs_to_work ?w ; cdm:expression_uses_language ?language ;
   cdm:expression_title ?title .
"""

Row = tuple[str, ...]


class _Pace:
    """Verdeelt vragen over de tijd, ook als meer taken tegelijk vragen."""

    def __init__(self, interval: float, *, clock=time.monotonic, sleep=time.sleep):
        self.interval, self.clock, self.sleep = interval, clock, sleep
        self.free_at = 0.0
        self.lock = threading.Lock()

    def __call__(self) -> None:
        with self.lock:
            now = self.clock()
            turn = max(now, self.free_at)
            self.free_at = turn + self.interval
        if turn > now:
            self.sleep(turn - now)


_wait_for_turn = _Pace(INTERVAL)


def fetch_any_server(url: str, params: dict[str, str] | None = None, **options) -> bytes:
    """Soms reageert één van de servers niet. Een nieuwe poging komt vaak bij een andere uit, dus
    kort wachten en vaker proberen helpt dan. Houdt de fout aan, dan wacht `_select` langer."""
    _wait_for_turn()
    return fetch(url, params, **{"timeout": 20, "attempts": 8, **options})


def fetch_proposals(
    since: date, *, known: dict[str, dict] | None = None, runs: int = RUNS, get=fetch_any_server
) -> dict[str, dict]:
    """Nieuwe voorstellen sinds `since`, plus oudere die de bron als lopend markeert.

    `known` zijn de voorstellen van de vorige keer. Die blijven gevolgd als ze niet meer lopen, en
    naar een gebeurtenis die nu ontbreekt, wordt opnieuw gevraagd.

    Een nieuw voorstel staat soms eerst alleen in een andere taal in de bron. Dat ene voorstel
    wacht dan op een volgende run; de rest gaat door.
    """
    known = known or {}
    client = _Client(runs, get)
    members = client.members(NEW_PROPOSALS, since) | client.members(PENDING_PROPOSALS, since)
    items = client.items(members | client.existing(known), may_wait=members - known.keys())
    client.complete(
        items, client.add_dossier_facts, lambda item: all(item.get(f) for f in PROPOSAL_FIELDS)
    )
    for item in items.values():
        item["events"] = []
    client.complete(
        items,
        client.add_events,
        lambda item: item["events"] and _holds(item, known, "events"),
    )
    return items


def fetch_acts(
    since: date,
    *,
    known: dict[str, dict] | None = None,
    proposals: dict[str, dict] | None = None,
    runs: int = RUNS,
    get=fetch_any_server,
) -> dict[str, dict]:
    """Verordeningen en richtlijnen die sinds `since` in het Publicatieblad staan.

    `known` zijn de handelingen van de vorige keer. Noemt de bron er een niet, dan wordt ernaar
    gevraagd: een server die achterloopt, kent de nieuwste nog niet. Blijft ze weg, dan blijft het
    vorige record een paar runs staan, met in `missing` hoe vaak. Anders lijkt een wet die al in
    werking is ineens weer ongepubliceerd. Een handeling waarvan de soort of de publicatiedatum
    niet meer past, geldt ook als weggebleven.

    `proposals` zijn de voorstellen die LexScope volgt. Een voorstel van vóór `since` kan toen ook
    al zijn vastgesteld; zonder die handeling lijkt het nog te lopen.
    """
    known = known or {}
    client = _Client(runs, get)
    acts = ACTS.replace("SINCE", since.isoformat())
    older = [c for c, p in (proposals or {}).items() if p["document_date"][0] < since.isoformat()]
    adopting = {act for _, act in client.details(older, ("act",), ADOPTING)}
    found = client.members(acts, since) | {act for act in adopting if ACT_NUMBER.fullmatch(act)}
    # Dit filter kent geen handelingen van vóór `since`. Daarnaar opnieuw vragen geeft dus niets.
    start = since.isoformat()
    recent = {celex for celex, act in known.items() if act.get("published", [start])[0] >= start}
    for wait in PAUSES:
        if not (missing := recent - found):
            break
        client.sleep(wait)
        found |= {celex for (celex,) in client.details(missing, (), acts)}
    items = client.items(found)
    client.complete(items, client.add_work_facts, _usable)
    items = {celex: item for celex, item in items.items() if _usable(item)}
    for item in items.values():
        item.update(adopts=[], amends=[], in_force=[], application=[])
    client.complete(
        items, client.add_relations, lambda item: _holds(item, known, "adopts", "amends")
    )
    client.complete(
        items,
        client.add_effective_dates,
        lambda item: item["in_force"] and _holds(item, known, "in_force", "application"),
    )
    for celex in sorted(found - known.keys() - items.keys()):
        print(f"let op: handeling {celex} is nog onvolledig en wacht op de volgende run")
    for celex in sorted(known.keys() - items.keys()):
        times = known[celex].get("missing", 0) + 1
        kept = "de vorige gegevens blijven staan" if times <= KEEP else "ze vervalt"
        print(f"let op: handeling {celex} ontbreekt voor de {times}e keer; {kept}")
        if times <= KEEP:
            items[celex] = known[celex] | {"missing": times}
    return dict(sorted(items.items()))


def fetch_amended_titles(
    acts: dict[str, dict], known: dict[str, str], *, runs: int = RUNS, get=fetch_any_server
) -> dict[str, str]:
    """Nederlandse titels van de handelingen die `acts` wijzigen. `known` zijn titels van eerder.

    Titels veranderen niet, dus alleen onbekende worden gevraagd. Lukt dat niet, dan houdt dat de
    bron niet tegen: de volgende run probeert het opnieuw.
    """
    amended = {celex for act in acts.values() for celex in act["amends"]}
    titles = {celex: title for celex, title in known.items() if celex in amended}
    try:
        rows = _Client(runs, get).details(amended - titles.keys(), ("language", "title"), TITLES)
    except SourceError as exc:
        print(f"titels van gewijzigde handelingen: {exc}")
        return titles
    for celex, language, title in sorted(rows):
        if _code(language) == "NLD":
            titles.setdefault(celex, title)
    return titles


def fetch_upcoming_rules(
    today: date, known: Iterable[dict] = (), *, runs: int = RUNS, get=fetch_any_server
) -> dict[str, dict]:
    """Gedelegeerde en uitvoeringshandelingen waarvan een datum nog komt, en hun titels.

    `known` is de vorige lijst. Een server die achterloopt, kan een handeling missen; daarom vragen
    we ook naar de handelingen daaruit die nog niet voorbij zijn. Titels veranderen niet, dus die
    vragen we alleen als er een ontbreekt.
    """
    client = _Client(runs, get)
    known, start = list(known), today.isoformat()
    members = client.members(UPCOMING_RULES, today)
    members |= {item["id"] for item in known if item["dates"][-1]["date"] >= start}
    rules: dict[str, dict] = {
        celex: {"celex": celex, "dates": [], "based_on": []} for celex in sorted(members)
    }
    client.complete(
        rules,
        lambda missing: client.add_facts(missing, "?w", RULE_FACTS),
        lambda rule: rule.get("type") and rule.get("document_date"),
    )
    client.complete(rules, client.add_rule_dates, lambda rule: rule["dates"])
    client.complete(rules, client.add_rule_bases, lambda rule: rule["based_on"])
    wanted = rules.keys() | {base for rule in rules.values() for base in rule["based_on"]}
    texts = [entry for item in known for entry in (item, *item["based_on"])]
    titles = {entry["id"]: dict(entry["titles"]) for entry in texts if entry["id"] in wanted}
    incomplete = [celex for celex in wanted if len(titles.get(celex, {})) < len(TITLE_LANGUAGES)]
    codes = {"NLD": "nl", "ENG": "en"}
    for celex, language, title in sorted(client.details(incomplete, ("language", "title"), TITLES)):
        if title.strip():
            titles.setdefault(celex, {}).setdefault(codes[_code(language)], title)
    return {"rules": rules, "titles": dict(sorted(titles.items()))}


def fetch_labels(codes: Iterable[str], *, runs: int = RUNS, get=fetch_any_server) -> dict[str, str]:
    """Officiële Nederlandse namen voor codes als `event/PUB_OJ` of `corporate-body/EP`."""
    return _Client(runs, get).labels(codes, "nl")


def fetch_english(
    acts: dict[str, dict], codes: Iterable[str], previous: dict, *, get=fetch_any_server
) -> dict[str, dict[str, str]]:
    """Engelse titels van gewijzigde handelingen (`amended_en`) en namen bij `codes` (`labels_en`).

    Dit is een aanvulling bij gegevens die al compleet zijn, en die mag ze niet ophouden. Daarom
    wordt alleen gevraagd wat in `previous` nog ontbreekt, één keer en zonder lange pauzes. Wat
    dan niet komt, vraagt de volgende run. `codes` mag ook trefwoorden bevatten: `eurovoc/4658`.
    """
    client = _Client(1, partial(get, attempts=2), pauses=())
    amended = {celex for act in acts.values() for celex in act["amends"]}
    result = {}
    for field, wanted, load in (
        ("amended_en", amended, client.english_titles),
        ("labels_en", set(codes), lambda missing: client.labels(missing, "en")),
    ):
        known = previous.get(field, {})
        result[field] = found = {key: known[key] for key in sorted(wanted) if key in known}
        missing = sorted(wanted - found.keys())
        try:
            for i in range(0, len(missing), BATCH):
                found.update(load(missing[i : i + BATCH]))
        except Exception as exc:  # Ook een onverwachte fout mag het Nederlands niet tegenhouden.
            print(f"{field}: {exc}")
    return result


def fetch_dutch_measures(
    directives: Iterable[str], *, runs: int = RUNS, get=fetch_any_server
) -> list[dict]:
    """Door Nederland gemelde omzetting van de richtlijnen met deze CELEX-nummers."""
    client = _Client(runs, get)
    columns = ("measure", "journal", "number", "date")
    rows = client.details(directives, columns, MEASURES)
    return [dict(zip(("directive", *columns), row, strict=True)) for row in sorted(rows)]


class _Client:
    def __init__(self, runs: int, get, sleep=time.sleep, pauses: tuple[int, ...] | None = None):
        self.runs = runs
        self.get = get
        self.sleep = sleep
        self.pauses = PAUSES if pauses is None else pauses

    def members(self, scope: str, since: date) -> set[str]:
        scope = scope.replace("SINCE", since.isoformat())
        query = f"SELECT DISTINCT ?celex WHERE {{ {scope} }}"
        return {celex for (celex,) in self.select([query] * self.runs)}

    def existing(self, numbers: Iterable[str]) -> set[str]:
        """Welke van deze nummers de bron (nog) kent."""
        return {celex for celex, _ in self.details(numbers, ("w",), "")}

    def items(self, members: set[str], may_wait: Iterable[str] = ()) -> dict[str, dict]:
        """Maak per CELEX-nummer een record met kenmerken en titels.

        Nummers in `may_wait` mogen ontbreken zolang hun titel nog niet is vertaald.
        """
        items: dict[str, dict] = {celex: {"celex": celex} for celex in sorted(members)}
        self.complete(items, self.add_work_facts, lambda i: "document_date" in i, "documentdatum")
        for item in items.values():
            item["titles"] = {}
        self.complete(items, self.add_titles, lambda item: item["titles"])
        for celex in self.untranslated(c for c in may_wait if not items[c]["titles"]):
            print(f"let op: {celex} heeft nog geen Nederlandse of Engelse titel en wacht")
            del items[celex]
        # Ook voor de rest is al herhaald. Zonder titel klopt het antwoord van de bron niet.
        if missing := [celex for celex, item in items.items() if not item["titles"]]:
            raise SourceError(f"titel ontbreekt bij {', '.join(missing[:5])}")
        return items

    def untranslated(self, numbers: Iterable[str]) -> list[str]:
        """Welke van deze nummers wel een titel hebben, maar niet in het Nederlands of Engels.

        Noemt de bron helemaal geen titel, dan kan het antwoord onvolledig zijn. Dat telt niet mee.
        """
        found = defaultdict(set)
        for celex, language in self.details(numbers, ("language",), ANY_LANGUAGE):
            found[celex].add(_code(language))
        return sorted(celex for celex, codes in found.items() if not codes & TITLE_LANGUAGES)

    def complete(self, items: dict[str, dict], load, done, required: str = "") -> None:
        """Laad details en herhaal dat voor records waar ze nog ontbreken."""
        missing = items
        for _ in range(1 + EXTRA_ROUNDS):
            load(missing)
            missing = {celex: item for celex, item in missing.items() if not done(item)}
            if not missing:
                return
        if required:
            raise SourceError(f"{required} ontbreekt bij {', '.join(list(missing)[:5])}")

    def add_work_facts(self, items: dict[str, dict]) -> None:
        self.add_facts(items, "?w", WORK_FACTS)

    def add_facts(self, items: dict[str, dict], subject: str, facts: dict[str, str]) -> None:
        names = " ".join(f"cdm:{name}" for name in facts)
        pattern = f"VALUES ?name {{ {names} }} {subject} ?name ?value ."
        found: dict[tuple[str, str], set[str]] = defaultdict(set)
        for celex, name, value in self.details(items, ("name", "value"), pattern):
            found[celex, FACT_NAMES[name.rpartition("#")[2]]].add(_code(value))
        for (celex, name), values in sorted(found.items()):
            items[celex][name] = sorted(values)

    def add_dossier_facts(self, items: dict[str, dict]) -> None:
        self.add_facts(items, "?w cdm:work_part_of_dossier ?dossier . ?dossier", DOSSIER_FACTS)

    def add_events(self, items: dict[str, dict]) -> None:
        for celex, event, day, kind in self.details(items, ("event", "date", "kind"), EVENTS):
            found = {"id": event.rpartition("/")[2], "date": day, "type": kind}
            if found not in items[celex]["events"]:
                items[celex]["events"].append(found)
        for item in items.values():
            item["events"].sort(key=lambda event: (event["date"], event["type"], event["id"]))

    def add_relations(self, items: dict[str, dict]) -> None:
        fields = {ADOPTS: "adopts", AMENDS: "amends"}
        for celex, relation, other in self.details(items, ("relation", "other"), RELATIONS):
            values = items[celex][fields[relation.rpartition("#")[2]]]
            if other not in values:
                values.append(other)
        for item in items.values():
            for field in fields.values():
                item[field].sort()

    def add_effective_dates(self, items: dict[str, dict]) -> None:
        for celex, day, code in sorted(self.details(items, ("date", "kind"), EFFECTIVE_DATES)):
            kind = DATE_KINDS.get(code.strip("{}").partition("|")[0])
            if kind and day not in items[celex][kind]:
                items[celex][kind].append(day)
        for item in items.values():
            item["in_force"].sort()
            item["application"].sort()

    def add_rule_dates(self, rules: dict[str, dict]) -> None:
        columns = ("date", "kind", "comment")
        for celex, day, code, comment in sorted(self.details(rules, columns, RULE_DATES)):
            kind = DATE_KINDS.get(code.strip("{}").partition("|")[0])
            found = {"date": day, "kind": kind, "partly": "/PART|" in comment}
            if kind and found not in rules[celex]["dates"]:
                rules[celex]["dates"].append(found)

    def add_rule_bases(self, rules: dict[str, dict]) -> None:
        for celex, base in sorted(self.details(rules, ("base",), RULE_BASES)):
            if base not in rules[celex]["based_on"]:
                rules[celex]["based_on"].append(base)

    def add_titles(self, items: dict[str, dict]) -> None:
        for celex, language, title in sorted(self.details(items, ("language", "title"), TITLES)):
            items[celex]["titles"].setdefault(_code(language), title)

    def english_titles(self, numbers: Iterable[str]) -> dict[str, str]:
        rows = self.details(numbers, ("language", "title"), TITLES)
        return {celex: title for celex, language, title in sorted(rows) if _code(language) == "ENG"}

    def labels(self, codes: Iterable[str], language: str) -> dict[str, str]:
        wanted = {_concept(code): code for code in sorted(set(codes))}
        concepts = list(wanted)
        queries = [
            "SELECT DISTINCT ?code ?label WHERE { VALUES ?code { "
            + " ".join(f"<{concept}>" for concept in concepts[i : i + BATCH])
            + " } ?code <http://www.w3.org/2004/02/skos/core#prefLabel> ?label ."
            + f" FILTER(lang(?label) = '{language}') }}"
            for i in range(0, len(concepts), BATCH)
        ]
        rows = sorted(self.select(queries * self.runs))
        return {wanted[code]: label for code, label in rows if code in wanted}

    def details(self, members: Iterable[str], columns: tuple[str, ...], pattern: str) -> set[Row]:
        """Vraag `columns` op voor alle nummers. Geeft rijen die met het nummer beginnen."""
        numbers = sorted(members)
        variables = " ".join(f"?{column}" for column in columns)
        queries = [
            f"SELECT DISTINCT ?celex {variables} WHERE {{ VALUES ?celex {{ "
            + " ".join(f'"{celex}"^^xsd:string' for celex in numbers[i : i + BATCH])
            + f" }} ?w cdm:resource_legal_id_celex ?celex . {pattern} }}"
            for i in range(0, len(numbers), BATCH)
        ]
        return self.select(queries * self.runs)

    def select(self, queries: list[str]) -> set[Row]:
        with ThreadPoolExecutor(WORKERS) as pool:
            return set().union(*pool.map(self._select, queries))

    def _select(self, query: str) -> set[Row]:
        """Soms weigert de bron even, of geeft een server code 200 met een leeg antwoord."""
        columns = re.findall(r"\?(\w+)", query.partition(" WHERE ")[0])
        for wait in (*self.pauses, None):
            try:
                body = self.get(URL, {"format": "text/csv", "query": PREFIXES + query})
                return _rows(body, columns)
            except SourceError:
                if wait is None:
                    raise
            self.sleep(wait)


def _rows(body: bytes, columns: list[str]) -> set[Row]:
    try:
        header, *rows = csv.reader(io.StringIO(body.decode("utf-8")))
    except (ValueError, csv.Error) as exc:
        raise SourceError(f"geen CSV-antwoord ({len(body)} bytes)") from exc
    if header != columns or any(len(row) != len(columns) for row in rows):
        raise SourceError("onverwachte kolommen")
    return {tuple(row) for row in rows}


def _holds(item: dict, known: dict[str, dict], *fields: str) -> bool:
    """Staat alles wat de vorige keer in deze velden stond er nog in?"""
    before = known.get(item["celex"], {})
    return all(value in item[field] for field in fields for value in before.get(field, []))


def _usable(act: dict) -> bool:
    """Heeft deze handeling een soort en datum waar de verwerking mee uit de voeten kan?"""
    return bool({"REG", "DIR"} & set(act.get("type", [])) and act.get("published"))


def _concept(code: str) -> str:
    """Het adres van een code als `event/PUB_OJ` of, voor een trefwoord, `eurovoc/4658`."""
    table, _, name = code.partition("/")
    return f"{EUROVOC}/{name}" if table == "eurovoc" else f"{AUTHORITY}/{code}"


def _code(value: str) -> str:
    """`…/authority/resource-type/REG` wordt `REG`; andere waarden blijven gelijk."""
    return value.rpartition("/")[2] if value.startswith(AUTHORITY) else value
