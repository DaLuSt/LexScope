"""Houd per probleem hoogstens één GitHub-issue bij: openen, bijwerken en bij herstel sluiten.

Gebruik: python -m lexscope.monitor.incidents --workflow dagelijks --result success
    --run-url adres --signals bestand
Vraagt GITHUB_TOKEN en GITHUB_REPOSITORY uit de omgeving. Met `--dry-run` verandert er niets.
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from collections import defaultdict
from collections.abc import Callable, Iterable
from pathlib import Path

from lexscope.monitor.signals import Signal

LABEL = "storing"
BOT = "github-actions[bot]"
MAX_MESSAGE = 2000

SOURCES = {
    "tweede-kamer": "Tweede Kamer",
    "officiele-publicaties": "Officiële publicaties",
    "bwb": "Basiswettenbestand",
    "eu-cellar": "Publicatiebureau van de EU",
    "voorhang": "voorhangzaken van de Tweede Kamer",
    "uitvoeringsregels": "uitvoeringsregels van de EU",
}
KINDS = {
    "storing": "Storing bij bron",
    "afwijking": "Afwijkende gegevens van bron",
    "links": "Dode links naar bron",
}
TITLES = {
    **{
        (source, kind): f"{title}: {name}"
        for source, name in SOURCES.items()
        for kind, title in KINDS.items()
    },
    ("dossiers", "publicatie"): "Nieuwe gegevens zijn niet opgeslagen",
    ("dossiers", "verdwenen"): "Dossiers ontbreken in de bron",
    ("dossiers", "dataset"): "Opgeslagen dataset is niet in orde",
    ("dagelijks", "workflow"): "Dagelijkse workflow mislukt",
    ("wekelijks", "workflow"): "Wekelijkse workflow mislukt",
}


def sync(signals: Iterable[Signal], run_url: str, call: Callable) -> bool:
    """Breng de open issues in overeenstemming met de signalen. Geeft False na een fout."""
    known = _open_issues(call)
    success = True
    for signal in signals:
        marker = f"<!-- lexscope: {signal.source}/{signal.kind} -->"
        try:
            _apply(signal, marker, known[marker], run_url, call)
        except Exception as exc:  # De andere signalen moeten wel verwerkt worden.
            print(f"{signal.source}/{signal.kind}: {type(exc).__name__}: {exc}", file=sys.stderr)
            success = False
    return success


def _open_issues(call: Callable) -> dict[str, list[int]]:
    """De nummers per kenmerk. Iedereen kan een issue openen; alleen onze eigen tellen mee."""
    issues, page = [], 1
    while found := call("GET", f"/issues?state=open&labels={LABEL}&per_page=100&page={page}"):
        issues += found
        page += 1
        if len(found) < 100:
            break
    known = defaultdict(list)
    for issue in sorted(issues, key=lambda issue: issue["number"]):
        if (issue["user"] or {}).get("login") == BOT:
            known[(issue["body"] or "").partition("\n")[0].strip()].append(issue["number"])
    return known


def _apply(signal: Signal, marker: str, numbers: list[int], run_url: str, call: Callable) -> None:
    title = TITLES[signal.source, signal.kind]
    if signal.active:
        body = _body(marker, signal.message, run_url)
        if numbers:
            call("PATCH", f"/issues/{numbers[0]}", {"body": body})
        else:
            _create_label(call)
            call("POST", "/issues", {"title": title, "body": body, "labels": [LABEL]})
        print(f"{'bijgewerkt' if numbers else 'geopend'}: {title}")
        # Twee runs tegelijk kunnen allebei een issue openen. Het oudste blijft.
        for number in numbers[1:]:
            _close(number, f"Dubbel: zie #{numbers[0]}.", call)
    else:
        for number in numbers:
            _close(number, f"Niet meer vastgesteld in [deze run]({run_url}).", call)
            print(f"gesloten: {title}")


def _close(number: int, comment: str, call: Callable) -> None:
    """Eerst sluiten. Andersom zou elke mislukte poging een nieuwe reactie achterlaten."""
    call("PATCH", f"/issues/{number}", {"state": "closed"})
    call("POST", f"/issues/{number}/comments", {"body": comment})


def _body(marker: str, message: str, run_url: str) -> str:
    """De melding kan tekst van een bron bevatten en staat daarom in een codeblok."""
    text = "".join(c for c in message if c.isprintable() or c == "\n").replace("`", "'")
    if len(text) > MAX_MESSAGE:
        text = text[:MAX_MESSAGE] + "…"
    return (
        f"{marker}\n"
        "LexScope werkt dit issue bij zolang het probleem duurt, en sluit het bij herstel.\n\n"
        f"```text\n{text}\n```\n\n"
        f"Laatst gezien in [deze run]({run_url})."
    )


def _create_label(call: Callable) -> None:
    """Zonder label zou het issue de volgende keer niet herkend worden."""
    try:
        call("POST", "/labels", {"name": LABEL, "color": "d93f0b"})
    except urllib.error.HTTPError as exc:
        if exc.code != 422:  # Bestaat al.
            raise


def _api(method: str, path: str, data: dict | None = None) -> object:
    request = urllib.request.Request(
        f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}{path}",
        data=json.dumps(data).encode() if data else None,
        method=method,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def _dry_run(method: str, path: str, data: dict | None = None) -> object:
    if method == "GET":
        return _api(method, path)
    print(method, path, json.dumps(data, ensure_ascii=False))
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Werk de storingsissues bij.")
    parser.add_argument("--workflow", required=True, choices=["dagelijks", "wekelijks"])
    parser.add_argument("--result", required=True, choices=["success", "failure"])
    parser.add_argument("--run-url", required=True)
    parser.add_argument("--signals", type=Path, action="append", default=[])
    parser.add_argument("--dry-run", action="store_true", help="toon alleen wat er zou veranderen")
    options = parser.parse_args()
    failed = options.result == "failure"
    signals = [Signal(options.workflow, "workflow", failed, "Een of meer taken zijn mislukt.")]
    for path in options.signals:
        # Na een mislukte taak kan het bestand ontbreken. Anders is dat zelf een fout.
        if path.exists() or not failed:
            signals += [Signal(**item) for item in json.loads(path.read_text("utf-8"))]
    success = sync(signals, options.run_url, _dry_run if options.dry_run else _api)
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
