"""Inwerkingtredingsdatums, dossiernummers, titels en grondslagen uit het Basiswettenbestand (BWB).

Eén publicatie kan regelingen op verschillende datums wijzigen. Voor een volledig beeld
zijn dus de gegevens van alle geraakte regelingen nodig, niet alleen van de eerste.
"""

import io
import re
import time
import zlib
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from xml.etree import ElementTree

from lexscope.connectors.sru import search
from lexscope.http import SourceError, fetch
from lexscope.xmltools import find, local, refuse_dtd, texts

SEARCH_URL = "https://zoekservice.overheid.nl/sru/Search"
FILE_URL = "https://repository.officiele-overheidspublicaties.nl/bwb/{0}/{0}.WTI"
WORKERS = 4
PAUSES = (30, 120)  # Seconden wachten voor een nieuwe ronde met mislukte aanvragen
MAX_FAILURES = 25
REFRESH_DAYS = 7  # Zo vaak wordt een afgesloten publicatie nog nagekeken.
NUMBER = re.compile(r"BWB[A-Z]\d{7}")
LAPSED = "van rechtswege vervallen"


def fetch_regulations(publication: str, *, page_size: int = 1000, get=fetch) -> list[str]:
    """Geef de regelingen die `publication` (zoals `stb-2026-27`) invoert of wijzigt.

    Verbeterbladen en losse bijlagen hebben een achtervoegsel, zoals `stb-2025-188-n1`.
    """
    if not re.fullmatch(r"stb-\d{4}-\d+(-[a-z]\d+)?", publication):
        raise ValueError(f"geen Staatsbladnummer: {publication}")
    query = f'overheidbwb.bekendmaking=="{publication}"'
    params = {"version": "1.2", "x-connection": "BWB"}
    found: set[str] = set()
    for record in search(SEARCH_URL, params, query, page_size=page_size, get=get):
        found.update(texts(record, "identifier"))
    return sorted(found)


def fetch_regulation(regulation: str, *, get=fetch) -> dict:
    """Geef de citeertitel van deze regeling (`title`) en per publicatie de wijzigingen (`changes`).

    `title` is None als de bron geen titel geeft. De status is `officieel` of `redactioneel`.
    `grounds` is de eerste versie van de wettelijke grondslag, of None als die er niet is.
    `publications` zijn alle publicaties die de regeling op die dag wijzigden, ook ministeriële.
    `date` is None als de ingangsdatum nog niet bekend is. `dossiers` bevat het Kamerstukdossier
    waaruit de publicatie voortkomt; het Staatsblad noemt soms ook andere dossiers.

    Twee kenmerken staan er alleen als ze gelden. `juncto`: de publicatie wijzigt de regeling niet
    zelf, maar bijvoorbeeld het voorstel daarvoor (een novelle). `lapsed`: de regeling verviel van
    rechtswege; de publicatie trok haar niet in.
    """
    if not NUMBER.fullmatch(regulation):
        raise ValueError(f"geen BWB-nummer: {regulation}")
    body = get(FILE_URL.format(regulation), None)
    refuse_dtd(body)
    title = grounds = None
    changes: set[tuple] = set()
    seen_root = False
    try:
        for _, element in ElementTree.iterparse(io.BytesIO(body)):
            if local(element) == "datum":
                changes.update(_read_date(element))
                element.clear()  # Bestanden lopen op tot 59 MB.
            elif local(element) == "algemene-informatie":
                title = _read_title(element)
            elif local(element) == "grondslagen":
                grounds = _read_grounds(element)
            seen_root = local(element) == "wetstechnische-informatie"
    except ElementTree.ParseError as exc:
        raise SourceError(f"ongeldige XML: {exc}") from exc
    if not seen_root:
        raise SourceError("geen wetstechnische informatie")
    found = [
        {
            "publication": publication,
            "date": day or None,
            "change": change,
            "commencement": list(orders),
            "dossiers": list(dossiers),
            **({"juncto": True} if juncto else {}),
            **({"lapsed": True} if lapsed else {}),
        }
        for publication, day, change, orders, dossiers, juncto, lapsed in sorted(changes)
    ]
    if grounds:
        same_day = {item["publication"] for item in found if item["date"] == grounds["visible"]}
        grounds["publications"] = sorted(same_day)
    return {"title": title, "grounds": grounds, "changes": found}


def _read_title(element: ElementTree.Element) -> dict | None:
    # Alleen een direct veld: `citeertitels` bevat ook titels uit andere perioden.
    for item in element:
        if local(item) == "citeertitel" and (text := " ".join((item.text or "").split())):
            return {"text": text, "status": item.get("status", "")}
    return None


def _read_grounds(element: ElementTree.Element) -> dict | None:
    """Geef de dag waarop de eerste versie verscheen, met per BWB-nummer de naam van de regeling.

    `geldig-van` kan door terugwerkende kracht eerder liggen; `zichtbaar-van` is de dag zelf.
    """
    items = list(find(element, "grondslag"))
    visible = min((item.get("zichtbaar-van", "") for item in items), default="")
    laws = {}
    for item in items:
        # De bron noemt een regeling soms alleen in tekst. Zonder nummer is die niet zeker.
        if item.get("zichtbaar-van") == visible and NUMBER.fullmatch(
            number := item.get("bwb-id", "")
        ):
            names = [e.get("label") for e in find(item, "extref") if e.get("bwb-id") == number]
            laws[number] = next(filter(None, names), number)
    return {"visible": visible, "laws": laws} if visible else None


def _read_date(element: ElementTree.Element) -> Iterable[tuple]:
    # Op één datum kunnen losse wijzigingen samenkomen, elk met een eigen besluit.
    for details in find(element, "details"):
        change = next(iter(texts(details, "betreft")), "")
        orders = tuple(sorted(_publications(details, "inwerkingtreding")))
        remarks = (
            " ".join("".join(item.itertext()).split()) for item in find(details, "opmerking")
        )
        lapsed = any(LAPSED in remark for remark in remarks)
        sources = _publications(details, "ontstaansbron")
        own = _publications(details, "ontstaansbron", juncto=False)
        for publication, dossiers in sources.items():
            day, juncto = element.get("waarde", ""), publication not in own
            yield publication, day, change, orders, dossiers, juncto, lapsed


def _publications(
    element: ElementTree.Element, role: str, *, juncto: bool = True
) -> dict[str, tuple[str, ...]]:
    """Geef per publicatie in deze rol de bijbehorende dossiernummers."""
    found: dict[str, set[str]] = {}
    for part in find(element, role):
        for source in find(part, "bron"):
            if source.get("type") == "juncto" and not juncto:
                continue
            for notice in find(source, "bekendmaking"):
                if identifier := notice.get("urlidentifier"):
                    dossiers = filter(None, texts(source, "dossiernummer"))
                    found.setdefault(identifier, set()).update(dossiers)
    return {identifier: tuple(sorted(dossiers)) for identifier, dossiers in found.items()}


def _load_each[T](load: Callable[[str], T], items: Iterable[str], sleep) -> dict[str, T]:
    """Haal alles op. Wat mislukt, volgt later opnieuw: bij ruim tweeduizend aanvragen hapert er
    vaak wel een. Mislukt er te veel, dan is het een storing en stoppen we meteen."""
    items = list(items)
    found: dict[str, T] = {}
    left = items
    for wait in (*PAUSES, None):
        failed = []
        with ThreadPoolExecutor(WORKERS) as pool:
            jobs = {item: pool.submit(load, item) for item in left}
            for item, job in jobs.items():
                try:
                    found[item] = job.result()
                except SourceError:
                    failed.append(item)
                    if wait is None or len(failed) > MAX_FAILURES:
                        pool.shutdown(wait=False, cancel_futures=True)
                        raise
        if not failed:
            break
        left = failed
        sleep(wait)
    return {item: found[item] for item in items}


def fetch_all(
    publications: Iterable[str],
    *,
    old: Iterable[str] = (),
    known: dict | None = None,
    today: date | None = None,
    get=fetch,
    sleep=time.sleep,
) -> dict:
    """Zoek de regelingen bij alle publicaties en lees elke regeling één keer.

    `old` zijn publicaties die al lang geleden verschenen. Daarvan geldt de vorige uitkomst nog
    (`known`), behalve op één dag per week of zolang er op `today` een ingangsdatum openstaat.
    """
    wanted = sorted(set(publications))
    known = known or {"regulations": {}, "changes": {}, "titles": {}, "grounds": {}}
    today = today or date.today()
    pending = {
        regulation: {c["publication"] for c in changes if _open(c, today)}
        for regulation, changes in known["changes"].items()
    }
    unfinished = set().union(*pending.values())
    settled = {
        item
        for item in set(old) & set(wanted) & known["regulations"].keys() - unfinished
        if not _turn(item, today)
    }
    asked = [item for item in wanted if item not in settled]
    regulations = {item: known["regulations"][item] for item in settled}
    # Een regeling met een open datum hoort er ook bij als alleen een oude publicatie haar noemt.
    unique = {item for items in regulations.values() for item in items if pending.get(item)}
    regulations |= _load_each(lambda item: fetch_regulations(item, get=get), asked, sleep)
    regulations = {item: regulations[item] for item in wanted}
    unique |= {regulation for item in asked for regulation in regulations[item]}
    details = {
        item: {
            "title": known["titles"].get(item),
            "grounds": known["grounds"].get(item),
            "changes": known["changes"].get(item, []),
        }
        for item in {r for p in settled for r in regulations[p]} - unique
    }
    details |= _load_each(lambda item: fetch_regulation(item, get=get), sorted(unique), sleep)
    details = dict(sorted(details.items()))
    relevant = set(wanted)
    changes = {
        regulation: kept
        for regulation, item in details.items()
        if (kept := [c for c in item["changes"] if c["publication"] in relevant])
    }
    titles = {key: details[key]["title"] for key in changes if details[key]["title"]}
    grounds = {
        key: details[key]["grounds"]
        for key, items in changes.items()
        if details[key]["grounds"] and any(c["change"] == "nieuwe-regeling" for c in items)
    }
    return {"regulations": regulations, "changes": changes, "titles": titles, "grounds": grounds}


def _open(change: dict, today: date) -> bool:
    """Is de ingangsdatum nog onbekend, of komt die nog?"""
    return not change["date"] or change["date"] > today.isoformat()


def _turn(publication: str, today: date) -> bool:
    """Elke publicatie heeft een vaste dag, zodat de aanvragen over de week zijn verdeeld."""
    return (zlib.crc32(publication.encode()) - today.toordinal()) % REFRESH_DAYS == 0
