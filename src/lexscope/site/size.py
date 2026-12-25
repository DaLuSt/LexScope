"""Meet hoeveel een bezoeker per pagina ophaalt en waarschuw boven een grens.

Gebruik: python -m lexscope.site.size --site build/site

Een waarschuwing is een regel die GitHub Actions bij de run toont. De code is altijd 0.
"""

import argparse
import gzip
import re
from collections import defaultdict
from pathlib import Path
from urllib.parse import urljoin

from lexscope import config
from lexscope.site.address import SITE_URL

# Bij het openen haalt de browser niets anders op dan dit; een browsertest vergelijkt dat.
IN_HTML = re.compile(r'<(?:script|link rel="stylesheet")[^>]* (?:src|href)="([^"]+)"')
IMPORTED = re.compile(r'\bfrom "([^"]+)"')
LOADED = re.compile(r'\bdata-\w+="([^"]+[.]json[^"]*)"')


def fetched(site: Path, page: str) -> set[str]:
    """De pagina zelf en alles wat ze ophaalt, zonder het pictogram."""
    found = {page}
    start = SITE_URL + page
    html = (site / page).read_text("utf-8")
    links = [urljoin(start, link) for link in (*IN_HTML.findall(html), *LOADED.findall(html))]
    while links:
        link = links.pop()
        name = link.removeprefix(SITE_URL).partition("?")[0]  # Zonder kenmerk van de inhoud.
        if name in found:
            continue
        found.add(name)
        if name.endswith(".js"):
            script = (site / name).read_text("utf-8")
            links += [urljoin(link, other) for other in IMPORTED.findall(script)]
    return found


def measure(site: Path) -> dict[str, int]:
    """Per pagina het aantal bytes, elk bestand apart gecomprimeerd."""
    pages = [path.relative_to(site).as_posix() for path in sorted(site.rglob("*.html"))]
    files = {page: fetched(site, page) for page in pages}
    sizes = {
        name: len(gzip.compress((site / name).read_bytes(), mtime=0))
        for name in set().union(*files.values())
    }
    return {page: sum(sizes[name] for name in names) for page, names in files.items()}


def report(site: Path, limits: dict[str, int]) -> list[str]:
    """Eén regel per pagina, en voor elke map met pagina's alleen de grootste.

    Een Engelse pagina heeft dezelfde grens als de Nederlandse.
    """
    sizes = measure(site)
    folders = defaultdict(list)
    rows = []
    for page in sizes:
        folder, _, name = page.rpartition("/")
        if folder in ("", "en"):
            rows.append((page, Path(name).stem, page))
        else:
            folders[folder].append(page)
    for folder, pages in folders.items():
        largest = max(pages, key=sizes.__getitem__)
        label = f"{largest}, de grootste van {len(pages)} pagina's,"
        rows.append((largest, folder.removeprefix("en/"), label))
    lines, warnings = [], []
    for page, kind, label in rows:
        limit = limits.get(kind, limits["other"])
        amount = f"{sizes[page] / 1000:.1f}".replace(".", ",")
        lines.append(f"{label} haalt {amount} kB op (grens: {limit} kB).")
        if sizes[page] > limit * 1000:
            text = f"{label} haalt {amount} kB op, meer dan de grens van {limit} kB in config.toml."
            warnings.append(f"::warning title=Pagina te groot::{text}")
    return lines + warnings


def main() -> None:
    parser = argparse.ArgumentParser(description="Meet de omvang van de website.")
    parser.add_argument("--site", type=Path, required=True)
    parser.add_argument("--config", type=Path, default=Path("config.toml"))
    options = parser.parse_args()
    print(*report(options.site, config.load(options.config).page_size), sep="\n")


if __name__ == "__main__":
    main()
