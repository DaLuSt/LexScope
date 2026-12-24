"""Zoek dode links naar de officiële bronnen, langzaam en volgens hun robots.txt.

Gebruik: python -m lexscope.monitor.links --data map --signals bestand
Afsluitcode: 0 is geen dode links gevonden, 3 is wel. Elke andere code is een programmafout.
"""

import argparse
import http.client
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

from lexscope.http import USER_AGENT
from lexscope.monitor import signals
from lexscope.monitor.signals import Signal
from lexscope.normalize import CELLAR, STAATSBLAD, TWEEDE_KAMER
from lexscope.store import files

HOSTS = {
    "www.tweedekamer.nl": TWEEDE_KAMER,
    "zoek.officielebekendmakingen.nl": STAATSBLAD,
    "eur-lex.europa.eu": CELLAR,
}
DEAD = {404, 410}
MAX_UNKNOWN = 5  # Na zoveel onbruikbare antwoorden op rij stoppen we bij deze website.
MAX_SECONDS = 40 * 60  # Per website, zodat de taak in GitHub Actions op tijd klaar is.


@dataclass
class Result:
    host: str
    links: int
    good: int = 0
    dead: list[str] = field(default_factory=list)
    note: str = ""  # Reden waarom de ronde niet is afgemaakt.

    def signal(self) -> Signal | None:
        """Zonder dode links is een probleem voorbij, maar alleen na een hele ronde.

        Links die niet vast te stellen zijn, houden een issue dus niet open.
        """
        if self.dead or (self.good and not self.note):
            return Signal(HOSTS[self.host], "links", bool(self.dead), "\n".join(self.dead))
        return None


class _Redirects(urllib.request.HTTPRedirectHandler):
    """Volg een doorverwijzing alleen binnen dezelfde website en als robots.txt dat toestaat."""

    def __init__(self, robots: RobotFileParser) -> None:
        self.robots = robots

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parts = urlsplit(newurl)
        same_site = (parts.scheme, parts.netloc) == ("https", req.host)
        if not same_site or not self.robots.can_fetch(USER_AGENT, newurl):
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def check_host(
    host: str, urls: dict[str, str], *, open_url=None, sleep=time.sleep, clock=time.monotonic
) -> Result:
    """Controleer de links van één website. `urls` geeft per dossier het adres."""
    robots = RobotFileParser()
    open_url = open_url or urllib.request.build_opener(_Redirects(robots)).open
    result = Result(host, len(urls))
    end = clock() + MAX_SECONDS

    status, body = _get(f"https://{host}/robots.txt", open_url, 500_000)
    if status != 200 and status not in DEAD:
        result.note = f"robots.txt niet op te halen ({status})"
        return result
    robots.parse(body.decode("utf-8", "replace").splitlines())
    delay = max(1, float(robots.crawl_delay(USER_AGENT) or 0))

    unknown = 0
    for dossier, url in urls.items():
        if not robots.can_fetch(USER_AGENT, url):
            continue
        if clock() > end:
            result.note = "gestopt: het duurt te lang"
            break
        sleep(delay)
        status, _ = _get(url, open_url)
        unknown = 0 if status == 200 or status in DEAD else unknown + 1
        if status == 200:
            result.good += 1
        elif status in DEAD:
            result.dead.append(f"{dossier}: {url} (HTTP {status})")
        elif unknown == MAX_UNKNOWN:
            result.note = f"gestopt na {unknown} onbruikbare antwoorden op rij ({status})"
            break
    return result


def rotate(urls: dict[str, str], week: int) -> dict[str, str]:
    """Begin elke week verderop, zodat na een voortijdige stop ook de rest aan de beurt komt."""
    items = list(urls.items())
    start = len(items) * week // 54
    return dict(items[start:] + items[:start])


def _get(url: str, open_url, max_bytes: int = 0) -> tuple[int, bytes]:
    """Geef de HTTP-status en het begin van het antwoord. Status 0 is geen antwoord."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with open_url(request, timeout=30) as response:
            return response.status, response.read(max_bytes)
    except urllib.error.HTTPError as exc:
        exc.close()
        return exc.code, b""
    except (OSError, http.client.HTTPException):
        return 0, b""


def main() -> int:
    parser = argparse.ArgumentParser(description="Zoek dode links in de dossiers.")
    parser.add_argument("--data", type=Path, required=True, help="map met de dataset")
    parser.add_argument("--signals", type=Path, required=True, help="bestand voor de signalen")
    options = parser.parse_args()
    records = files.read(options.data).records
    groups = {
        host: {k: r["url"] for k, r in records.items() if r["url"].startswith(f"https://{host}/")}
        for host in HOSTS
    }
    week = datetime.now(UTC).isocalendar().week
    with ThreadPoolExecutor() as pool:
        futures = [
            pool.submit(check_host, host, rotate(urls, week))
            for host, urls in groups.items()
            if urls
        ]
        results = [future.result() for future in futures]
    for result in results:
        checked = result.good + len(result.dead)
        print(f"{result.host}: {checked} van {result.links} vastgesteld, {len(result.dead)} dood")
        for line in filter(None, [result.note, *result.dead]):
            print(" ".join(line.split()))
    found = [signal for result in results if (signal := result.signal())]
    signals.write(options.signals, found)
    return 3 if any(result.dead for result in results) else 0


if __name__ == "__main__":
    sys.exit(main())
