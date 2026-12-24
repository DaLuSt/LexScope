"""Maak de website uit de dataset.

Gebruik: python -m lexscope.site.build --data dataset --out build/site
"""

import argparse
import re
import shutil
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from lexscope.normalize import BWB, CELLAR, STAATSBLAD, TWEEDE_KAMER
from lexscope.site import figures
from lexscope.store import files
from lexscope.store.files import Dataset

HERE = Path(__file__).parent
LIST_SIZE = 10
# Alternatieve titels zijn soms losse trefwoorden, zoals "Alcoholmeter".
CITED = re.compile(r"(wet|wetboek|besluit)\b", re.IGNORECASE)
UNFINISHED = re.compile(r"\.\.|#")  # Zoals "Spoorwegwet 20.."
KETEN_ID = re.compile(r"\s*[\[(]\s*(Keten[ -]?ID[^\])]*|WGK\d+)[\])]", re.IGNORECASE)
MONTHS = (
    "januari februari maart april mei juni juli augustus september oktober november december"
).split()
ORIGINS = {"nl": "Nederland", "eu": "Europese Unie"}
SOURCE_NAMES = {
    TWEEDE_KAMER: "Tweede Kamer",
    STAATSBLAD: "Staatsblad",
    BWB: "Basiswettenbestand",
    CELLAR: "EUR-Lex",
}


def build(dataset: Dataset, out: Path) -> None:
    """Schrijf de hele website naar `out`. Wat daar stond, verdwijnt."""
    moment = datetime.fromisoformat(dataset.meta["generated"]).astimezone(
        ZoneInfo("Europe/Amsterdam")
    )
    today = moment.date().isoformat()
    records = list(dataset.records.values())
    environment = _environment()
    environment.globals.update(
        updated=f"{dutch_date(today)}, {moment:%H:%M} uur",
        updated_iso=moment.isoformat(),
        origins=ORIGINS,
        source_names=SOURCE_NAMES,
        since=dataset.meta["since"],
        total=f"{len(records):,}".replace(",", "."),
    )
    pages = {
        "index.html": {
            "figures": figures.key_figures(records, today),
            "recent": figures.recent(records, today)[:LIST_SIZE],
            "upcoming": figures.upcoming(records, today)[:LIST_SIZE],
            "phases": figures.phases(records),
            "kinds": figures.kinds(records, today),
            "failing": [s for s in dataset.sources.values() if s["status"] != "in orde"],
        },
        "over.html": {"sources": dataset.sources.values()},
    }
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(HERE / "static", out / "static")
    for name, context in pages.items():
        html = environment.get_template(name).render(page=name, **context)
        (out / name).write_text(html, "utf-8")


def _environment() -> Environment:
    environment = Environment(
        loader=FileSystemLoader(HERE / "templates"),
        autoescape=True,
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    environment.filters.update(datum=dutch_date, korte_titel=short_title)
    return environment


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
