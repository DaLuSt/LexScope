"""Ophalen van brongegevens: alleen https, bekende hosts en een begrensde omvang."""

import time
import urllib.error
import urllib.parse
import urllib.request

import urllib3

ALLOWED_HOSTS = frozenset(
    {
        "gegevensmagazijn.tweedekamer.nl",
        "repository.overheid.nl",
        "zoekservice.overheid.nl",
        "repository.officiele-overheidspublicaties.nl",
        "publications.europa.eu",
    }
)
USER_AGENT = "open-data-client/1.0"
# 202 en 204 zijn geen fouten volgens HTTP, maar er zitten geen gegevens in.
RETRY_STATUS = frozenset({202, 204, 429, 500, 502, 503, 504})
CONNECTIONS = 4  # Per host, evenveel als de koppelingen tegelijk gebruiken
MAX_REDIRECTS = 5


class SourceError(Exception):
    """Een bron antwoordde niet, of niet met bruikbare gegevens."""


def check_url(url: str) -> None:
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or parts.hostname not in ALLOWED_HOSTS:
        raise SourceError(f"adres niet toegestaan: {parts.scheme}://{parts.hostname}")


class _Connections:
    """Hergebruikt verbindingen. Een run doet ruim tweeduizend aanvragen, en voor elke aanvraag
    een nieuwe verbinding belast de bronnen onnodig."""

    def __init__(self, pool: urllib3.PoolManager | None = None):
        proxy = urllib.request.getproxies().get("https")
        self.pool = pool or (
            urllib3.ProxyManager(proxy, maxsize=CONNECTIONS)
            if proxy
            else urllib3.PoolManager(maxsize=CONNECTIONS)
        )

    def __call__(self, request: urllib.request.Request, timeout: float):
        url = request.full_url
        for _ in range(1 + MAX_REDIRECTS):
            response = self.pool.request(
                "GET",
                url,
                headers=dict(request.header_items()),
                timeout=timeout,
                redirect=False,
                retries=False,
                preload_content=False,
            )
            if response.status == 200:
                return response
            response.close()
            target = response.get_redirect_location()
            if not target:
                raise urllib.error.HTTPError(url, response.status, "", response.headers, None)
            url = urllib.parse.urljoin(url, target)
            check_url(url)
        raise SourceError("te veel doorverwijzingen")


_open = _Connections()


def fetch(
    url: str,
    params: dict[str, str] | None = None,
    *,
    timeout: float = 30,
    attempts: int = 3,
    max_bytes: int = 80_000_000,
    open_url=_open,
    sleep=time.sleep,
) -> bytes:
    """Haal `url` op. Tijdelijke fouten worden opnieuw geprobeerd, andere niet."""
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"
    check_url(url)
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    error = ""
    for attempt in range(attempts):
        if attempt:
            sleep(min(2**attempt, 8))
        try:
            with open_url(request, timeout=timeout) as response:
                body = response.read(max_bytes + 1)
                expected = response.headers.get("Content-Length")
        except urllib.error.HTTPError as exc:
            error = f"HTTP {exc.code}"
            if exc.code not in RETRY_STATUS:
                break
        except (OSError, urllib3.exceptions.HTTPError) as exc:
            error = f"{type(exc).__name__}: {exc.args[-1] if exc.args else exc}"
        else:
            if len(body) > max_bytes:
                raise SourceError(f"antwoord groter dan {max_bytes} bytes")
            # `read` met een maximum meldt een te vroeg verbroken verbinding niet zelf.
            if expected is None or len(body) == int(expected):
                return body
            error = f"antwoord afgebroken: {len(body)} van {expected} bytes"
    raise SourceError(error)
