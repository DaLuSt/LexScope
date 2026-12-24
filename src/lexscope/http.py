"""Ophalen van brongegevens: alleen https, bekende hosts en een begrensde omvang."""

import http.client
import time
import urllib.error
import urllib.parse
import urllib.request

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
RETRY_STATUS = frozenset({429, 500, 502, 503, 504})


class SourceError(Exception):
    """Een bron antwoordde niet, of niet met bruikbare gegevens."""


def check_url(url: str) -> None:
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or parts.hostname not in ALLOWED_HOSTS:
        raise SourceError(f"adres niet toegestaan: {parts.scheme}://{parts.hostname}")


class _CheckedRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_opener = urllib.request.build_opener(_CheckedRedirects)


def fetch(
    url: str,
    params: dict[str, str] | None = None,
    *,
    timeout: float = 30,
    attempts: int = 3,
    max_bytes: int = 80_000_000,
    open_url=_opener.open,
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
        except (OSError, http.client.HTTPException) as exc:
            error = f"{type(exc).__name__}: {exc}"
        else:
            if len(body) > max_bytes:
                raise SourceError(f"antwoord groter dan {max_bytes} bytes")
            # `read` met een maximum meldt een te vroeg verbroken verbinding niet zelf.
            if expected is None or len(body) == int(expected):
                return body
            error = f"antwoord afgebroken: {len(body)} van {expected} bytes"
    raise SourceError(error)
