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
LOADED = re.compile(r'\bdata-([\w-]+)="([^"]+[.]json[^"]*)"')
ON_SEARCH = "zoektekst"  # Zo eindigt de naam van een bestand dat er pas bij komt als iemand zoekt.
ON_OLDER = "ouder-"  # Zo begint die van een bestand met oudere dossiers, pas geladen op verzoek.
# Achter een pagina in de meting: met alles wat zoeken ophaalt, en ook nog met de oudere dossiers.
SEARCHING = "?q="
OLDER = "?ouder=ja"
YEAR = re.compile(r"-\d{4}$")  # Een pagina per jaar heeft de grens van de pagina zonder jaar.


def fetched(site: Path, page: str, *, searching: bool = False, older: bool = False) -> set[str]:
    """De pagina zelf en alles wat ze ophaalt, zonder het pictogram."""
    found = {page}
    start = SITE_URL + page
    html = (site / page).read_text("utf-8")
    data = [
        link
        for name, link in LOADED.findall(html)
        if (searching or not name.endswith(ON_SEARCH)) and (older or not name.startswith(ON_OLDER))
    ]
    links = [urljoin(start, link) for link in (*IN_HTML.findall(html), *data)]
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
    """Per pagina het aantal bytes bij het openen, elk bestand apart gecomprimeerd.

    Haalt een pagina bij een zoekvraag meer op, dan staat het totaal er ook, met `SEARCHING`. Kan
    ze ook oudere dossiers tonen, dan staat het totaal van alles er met `OLDER`.
    """
    pages = [path.relative_to(site).as_posix() for path in sorted(site.rglob("*.html"))]
    files = {}
    for page in pages:
        files[page] = fetched(site, page)
        if (searching := fetched(site, page, searching=True)) != files[page]:
            files[page + SEARCHING] = searching
        if (everything := fetched(site, page, searching=True, older=True)) != searching:
            files[page + OLDER] = everything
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
            name, asked, _ = name.partition("?")
            kind = YEAR.sub("", Path(name).stem)
            label = page.partition("?")[0]
            if page.endswith(SEARCHING):
                rows.append((page, f"{kind}-zoeken", f"{label} met zoeken"))
            elif asked:
                also = "zoeken en " if label + SEARCHING in sizes else ""
                rows.append((page, f"{kind}-ouder", f"{label} met {also}oudere dossiers"))
            else:
                rows.append((page, kind, page))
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
