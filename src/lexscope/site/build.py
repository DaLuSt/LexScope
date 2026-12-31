"""Maak de website uit de dataset.

Gebruik: python -m lexscope.site.build --data dataset --out build/site
"""

import argparse
import hashlib
import json
import re
import shutil
import textwrap
from collections import defaultdict
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from markupsafe import Markup, escape

from lexscope.model import Phase
from lexscope.normalize import BUDGET, LAPSES
from lexscope.normalize.texts import UNOFFICIAL_TITLE
from lexscope.site import agenda, english, exports, figures, search, texts
from lexscope.site import sectors as sector_table
from lexscope.site.address import REPORT_URL, SITE_URL
from lexscope.site.regulations import AMENDMENTS, GROUNDS, shared
from lexscope.site.size import IMPORTED
from lexscope.site.texts import Translate, translated
from lexscope.site.titles import without_opening
from lexscope.store import files
from lexscope.store.files import Dataset

HERE = Path(__file__).parent
LIST_SIZE = 10
NEWS_DAYS = 7
TITLE_LENGTH = 180  # In lijsten; op de dossierpagina staat de hele titel.
# Alternatieve titels zijn soms losse trefwoorden, zoals "Alcoholmeter".
CITED = re.compile(r"(wet|wetboek|besluit)\b", re.IGNORECASE)
UNFINISHED = re.compile(r"\.\.|#")  # Zoals "Spoorwegwet 20.."
KETEN_ID = re.compile(r"\s*[\[(]\s*(Keten[ -]?ID[^\])]*|WGK\d+)[\])]", re.IGNORECASE)
DAY = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
WORD = re.compile(r"\w+")
# Een melding die zelf jaar, nummer en datum noemt, zoals "Staatsblad, 2025, 449, 2025-12-23".
NOTIFIED = re.compile(r"Staatsblad, (?:stb-)?(\d{4})(?:, |-)(\d+), (\d{4}-\d{2}-\d{2})")
EDITORIAL = UNOFFICIAL_TITLE.removeprefix("{title}")
# Woorden die een documenttitel niet anders maken dan de soort en de titel van het dossier.
FILLER = {
    *"aan bij d de dd den der door een en het houdende in inzake met naar nr of om op".split(),
    *"over s t te ter tot van voor".split(),
    *texts.MONTHS.split(),
}
NO_INDEX = '<meta name="robots" content="noindex">'
# Deze fasen horen bij één moment. Alle andere duren voort "sinds" een datum.
MOMENTS = {
    *(Phase.SUBMITTED, Phase.TK_ADOPTED, Phase.EK_DECIDED, Phase.EK_ADOPTED),
    *(Phase.REJECTED, Phase.ENDED),
    *(Phase.ADOPTED, Phase.WITHDRAWN, Phase.PUBLISHED),
}

# Een regel met alleen commentaar. Dat is voor wie de code leest, niet voor de bezoeker. Een tekst
# tussen backticks over meer regels herkent dit niet; een test houdt die uit `static/`.
COMMENT = re.compile(r"^ *(?://.*|/\*\*(?:(?!\*/).)*\*/)\n", re.MULTILINE)
LATER = re.compile(
    r'\bimport\("([^"]+)"\)'
)  # Onderdelen die een script pas ophaalt als ze nodig zijn.
INDENT = re.compile(r"^[ \n]+", re.MULTILINE)  # Ook lege regels. De regel zelf blijft een regel.
# In een stijlblad: commentaar, en witruimte die niets betekent. Een spatie vóór een dubbele punt
# betekent wel iets, want "main :focus" is iets anders dan "main:focus".
STYLE_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
STYLE_SPACE = re.compile(r"\s*([{};,])\s*|(?<=:)\s+")
STYLE_ZERO = re.compile(r"(?<![\w.])0(?=\.\d)")  # ".5rem" is hetzelfde als "0.5rem".


@dataclass(frozen=True)
class Language:
    """Een taal van de website. `translate` geeft bij elke vaste tekst wat er op de pagina komt."""

    code: str
    name: str  # In de taal zelf
    folder: str
    thousands: str
    translate: Translate


DUTCH = Language("nl", "Nederlands", "", ".", str)
ENGLISH = Language("en", "English", "en/", ",", english.translate)
LANGUAGES = (DUTCH, ENGLISH)


def build(dataset: Dataset, out: Path, languages: tuple[Language, ...] = LANGUAGES) -> None:
    """Schrijf de hele website naar `out`. Wat daar stond, verdwijnt.

    De exports staan er één keer, in het Nederlands.
    """
    table = sector_table.load()
    # De tabel kent alleen de Nederlandse onderwerpen. Daarom gaat dit aan de vertaling vooraf.
    sectors = {key: table.assign(record) for key, record in dataset.records.items()}
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    moment = _local(dataset.meta["generated"])
    listed = _listed(dataset, moment.date().isoformat())
    exports.write(out, listed, moment=moment, short_title=short_title, sectors=sectors)
    for language in languages:
        _write(dataset, out, language, languages, table, sectors)
    changed = {f"dossier/{key}.html": item["last_changed"] for key, item in dataset.records.items()}
    (out / "sitemap.xml").write_text(_sitemap(out, languages, changed), "utf-8")


def _write(
    original: Dataset,
    site: Path,
    language: Language,
    languages: tuple[Language, ...],
    table: sector_table.Table,
    sectors: dict[str, list[sector_table.Assignment]],
) -> None:
    """Schrijf alle pagina's in één taal, met de gegevens en scripts die daarbij horen."""
    home = "../" * language.folder.count("/")

    def translate(text: str) -> str:
        # De exports staan er één keer, buiten de map van een andere taal.
        return language.translate(text).replace('href="export/', f'href="{home}export/')

    dataset, dutch, subjects = original, frozenset(), {}
    if language.code == "en":
        dataset, dutch = english.localize(original)
        subjects = english.subject_names(original)
    out = site / language.folder
    moment = _local(dataset.meta["generated"])
    today = moment.date().isoformat()
    # Een dossier dat al heel lang stilstaat, heeft alleen nog zijn eigen pagina.
    everything = list(dataset.records.values())
    records = list(_listed(dataset, today).records.values())
    sources = _sources(dataset)
    last_run = max((source["last_attempt"] for source in sources), default=moment)
    division = sector_table.overview(
        figures.counted(_listed(original, today).records.values()),
        table,
        lambda name: subjects.get(name, name),
    )
    # Oudere, afgeronde dossiers staan in eigen bestanden, en op een eigen pagina per jaar.
    current, older = [], []
    for record in records:
        (older if figures.older(record, today) else current).append(record)
    rows, old_rows = (
        search.index(part, today, list_title, sectors, language.code) for part in (current, older)
    )
    years = defaultdict(list)
    for row in old_rows:
        years[row["eerst"][:4]].append(row)
    counted_older = figures.counted(older)
    engine = environment(replace(language, translate=translate), dutch, subjects)
    kinds = translated(texts.KINDS, translate)
    sector_names = translated(table.names, translate)
    lists = figures.names(translate)
    engine.globals.update(
        language=language,
        languages=languages,
        site_url=SITE_URL,
        report_url=REPORT_URL,
        address=address,
        updated=moment,
        last_run=last_run,
        blocked=last_run > moment,
        kinds=kinds,
        sector_names=sector_names,
        since=dataset.meta["since"],
        total=_thousands(len(figures.counted(records)), language),
        today=today,
        is_ahead=figures.is_ahead,
        upcoming=agenda.upcoming,
        grouped=figures.grouped,
        milestones=figures.MILESTONES,
        notified=_notified(everything),
        voorhang=bool(dataset.voorhang.get("data_from")),
        eu_rules=bool(dataset.eu_rules.get("data_from")),
        sector_totals=division["totals"],
        sector_unknown=division["without"],
        older_count=len(counted_older),
        older_budgets=len(older) - len(counted_older),
        older_years=sorted(years, reverse=True),
    )
    sector_choices = sector_names | {"onbekend": translate(texts.NO_SECTOR)}
    countable = {kind: name for kind, name in kinds.items() if kind != BUDGET}
    pages = {
        "index.html": {
            "figures": figures.key_figures(records, today, translate),
            "recent": figures.recent(records, today)[:LIST_SIZE],
            "upcoming": figures.upcoming(records, today, translate)[:LIST_SIZE],
            "phases": figures.phases(records),
            "comparison": figures.kinds(records, today, translate),
            "failing": [source for source in sources if source["status"] != "in orde"],
        },
        "nieuw.html": {
            "new": figures.new(records, today),
            "recent": figures.recent(records, today, NEWS_DAYS),
            "days": NEWS_DAYS,
        },
        "tijdlijn.html": {"types": countable},
        "dossiers.html": {
            "types": kinds,
            "years": sorted({row["eerst"][:4] for row in rows + old_rows} - {""}, reverse=True),
            "effects": translated(texts.EFFECTS, translate),
            "sectors": division["sectors"],
            "sector_choices": sector_choices,
            "lists": [(key, f"{name}: {note}") for key, (name, note) in lists.items()],
        },
        "mijn.html": {
            "sectors": division["sectors"],
            "sector_choices": sector_choices,
            "types": countable,
            "days": figures.RECENT_DAYS,
            "from": (moment.date() - timedelta(days=figures.RECENT_DAYS)).isoformat(),
            "older": search.summary(old_rows),
        },
        "alle-dossiers.html": {"rows": rows, "year": ""},
        "omzetting.html": {"groups": figures.transposition(records, today)},
        "voorhang.html": _voorhang(dataset.voorhang),
        "uitvoeringsregels.html": _eu_rules(
            dataset.eu_rules, _owners(everything), language.code, translate
        ),
        "sectoren.html": {
            "sectors": division["sectors"],
            "unmatched": division["unmatched"],
            "with_older": {
                (key, row["herkomst"])
                for row in search.summary(old_rows)
                for key in row.get("sector", ["onbekend"])
            },
            "by_keyword": [
                name
                for key, name in sector_names.items()
                if any(key in rule["sectoren"] for rule in table.keywords.values())
            ],
        },
        "bronnen.html": {"sources": sources},
        "over.html": {"sources": sources, "days": figures.RECENT_DAYS},
    }
    engine.globals["version"] = _static(out / "static", translate)
    engine.globals["imports"] = lambda name: _imports(out / "static", f"{name}.js")
    (out / "dossier").mkdir(exist_ok=True)  # De Nederlandse agenda staat er al.
    (out / "regeling").mkdir()
    if language.code == "en":
        exports.write_feeds(
            out,
            records,
            moment=moment,
            short_title=short_title,
            sectors=sectors,
            translate=translate,
        )

    def data(selected: list[dict], index: list[dict], suffix: str = "") -> dict[str, str]:
        text = search.texts(selected, short_title, list_title)
        return {
            "index": _json(out / f"zoekindex{suffix}.json", index),
            "text": _json(out / f"zoektekst{suffix}.json", text),
            "timeline": _json(out / f"tijdlijn{suffix}.json", search.timeline(selected, dutch)),
        }

    files = data(current, rows)
    files["older"] = data(older, old_rows, "-ouder") if older else None
    for name in ("dossiers.html", "tijdlijn.html", "mijn.html"):
        pages[name]["files"] = files
    # Hieraan ziet de browser of het bestand bij deze pagina hoort.
    pages["dossiers.html"]["export"] = _mark((site / "export/dossiers.csv").read_bytes())

    others = [other for other in languages if other != language]

    def write(path: str, template: str, **context) -> None:
        root = "../" * path.count("/")
        context = {"page": path, "root": root, "home": home, "others": others} | context
        html = engine.get_template(template).render(**context)
        (out / path).write_text(INDENT.sub("", html), "utf-8")

    for name, context in pages.items():
        write(name, name, **context)
    for year, rows in years.items():
        write(f"alle-dossiers-{year}.html", "alle-dossiers.html", rows=rows, year=year)
    if language == languages[0]:
        # GitHub Pages toont deze pagina op elk onbekend adres, ook onder `en/`. Relatieve links
        # kloppen daar niet, en de tekst staat er in elke taal.
        root = urlsplit(SITE_URL).path
        write("404.html", "404.html", root=root, others=[], translations=others)
    owners = _owners(everything)
    mentions = _mentions(everything, owners)
    regulations = _regulations(everything)
    amended_by = _incoming(everything, regulations, AMENDMENTS)
    grounded = _incoming(everything, regulations, GROUNDS)
    pooled = shared(everything, today)
    for number, regulation in pooled.items():
        write(
            f"regeling/{number}.html",
            "regeling.html",
            regulation=regulation,
            owner=regulations.get(number),
        )
    for record in everything:
        write(
            f"dossier/{record['id']}.html",
            "dossier.html",
            record=record,
            related=[
                (relation, owners.get(relation["target"]))
                for relation in record["relations"]
                if relation["kind"] in texts.RELATIONS
            ],
            mentions=mentions[record["id"]],
            grounds=_outgoing(record, regulations, GROUNDS),
            grounded=grounded[record["id"]],
            amends=_outgoing(record, regulations, AMENDMENTS),
            amended_by=amended_by[record["id"]],
            lapses=_outgoing(record, regulations, (LAPSES,)),
            shared=pooled,
            steps=figures.steps(record, today, translate),
            sectors=sectors[record["id"]],
            documents=_documents(original.records[record["id"]], record),
        )
    for old, new in dataset.meta["replaced"].items():
        if new in dataset.records and old not in dataset.records:
            write(f"dossier/{old}.html", "verplaatst.html", target=dataset.records[new])


def _listed(dataset: Dataset, today: str) -> Dataset:
    """Wat in de lijsten, tellingen, feeds en downloads hoort."""
    records = {k: r for k, r in dataset.records.items() if not figures.quiet(r, today)}
    return replace(dataset, records=records)


def address(language: Language, page: str) -> str:
    """Het voorkeursadres van een pagina. Het dashboard is ook zonder bestandsnaam te vinden."""
    return SITE_URL + language.folder + page.removesuffix("index.html")


def _sitemap(site: Path, languages: tuple[Language, ...], changed: dict[str, str]) -> str:
    """Elke pagina voor zoekmachines, zonder doorverwijzingen en de pagina voor onbekende adressen.

    Alleen van een dossier is bekend wanneer de inhoud veranderde.
    """
    lines = []
    for language in languages:
        folder = site / language.folder
        for path in sorted([*folder.glob("*.html"), *folder.glob("*/*.html")]):
            page = path.relative_to(folder).as_posix()
            # Vanuit de hoofdmap horen de pagina's van een andere taal er niet nog een keer bij.
            if any(page.startswith(other.folder) for other in languages if other.folder):
                continue
            if NO_INDEX in path.read_text("utf-8"):
                continue
            day = f"<lastmod>{changed[page]}</lastmod>" if page in changed else ""
            lines.append(f"<url><loc>{escape(address(language, page))}</loc>{day}</url>")
    return "\n".join(
        [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
            *lines,
            "</urlset>\n",
        ]
    )


def _local(moment: str) -> datetime:
    return datetime.fromisoformat(moment).astimezone(ZoneInfo("Europe/Amsterdam"))


def _sources(dataset: Dataset) -> list[dict]:
    """De toestand van elke bron, met tijdstippen in Nederlandse tijd."""
    found = []
    for source in dataset.sources.values():
        times = {
            name: _local(source[name]) if source.get(name) else None
            for name in ("last_attempt", "last_success", "last_structure_check", "data_from")
        }
        used = times["data_from"] or times["last_success"]
        if used and used > _local(dataset.meta["generated"]):
            used = None  # Uit een run die niet is opgeslagen; de echte datum is niet bekend.
        error = source["last_error"]
        found.append(
            source
            | times
            | {"data_from": used, "error_time": _local(error["time"]) if error else None}
        )
    return found


def _voorhang(state: dict) -> dict:
    """De voorhangzaken, met de datum van de lijst zelf. Leeg als er nog nooit een lijst was."""
    if not state.get("data_from"):
        return {"consultations": {}}
    times = _times(state)
    today = times["fetched"].date().isoformat()
    return {"consultations": figures.consultations(state["items"], today), **times}


def _times(state: dict) -> dict:
    return {
        "state": state,
        "fetched": _local(state["data_from"]),
        "attempt": _local(state["last_attempt"]),
    }


def _eu_rules(state: dict, owners: dict[str, dict], code: str, translate: Translate) -> dict:
    """De uitvoeringsregels van de EU per jaar, met de datum van de lijst zelf.

    Heeft LexScope een dossier over de basishandeling, dan gaat de link daarheen.
    """
    if not state.get("data_from"):
        return {"years": {}}

    def shown(item: dict) -> dict:
        titles = item["titles"]
        language = code if code in titles else next(iter(titles), code)
        title = titles.get(language, item["id"])
        url = item["url"].replace("/NL/", f"/{language.upper()}/", 1)
        return {"title": (without_opening(title, language)[0], language), "url": url}

    def base(item: dict) -> dict:
        owner = owners.get(item["id"])
        return shown(item) | ({"url": f"dossier/{owner['id']}.html"} if owner else {})

    times = _times(state)
    years = figures.starting(state["items"], times["fetched"].date().isoformat())
    return times | {
        "years": {
            year: [
                {
                    **shown(item),
                    "days": [(day, [translate(label) for label in labels]) for day, labels in days],
                    "bases": [base(found) for found in item["based_on"]],
                }
                for item, days in rows
            ]
            for year, rows in years.items()
        }
    }


def _owners(records: list[dict]) -> dict[str, dict]:
    """Zoek bij een Kamerstuk- of CELEX-nummer het dossier in LexScope."""
    return {
        number.partition(" ")[0]: record  # Zonder toevoeging, zoals "(R2193)" bij een rijkswet.
        for record in records
        for kind in ("kamerstuk", "celex")
        for number in record["identifiers"].get(kind, [])
    }


def _notified(records: list[dict]) -> Callable[[dict], dict | None]:
    """Zoek het dossier bij een Nederlandse melding.

    Alleen als jaar, nummer en datum van het Staatsblad overeenkomen. Een nummer zonder jaar of
    een melding zonder datum is niet zeker genoeg.
    """
    published = {
        (number, event["date"]): record
        for record in records
        for number in record["identifiers"].get("staatsblad", [])
        for event in record["events"]
        if event["kind"] == "gepubliceerd"
    }

    def find(relation: dict) -> dict | None:
        match = NOTIFIED.fullmatch(relation["note"])
        return published.get((f"stb-{match[1]}-{match[2]}", match[3])) if match else None

    return find


def _mentions(records: list[dict], owners: dict[str, dict]) -> dict[str, list]:
    """Per dossier de publicaties die het noemen: de omgekeerde richting van `related`."""
    found = defaultdict(list)
    for record in records:
        for relation in record["relations"]:
            owner = owners.get(relation["target"])
            if relation["kind"] == "genoemd-kamerstuk" and owner and owner is not record:
                found[owner["id"]].append((relation, record))
    return found


def _outgoing(record: dict, regulations: dict[str, dict], kinds: tuple[str, ...]) -> list[tuple]:
    """De relaties met andere regelingen, op naam, elk met het dossier van die regeling."""
    found = [relation for relation in record["relations"] if relation["kind"] in kinds]
    return [
        (relation, regulations.get(relation["target"]))
        for relation in sorted(found, key=lambda item: item["note"].lower())
    ]


def regulation_title(relation: dict) -> tuple[str, bool]:
    """De titel van de andere regeling, ingekort, en of het BWB die zelf bedacht (contract 4.3).

    De titel is leeg als de bron er geen geeft.
    """
    if relation["note"] == relation["target"]:
        return "", False
    title = relation["note"].removesuffix(EDITORIAL)
    return textwrap.shorten(title, TITLE_LENGTH, placeholder=" …"), title != relation["note"]


def _regulations(records: list[dict]) -> dict[str, dict]:
    """Zoek bij een regeling het dossier waarmee die is ingevoerd.

    Een dossier noemt elk BWB-nummer dat de publicatie zelf raakt. Alleen wat de publicatie niet
    wijzigt of intrekt, voert zij zelf in. Doen meer dossiers dat, dan is geen van beide zeker.
    """
    found = defaultdict(list)
    for record in records:
        touched = {
            relation["target"] for relation in record["relations"] if relation["kind"] in AMENDMENTS
        }
        for number in record["identifiers"].get("celex", []):
            found[number].append(record)
        for number in set(record["identifiers"].get("bwb", [])) - touched:
            found[number].append(record)
    return {number: owners[0] for number, owners in found.items() if len(owners) == 1}


def _incoming(
    records: list[dict], regulations: dict[str, dict], kinds: tuple[str, ...]
) -> dict[str, list]:
    """Per dossier de relaties die ernaar wijzen: de omgekeerde richting van `_outgoing`."""
    found = defaultdict(list)
    for record in records:
        for relation, owner in _outgoing(record, regulations, kinds):
            if owner and owner is not record:
                found[owner["id"]].append((relation, record))
    return found


def document_title(record: dict, document: dict) -> str:
    """De titel van een document, of leeg als die vooral de soort of het dossier herhaalt."""
    known = [texts.DOCUMENTS.get(document["kind"], document["kind"]), texts.KINDS[record["kind"]]]
    known += [record["title"], *record["alternative_titles"]]
    known += [number for numbers in record["identifiers"].values() for number in numbers]
    title = _clean(document["title"])
    words = _words(title)
    return title if len(words - _words(" ".join(known))) * 4 >= max(1, len(words)) else ""


def _documents(original: dict, record: dict) -> list[tuple[dict, str]]:
    """De documenten met hun titel. De brontekst bepaalt of die iets toevoegt, in elke taal."""
    pairs = zip(original["documents"], record["documents"], strict=True)
    shown = {
        document["id"]: _clean(document["title"])
        for source, document in pairs
        if document_title(original, source)
    }
    return [(item, shown.get(item["id"], "")) for item in _newest_first(record["documents"])]


def _words(text: str) -> set[str]:
    return set(WORD.findall(text.lower())) - FILLER


def _newest_first(documents: list[dict]) -> list[dict]:
    """Documenten zonder datum komen achteraan."""
    return sorted(documents, key=lambda item: (item["date"] or "", item["id"]), reverse=True)


def _json(path: Path, data: object) -> str:
    """Schrijf gegevens voor de browser en geef hun adres, met een kenmerk van de inhoud."""
    content = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
    path.write_bytes(content)
    return f"{path.name}?v={_mark(content)}"


def _mark(content: bytes) -> str:
    """Een kort kenmerk. Andere inhoud krijgt een ander adres, dat de browser nog niet bewaarde."""
    return hashlib.sha256(content).hexdigest()[:12]


def compact_script(text: str) -> str:
    return INDENT.sub("", COMMENT.sub("", text))


def compact_style(text: str) -> str:
    compact = STYLE_SPACE.sub(lambda found: found[1] or "", STYLE_COMMENT.sub("", text))
    # De laatste puntkomma van een regel hoeft niet.
    return STYLE_ZERO.sub("", compact.strip().replace(";}", "}"))


def _static(folder: Path, translate: Translate) -> str:
    """Kopieer de vaste bestanden en geef hun gezamenlijke kenmerk, dat ook in elke import komt."""
    shutil.copytree(HERE / "static", folder)
    for script in folder.glob("*.js"):
        script.write_text(compact_script(script.read_text("utf-8")), "utf-8")
    for style in folder.glob("*.css"):
        style.write_text(compact_style(style.read_text("utf-8")), "utf-8")
    for name, words in translated(texts.BROWSER, translate).items():
        content = json.dumps(words, ensure_ascii=False, separators=(",", ":"))
        (folder / f"teksten-{name}.js").write_text(f"export default {content};\n", "utf-8")
    mark = _mark(b"".join(path.read_bytes() for path in sorted(folder.iterdir())))
    for script in folder.glob("*.js"):
        text = IMPORTED.sub(rf'from "\1?v={mark}"', script.read_text("utf-8"))
        text = LATER.sub(rf'import("\1?v={mark}")', text)
        script.write_text(text, "utf-8")
    return mark


def _imports(folder: Path, name: str) -> list[str]:
    """Alle onderdelen die een script nodig heeft, ook die van die onderdelen zelf."""
    found = [name]
    for script in found:
        text = (folder / script).read_text("utf-8")
        links = [link.partition("?")[0].removeprefix("./") for link in IMPORTED.findall(text)]
        found += [link for link in dict.fromkeys(links) if link not in found]
    return found[1:]


def environment(
    language: Language = DUTCH,
    dutch: frozenset[str] = frozenset(),
    subjects: Mapping[str, str] | None = None,
) -> Environment:
    """In een sjabloon gaat een tekst via `_("…")` of `{% trans %}` langs `translate`.

    `dutch` zijn de teksten uit de gegevens die op een pagina in een andere taal Nederlands bleven.
    `subjects` geeft bij een Nederlands onderwerp de naam in die taal.
    """
    translate = language.translate

    def plural(one: str, many: str, count: int) -> str:
        return translate(one if count == 1 else many)

    def day(value: str) -> str:
        return written_date(value, months)

    def moment(value: datetime) -> str:
        return written % {"dag": day(value.date().isoformat()), "tijd": f"{value:%H:%M}"}

    def marked(text: str, source: str = "") -> str:
        """Tekst uit een bron, voor een schermlezer met de taal erbij als die afwijkt."""
        if (source or text) not in dutch:
            return text
        return Markup('<span lang="nl">{}</span>').format(text)

    def regulation(relation: dict, plain: bool = False) -> str:
        title, unofficial = regulation_title(relation)
        title = title if plain else marked(title, relation["note"])
        return title + (editorial if unofficial else "")

    def subject(name: str) -> str:
        name = (subjects or {}).get(name, name)
        return marked(subject_name(name), name)

    months, written = translate(texts.MONTHS).split(), translate(texts.MOMENT)
    editorial = translate(UNOFFICIAL_TITLE).removeprefix("{title}")
    engine = Environment(
        extensions=["jinja2.ext.i18n"],
        loader=FileSystemLoader(HERE / "templates"),
        autoescape=True,
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    engine.install_gettext_callables(translate, plural, newstyle=True)
    engine.filters.update(
        datum=day,
        tijdstip=moment,
        datums=lambda text: DAY.sub(lambda match: day(match[0]), text),
        duizendtallen=lambda value: _thousands(value, language),
        kort=lambda text: textwrap.shorten(text, TITLE_LENGTH, placeholder=" …"),
        korte_titel=short_title,
        lijsttitel=list_title,
        regelingtitel=regulation,
        hoofdletter=_capital,
        bron=marked,
        leesbaar=subject_name,
        onderwerp=subject,
        waaruit=lambda reasons: origin_of(reasons, translate, subject),
    )
    engine.globals.update(
        moments=MOMENTS,
        active=figures.ACTIVE,
        origins=translated(texts.ORIGINS, translate),
        phase_names=translated(texts.PHASES, translate),
        identifier_names=translated(texts.IDENTIFIERS, translate),
        relation_names=translated(texts.RELATIONS, translate),
        document_names={
            name: translate(short)
            for kind, short in texts.DOCUMENTS.items()
            for name in (kind, translate(kind))
        },
        source_names=translated(texts.SOURCES, translate),
        statuses=translated(texts.STATUSES, translate),
        status_notes=translated(texts.STATUS_NOTES, translate),
    )
    return engine


def subject_name(subject: str) -> str:
    """Een onderwerp zoals een lezer het verwacht, zoals "Verkeer: Weg"."""
    return subject.replace(sector_table.DIVIDER, ": ")


def origin_of(
    reasons: tuple[sector_table.Reason, ...], translate: Translate, named: Callable[[str], str]
) -> Markup:
    """In woorden uit welke officiële onderwerpen een sector volgt."""
    found = [
        escape(translate(texts.SECTOR_REASONS[reason.kind])) % {"naam": named(reason.name)}
        for reason in reasons
    ]
    # Twee Nederlandse onderwerpen kunnen in het Engels hetzelfde heten, zoals "Waste".
    *others, last = dict.fromkeys(found)
    if not others:
        return last
    end = escape(translate(texts.LIST_END))
    return end % {"eerdere": Markup(", ").join(others), "laatste": last}


def _thousands(value: int, language: Language) -> str:
    return f"{value:,}".replace(",", language.thousands)


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]


def dutch_date(day: str) -> str:
    return written_date(day, texts.MONTHS.split())


def written_date(day: str, months: list[str]) -> str:
    value = date.fromisoformat(day[:10])
    return f"{value.day} {months[value.month - 1]} {value.year}"


def short_title(record: dict) -> str:
    """De citeertitel van een Nederlandse wet, anders de volledige titel.

    Het Staatsblad zet soms haakjes en een administratief nummer in de titel. Die laten we weg.
    """
    names = record["alternative_titles"] if record["origin"] == "nl" else []
    names = [name for name in names if CITED.search(name) and not UNFINISHED.search(name)]
    return min((_clean(name) for name in [record["title"], *names]), key=len)


def list_title(record: dict) -> str:
    """De korte titel, bij de EU zonder instelling en datum, en afgekapt op een heel woord."""
    title = short_title(record)
    if record["origin"] == "eu":
        title, _ = without_opening(title, record["language"])
    return textwrap.shorten(title, TITLE_LENGTH, placeholder=search.CUT)


def _clean(title: str) -> str:
    text = KETEN_ID.sub("", title).strip()
    inner = re.fullmatch(r"\(([^()]+)\)", text)
    return (inner[1] if inner else text) or title


def main() -> None:
    parser = argparse.ArgumentParser(description="Maak de website uit de dataset.")
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    options = parser.parse_args()
    build(files.read(options.data), options.out)


if __name__ == "__main__":
    main()
