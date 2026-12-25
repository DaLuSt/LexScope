"""Verzamel elke vaste tekst van de website, met de plek waar die staat.

Gebruik: python -m lexscope.site.keys > teksten.csv

Namen uit de bronnen en de vaste zinnen in de dossiers staan er niet bij.
"""

import csv
import re
import sys
from collections.abc import Iterator

from lexscope.site import sectors, texts
from lexscope.site.build import environment

PLACEHOLDER = re.compile(r"%\((\w+)\)s")


def collect() -> dict[str, list[str]]:
    """De teksten, elk met alle plekken: een sjabloon met regelnummer, of een naam in een tabel."""
    found: dict[str, list[str]] = {}
    for place, text in (*_templates(), *_tables()):
        found.setdefault(text, []).append(place)
    return found


def _templates() -> Iterator[tuple[str, str]]:
    engine = environment()
    for name in engine.list_templates():
        source, _, _ = engine.loader.get_source(engine, name)
        for line, _, message in engine.extract_translations(source):
            # Een enkelvoud en een meervoud zijn samen één bericht.
            for text in message if isinstance(message, tuple) else (message,):
                if text:
                    yield f"templates/{name}:{line}", text


def _tables() -> Iterator[tuple[str, str]]:
    for name, value in vars(texts).items():
        if name.isupper():
            yield from _named(f"texts.py: {name}", value)
    yield from _named("sectoren.toml", sectors.load().names)


def _named(place: str, value: str | tuple | dict) -> Iterator[tuple[str, str]]:
    if isinstance(value, str):
        yield place, value
    else:
        for key, item in value.items() if isinstance(value, dict) else enumerate(value, 1):
            yield from _named(f"{place}.{key}", item)


def main() -> None:
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(("sleutel", "plek", "invulplekken"))
    for text, places in collect().items():
        writer.writerow((text, " | ".join(places), " ".join(PLACEHOLDER.findall(text))))


if __name__ == "__main__":
    main()
