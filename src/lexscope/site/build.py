"""Maak de website uit de dataset.

Gebruik: python -m lexscope.site.build --data dataset --out build/site
"""

import argparse
import json
import re
import shutil
import textwrap
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from lexscope.model import Phase
from lexscope.normalize import BWB, CELLAR, STAATSBLAD, TWEEDE_KAMER
from lexscope.site import exports, figures, search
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
MONTHS = (
    "januari februari maart april mei juni juli augustus september oktober november december"
).split()
ORIGINS = {"nl": "Nederland", "eu": "Europese Unie"}
KIND_NAMES = {
    "wet": "Wet",
    "rijkswet": "Rijkswet",
    "amvb": "AMvB",
    "rijks-amvb": "Rijks-AMvB",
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
# De Tweede Kamer gebruikt een paar soortnamen met alle varianten erin.
DOCUMENTS = {
    "Nota n.a.v. het (nader/tweede nader/enz.) verslag": "Nota naar aanleiding van een verslag",
    "Verslag (initiatief)wetsvoorstel (nader)": "Verslag van een commissie",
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
    STAATSBLAD: "Staatsblad",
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
    rows = search.index(records, today, short_title, list_title)
    environment = _environment()
    environment.globals.update(
        updated=moment,
        last_run=last_run,
        blocked=last_run > moment,
        origins=ORIGINS,
        kinds=KIND_NAMES,
        source_names=SOURCE_NAMES,
        since=dataset.meta["since"],
        total=_thousands(len(records)),
        today=today,
        is_ahead=figures.is_ahead,
    )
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
        "tijdlijn.html": _filters(rows),
        "dossiers.html": _filters(rows)
        | {
            "years": sorted({row["jaar"] for row in rows} - {""}, reverse=True),
            "effects": figures.EFFECTS,
            "lists": [(key, f"{name}: {note}") for key, (name, note) in figures.FIGURES.items()],
        },
        "alle-dossiers.html": {"rows": rows},
        "bronnen.html": {"sources": sources},
        "over.html": {"sources": sources, "days": figures.RECENT_DAYS},
    }
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(HERE / "static", out / "static")
    (out / "dossier").mkdir()

    def write(path: str, template: str, **context) -> None:
        root = "../" * path.count("/")
        html = environment.get_template(template).render(page=path, root=root, **context)
        (out / path).write_text(html, "utf-8")

    for name, context in pages.items():
        write(name, name, **context)
    owners = _owners(records)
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
            steps=figures.steps(record, today),
            documents=_newest_first(record["documents"]),
        )
    for old, new in dataset.meta["replaced"].items():
        if new in dataset.records and old not in dataset.records:
            write(f"dossier/{old}.html", "verplaatst.html", target=dataset.records[new])
    _json(out / "zoekindex.json", rows)
    _json(out / "tijdlijn.json", search.timeline(records))
    exports.write(out, dataset, moment=moment, short_title=short_title)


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


def _filters(rows: list[dict]) -> dict:
    """Fasen en typen die voorkomen, in de volgorde van het gegevensmodel.

    Fasen waar het dashboard naar verwijst, staan er altijd bij: anders toont een link bij het
    cijfer 0 alle dossiers.
    """
    found = {row["fase"] for row in rows} | figures.ACTIVE
    types = {row["type"] for row in rows}
    return {
        "phases": [str(phase) for phase in Phase if phase in found],
        "types": {kind: name for kind, name in KIND_NAMES.items() if kind in types},
    }


def _owners(records: list[dict]) -> dict[str, dict]:
    """Zoek bij een Kamerstuk- of CELEX-nummer het dossier in LexScope."""
    return {
        number.partition(" ")[0]: record  # Zonder toevoeging, zoals "(R2193)" bij een rijkswet.
        for record in records
        for kind in ("kamerstuk", "celex")
        for number in record["identifiers"].get(kind, [])
    }


def _newest_first(documents: list[dict]) -> list[dict]:
    """Documenten zonder datum komen achteraan."""
    return sorted(documents, key=lambda item: (item["date"] or "", item["id"]), reverse=True)


def _json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), "utf-8")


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
        korte_titel=short_title,
        lijsttitel=list_title,
        hoofdletter=_capital,
    )
    environment.globals.update(
        identifier_names=IDENTIFIERS,
        relation_names=RELATIONS,
        document_names=DOCUMENTS,
        moments=MOMENTS,
        status_notes=STATUS_NOTES,
    )
    return environment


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
