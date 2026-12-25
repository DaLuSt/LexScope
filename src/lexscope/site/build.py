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
from collections.abc import Callable
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from lexscope.model import Phase
from lexscope.normalize import BUDGET, BWB, CELLAR, LAPSES, STAATSBLAD, TWEEDE_KAMER
from lexscope.site import exports, figures, search
from lexscope.site import sectors as sector_table
from lexscope.site.address import SITE_URL
from lexscope.site.regulations import AMENDMENTS, GROUNDS, shared
from lexscope.site.size import IMPORTED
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
MONTHS = (
    "januari februari maart april mei juni juli augustus september oktober november december"
).split()
ORIGINS = {"nl": "Nederland", "eu": "Europese Unie"}
KIND_NAMES = {
    "wet": "Wet",
    "rijkswet": "Rijkswet",
    "amvb": "AMvB",
    "rijks-amvb": "Rijks-AMvB",
    BUDGET: "Begrotingswet",
    "verordening": "Verordening",
    "richtlijn": "Richtlijn",
}
IDENTIFIERS = {
    "kamerstuk": "Kamerstuk",
    "zaak": "Zaak Tweede Kamer",
    "staatsblad": "Staatsblad",
    "bwb": "Regeling in het Basiswettenbestand",
    "procedure": "Procedure",
    "com": "COM-nummer",
    "celex": "CELEX-nummer",
}
RELATIONS = {
    "genoemd-kamerstuk": "Noemt Kamerstuk",
    "vastgesteld-voorstel": "Komt voort uit voorstel",
}
EDITORIAL = " (redactionele titel)"  # Een titel van het BWB zelf, zie contract 4.3.
# De Tweede Kamer gebruikt een paar soortnamen met alle varianten erin.
DOCUMENTS = {
    "Nota n.a.v. het (nader/tweede nader/enz.) verslag": "Nota naar aanleiding van een verslag",
    "Verslag (initiatief)wetsvoorstel (nader)": "Verslag van een commissie",
}
# Woorden die een documenttitel niet anders maken dan de soort en de titel van het dossier.
FILLER = {
    *"aan bij d de dd den der door een en het houdende in inzake met naar nr of om op".split(),
    *"over s t te ter tot van voor".split(),
    *MONTHS,
}
# Deze fasen horen bij één moment. Alle andere duren voort "sinds" een datum.
MOMENTS = {
    *(Phase.SUBMITTED, Phase.TK_ADOPTED, Phase.EK_DECIDED, Phase.EK_ADOPTED),
    *(Phase.REJECTED, Phase.ENDED),
    *(Phase.ADOPTED, Phase.WITHDRAWN, Phase.PUBLISHED),
}
STATUS_NOTES = {
    "in orde": "Het laatste antwoord was bruikbaar.",
    "storing": "De bron was niet bereikbaar of gaf een onbruikbaar antwoord.",
    "afwijking": "Het antwoord week te veel af van de vorige keer en is niet overgenomen.",
    "overgeslagen": "Niet opgehaald, omdat een andere bron uitviel die hiervoor nodig is.",
}
SOURCE_NAMES = {
    TWEEDE_KAMER: "Tweede Kamer",
    STAATSBLAD: "Officiële publicaties",
    BWB: "Basiswettenbestand",
    CELLAR: "EUR-Lex",
}


def build(dataset: Dataset, out: Path) -> None:
    """Schrijf de hele website naar `out`. Wat daar stond, verdwijnt."""
    moment = _local(dataset.meta["generated"])
    today = moment.date().isoformat()
    records = list(dataset.records.values())
    sources = _sources(dataset)
    last_run = max((source["last_attempt"] for source in sources), default=moment)
    table = sector_table.load()
    sectors = {record["id"]: table.assign(record) for record in records}
    division = sector_table.overview(figures.counted(records), table)
    rows = search.index(records, today, short_title, list_title, sectors)
    environment = _environment()
    environment.globals.update(
        updated=moment,
        last_run=last_run,
        blocked=last_run > moment,
        origins=ORIGINS,
        kinds=KIND_NAMES,
        source_names=SOURCE_NAMES,
        since=dataset.meta["since"],
        total=_thousands(len(figures.counted(records))),
        today=today,
        is_ahead=figures.is_ahead,
        notified=_notified(records),
        voorhang=bool(dataset.voorhang.get("data_from")),
        sector_totals=division["totals"],
        sector_unknown=division["without"],
    )
    sector_names = table.names | {"onbekend": "Geen sector bekend"}
    choices = {"phases": list(Phase), "types": KIND_NAMES}
    countable = {kind: name for kind, name in KIND_NAMES.items() if kind != BUDGET}
    pages = {
        "index.html": {
            "figures": figures.key_figures(records, today),
            "recent": figures.recent(records, today)[:LIST_SIZE],
            "upcoming": figures.upcoming(records, today)[:LIST_SIZE],
            "phases": figures.phases(records),
            "comparison": figures.kinds(records, today),
            "failing": [source for source in sources if source["status"] != "in orde"],
        },
        "nieuw.html": {
            "new": figures.new(records, today),
            "recent": figures.recent(records, today, NEWS_DAYS),
            "days": NEWS_DAYS,
        },
        "tijdlijn.html": choices | {"types": countable},
        "dossiers.html": choices
        | {
            "years": sorted({row["jaar"] for row in rows} - {""}, reverse=True),
            "effects": figures.EFFECTS,
            "sectors": division["sectors"],
            "sector_names": sector_names,
            "lists": [(key, f"{name}: {note}") for key, (name, note) in figures.FIGURES.items()],
        },
        "mijn.html": {
            "sectors": division["sectors"],
            "sector_names": sector_names,
            "types": countable,
            "days": figures.RECENT_DAYS,
            "from": (moment.date() - timedelta(days=figures.RECENT_DAYS)).isoformat(),
        },
        "alle-dossiers.html": {"rows": rows, "sector_names": table.names},
        "omzetting.html": {"groups": figures.transposition(records, today)},
        "voorhang.html": _voorhang(dataset.voorhang),
        "sectoren.html": {
            "sectors": division["sectors"],
            "unmatched": division["unmatched"],
            "by_keyword": [
                name
                for key, name in table.names.items()
                if any(key in rule["sectoren"] for rule in table.keywords.values())
            ],
        },
        "bronnen.html": {"sources": sources},
        "over.html": {"sources": sources, "days": figures.RECENT_DAYS},
    }
    if out.exists():
        shutil.rmtree(out)
    environment.globals["version"] = _static(out / "static")
    (out / "dossier").mkdir()
    (out / "regeling").mkdir()
    exports.write(out, dataset, moment=moment, short_title=short_title, sectors=sectors)
    index = _json(out / "zoekindex.json", rows)
    timeline = _json(out / "tijdlijn.json", search.timeline(records))
    # Hieraan ziet de browser of het bestand bij deze pagina hoort.
    export = _mark((out / "export/dossiers.csv").read_bytes())
    pages["dossiers.html"] |= {"index": index, "export": export}
    for name in ("tijdlijn.html", "mijn.html"):
        pages[name] |= {"index": index, "timeline": timeline}

    def write(path: str, template: str, root: str | None = None, **context) -> None:
        if root is None:
            root = "../" * path.count("/")
        html = environment.get_template(template).render(page=path, root=root, **context)
        (out / path).write_text(html, "utf-8")

    for name, context in pages.items():
        write(name, name, **context)
    # GitHub Pages toont deze pagina op elk onbekend adres, dus relatieve links kloppen daar niet.
    write("404.html", "404.html", root=urlsplit(SITE_URL).path)
    owners = _owners(records)
    mentions = _mentions(records, owners)
    regulations = _regulations(records)
    amended_by = _incoming(records, regulations, AMENDMENTS)
    grounded = _incoming(records, regulations, GROUNDS)
    pooled = shared(records, today)
    for number, regulation in pooled.items():
        write(
            f"regeling/{number}.html",
            "regeling.html",
            regulation=regulation,
            owner=regulations.get(number),
        )
    for record in records:
        write(
            f"dossier/{record['id']}.html",
            "dossier.html",
            record=record,
            related=[
                (relation, owners.get(relation["target"]))
                for relation in record["relations"]
                if relation["kind"] in RELATIONS
            ],
            mentions=mentions[record["id"]],
            grounds=_outgoing(record, regulations, GROUNDS),
            grounded=grounded[record["id"]],
            amends=_outgoing(record, regulations, AMENDMENTS),
            amended_by=amended_by[record["id"]],
            lapses=_outgoing(record, regulations, (LAPSES,)),
            shared=pooled,
            steps=figures.steps(record, today),
            sectors=sectors[record["id"]],
            documents=[
                (document, document_title(record, document))
                for document in _newest_first(record["documents"])
            ],
        )
    for old, new in dataset.meta["replaced"].items():
        if new in dataset.records and old not in dataset.records:
            write(f"dossier/{old}.html", "verplaatst.html", target=dataset.records[new])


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
    fetched = _local(state["data_from"])
    return {
        "consultations": figures.consultations(state["items"], fetched.date().isoformat()),
        "state": state,
        "fetched": fetched,
        "attempt": _local(state["last_attempt"]),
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


def regulation_title(relation: dict) -> str:
    """De titel van de andere regeling, ingekort, of leeg als de bron er geen geeft."""
    if relation["note"] == relation["target"]:
        return ""
    title = relation["note"].removesuffix(EDITORIAL)
    mark = EDITORIAL if title != relation["note"] else ""
    return textwrap.shorten(title, TITLE_LENGTH, placeholder=" …") + mark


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
    known = [DOCUMENTS.get(document["kind"], document["kind"]), KIND_NAMES[record["kind"]]]
    known += [record["title"], *record["alternative_titles"]]
    known += [number for numbers in record["identifiers"].values() for number in numbers]
    title = _clean(document["title"])
    words = _words(title)
    return title if len(words - _words(" ".join(known))) * 4 >= max(1, len(words)) else ""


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


def _static(folder: Path) -> str:
    """Kopieer de vaste bestanden en geef hun gezamenlijke kenmerk, dat ook in elke import komt."""
    shutil.copytree(HERE / "static", folder)
    mark = _mark(b"".join(path.read_bytes() for path in sorted(folder.iterdir())))
    for script in folder.glob("*.js"):
        text = IMPORTED.sub(rf'from "\1?v={mark}"', script.read_text("utf-8"))
        script.write_text(text, "utf-8")
    return mark


def _environment() -> Environment:
    environment = Environment(
        loader=FileSystemLoader(HERE / "templates"),
        autoescape=True,
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    environment.filters.update(
        datum=dutch_date,
        tijdstip=lambda moment: f"{dutch_date(moment.date().isoformat())}, {moment:%H:%M} uur",
        datums=lambda text: DAY.sub(lambda match: dutch_date(match[0]), text),
        duizendtallen=_thousands,
        kort=lambda text: textwrap.shorten(text, TITLE_LENGTH, placeholder=" …"),
        korte_titel=short_title,
        lijsttitel=list_title,
        regelingtitel=regulation_title,
        hoofdletter=_capital,
        onderwerp=subject_name,
        waaruit=origin_of,
    )
    environment.globals.update(
        identifier_names=IDENTIFIERS,
        relation_names=RELATIONS,
        document_names=DOCUMENTS,
        moments=MOMENTS,
        active=figures.ACTIVE,
        status_notes=STATUS_NOTES,
    )
    return environment


def subject_name(subject: str) -> str:
    """Een onderwerp zoals een lezer het verwacht, zoals "Verkeer: Weg"."""
    return subject.replace(sector_table.DIVIDER, ": ")


def origin_of(reasons: tuple[sector_table.Reason, ...]) -> str:
    """In woorden uit welke officiële onderwerpen een sector volgt."""
    kinds = {sector_table.SUBJECT: "het onderwerp", sector_table.KEYWORD: "het EuroVoc-trefwoord"}
    *others, last = [f"{kinds[reason.kind]} “{subject_name(reason.name)}”" for reason in reasons]
    return " en ".join([", ".join(others), last] if others else [last])


def _thousands(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]


def dutch_date(day: str) -> str:
    value = date.fromisoformat(day[:10])
    return f"{value.day} {MONTHS[value.month - 1]} {value.year}"


def short_title(record: dict) -> str:
    """De citeertitel van een Nederlandse wet, anders de volledige titel.

    Het Staatsblad zet soms haakjes en een administratief nummer in de titel. Die laten we weg.
    """
    names = record["alternative_titles"] if record["origin"] == "nl" else []
    names = [name for name in names if CITED.search(name) and not UNFINISHED.search(name)]
    return min((_clean(name) for name in [record["title"], *names]), key=len)


def list_title(record: dict) -> str:
    """De korte titel, voor lijsten afgekapt op een heel woord."""
    return textwrap.shorten(short_title(record), TITLE_LENGTH, placeholder=" …")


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
