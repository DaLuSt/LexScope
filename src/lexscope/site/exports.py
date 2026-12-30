"""De dossiers als RSS, JSON en CSV, voor hergebruik buiten de website."""

import csv
import html
import json
import re
import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, time, timedelta
from email.utils import format_datetime
from pathlib import Path

from lexscope.model import DateStatus
from lexscope.site import agenda, figures
from lexscope.site.address import SITE_URL
from lexscope.site.sectors import DIVIDER, Assignment
from lexscope.site.texts import FEED, KINDS, ORIGINS, Translate, translated
from lexscope.store.files import Dataset

# Hieraan herkent een RSS-lezer een bericht. Verandert nooit, ook niet als de website verhuist.
GUID = "tag:dalust.github.io,2026:LexScope/"
ATOM = "http://www.w3.org/2005/Atom"

DISCLAIMER = (
    "Samengevoegd en bewerkt door LexScope, een onafhankelijk informatieplatform. "
    "Geen officiële publicatie of juridisch advies. Raadpleeg altijd de officiële bron."
)
SECTOR_NOTE = (
    "De sectoren zijn een indeling van LexScope op basis van officiële onderwerpen, en geen "
    "gegeven uit een bron. Een lege lijst betekent dat er geen sector bekend is."
)
LICENCES = {"nl": "CC0 1.0", "eu": "CC BY 4.0, © Europese Unie"}
LICENCE_DETAILS = [
    {
        "applies_to": "nl",
        "name": "CC0 1.0",
        "url": "https://creativecommons.org/publicdomain/zero/1.0/",
        "attribution": "Samengevoegd en bewerkt door LexScope",
    },
    {
        "applies_to": "eu",
        "name": "CC BY 4.0",
        "url": "https://creativecommons.org/licenses/by/4.0/",
        "attribution": "© Europese Unie, samengevoegd en bewerkt door LexScope",
    },
]
IDENTIFIERS = ("kamerstuk", "zaak", "staatsblad", "bwb", "procedure", "com", "celex")

FORBIDDEN = re.compile("[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")  # In XML 1.0
FORMULA = tuple("=+-@＝＋－＠")


@dataclass(frozen=True)
class Edition:
    """Wat alle feeds in één taal gemeen hebben."""

    moment: datetime
    short_title: Callable[[dict], str]
    sectors: dict[str, list[Assignment]]
    base_url: str
    language: str = "nl"
    guid: str = GUID
    translate: Translate = str
    kinds: dict[str, str] = field(default_factory=dict)  # Leeg: de soort zoals in de gegevens.


def write(
    out: Path,
    dataset: Dataset,
    *,
    moment: datetime,
    short_title: Callable[[dict], str],
    sectors: dict[str, list[Assignment]],
    base_url: str = SITE_URL,
) -> None:
    """Schrijf de RSS-feeds, de agenda en de map `export`. `moment` is het moment van de dataset."""
    records = sorted(dataset.records.values(), key=lambda record: record["id"])
    (out / "export").mkdir()
    _feeds(out, records, Edition(moment, short_title, sectors, base_url))
    _json(out / "export/dossiers.json", records, dataset.meta, sectors, base_url)
    _csv(out / "export/dossiers.csv", records, moment, short_title, sectors, base_url)


def write_feeds(
    out: Path,
    records: list[dict],
    *,
    moment: datetime,
    short_title: Callable[[dict], str],
    sectors: dict[str, list[Assignment]],
    translate: Translate,
) -> None:
    """Schrijf de Engelse feeds in `out`, de map `en`. `records` zijn de Engelse dossiers.

    Een bericht heeft een andere guid dan het Nederlandse. Anders laat een feedlezer met beide
    feeds er maar één zien.
    """
    english = Edition(
        moment,
        short_title,
        sectors,
        f"{SITE_URL}en/",
        "en",
        f"{GUID}en/",
        translate,
        translated(KINDS, translate),
    )
    _feeds(out, records, english)


def _page(record: dict, base_url: str) -> str:
    return f"{base_url}dossier/{record['id']}.html"


def _feeds(out: Path, records: list[dict], edition: Edition) -> None:
    """De agenda, één feed met alles, en een per sector met minstens één dossier.

    Een sectorfeed blijft bestaan als er in de periode niets gebeurde: iemand kan erop geabonneerd
    zijn.
    """
    agenda.write(out, records, edition)
    records, sectors, translate = figures.counted(records), edition.sectors, edition.translate
    title, days = translate(FEED["title"]), {"dagen": figures.RECENT_DAYS}
    _rss(out, "rss.xml", title, translate(FEED["description"]) % days, records, edition)
    (out / "rss").mkdir()
    names = {item.key: item.name for record in records for item in sectors[record["id"]]}
    for key, name in names.items():
        own = [r for r in records if key in {item.key for item in sectors[r["id"]]}]
        name = translate(name)
        description = translate(FEED["sector"]) % (days | {"sector": name})
        _rss(out, f"rss/{key}.xml", f"{title} ({name})", description, own, edition)


def _rss(
    out: Path,
    path: str,
    title: str,
    description: str,
    records: list[dict],
    edition: Edition,
) -> None:
    moment = edition.moment
    ET.register_namespace("atom", ATOM)
    root = ET.Element("rss", version="2.0")
    channel = ET.SubElement(root, "channel")
    _add(channel, "title", title)
    _add(channel, "link", edition.base_url)
    _add(channel, "description", description)
    _add(channel, "language", edition.language)
    _add(channel, "copyright", edition.translate(FEED["copyright"]))
    _add(channel, "lastBuildDate", format_datetime(moment))
    _add(channel, "ttl", "1440")
    ET.SubElement(
        channel,
        f"{{{ATOM}}}link",
        href=edition.base_url + path,
        rel="self",
        type="application/rss+xml",
    )
    for day, record, kind, labels in _developments(records, moment.date()):
        label = " · ".join(labels)
        published = datetime.combine(date.fromisoformat(day), time(), moment.tzinfo)
        item = ET.SubElement(channel, "item")
        _add(item, "title", f"{label}: {edition.short_title(record)}")
        _add(item, "link", _page(record, edition.base_url))
        _add(item, "guid", f"{edition.guid}{record['id']}/{kind}/{day}", isPermaLink="false")
        _add(item, "pubDate", format_datetime(published))
        _add(item, "description", _description(record, label, edition))
    ET.ElementTree(root).write(out / path, encoding="utf-8", xml_declaration=True)


def _add(parent: ET.Element, name: str, text: str, **attributes: str) -> None:
    ET.SubElement(parent, name, attributes).text = FORBIDDEN.sub("", text)


def _developments(records: list[dict], today: date) -> list[tuple[str, dict, str, list[str]]]:
    """Vaststaande gebeurtenissen tot en met vandaag, nieuwste eerst, per dossier, soort en dag."""
    since = (today - timedelta(days=figures.RECENT_DAYS)).isoformat()
    found = []
    for record in records:
        groups: dict[tuple[str, str], list[str]] = {}
        for event in record["events"]:
            if event["date_status"] != DateStatus.ESTABLISHED or not event["date"]:
                continue
            if since <= event["date"] <= today.isoformat():
                labels = groups.setdefault((event["date"], event["kind"]), [])
                if event["label"] not in labels:
                    labels.append(event["label"])
        found += [(day, record, kind, labels) for (day, kind), labels in groups.items()]
    return sorted(found, key=lambda item: (item[0], item[1]["id"], item[2]), reverse=True)


def _description(record: dict, label: str, edition: Edition) -> str:
    """HTML, want zo lezen RSS-lezers dit veld. Alle tekst wordt dus eerst onschadelijk gemaakt."""
    translate, kind = edition.translate, record["kind"]
    lines = [
        label,
        translate(FEED["kind"]) % {"soort": edition.kinds.get(kind, kind)},
        translate(FEED["origin"]) % {"herkomst": translate(ORIGINS[record["origin"]])},
        translate(FEED["phase"]) % {"fase": translate(record["status"]["phase"])},
    ]
    lines = [html.escape(line) for line in lines]
    link = f'<a href="{html.escape(record["url"])}">{html.escape(translate(FEED["source"]))}</a>'
    return f"<p>{'<br>'.join(lines)}</p><p>{link}</p>"


def _json(
    path: Path,
    records: list[dict],
    meta: dict,
    sectors: dict[str, list[Assignment]],
    base_url: str,
) -> None:
    data = {
        "name": "LexScope",
        "homepage": base_url,
        "generated": meta["generated"],
        "since": meta["since"],
        "count": len(records),
        "disclaimer": DISCLAIMER,
        "sectors_note": SECTOR_NOTE,
        "licences": LICENCE_DETAILS,
        "dossiers": [
            record
            | {
                "sectors": [asdict(item) for item in sectors[record["id"]]],
                "page": _page(record, base_url),
            }
            for record in records
        ],
    }
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), "utf-8")


def _csv(
    path: Path,
    records: list[dict],
    moment: datetime,
    short_title: Callable[[dict], str],
    sectors: dict[str, list[Assignment]],
    base_url: str,
) -> None:
    """Met `;` en een BOM, zodat Excel met Nederlandse instellingen het bestand goed opent."""
    today = moment.date().isoformat()
    rows = [
        {
            "id": record["id"],
            "herkomst": record["origin"],
            "type": record["kind"],
            "titel": record["title"],
            "taal": record["language"],
            "korte_titel": short_title(record),
            "fase": record["status"]["phase"],
            "fase_sinds": record["status"]["date"],
            "fase_toelichting": record["status"]["uncertainty"],
            "kwaliteit": record["quality"],
            "begonnen": figures.started(record),
            "gepubliceerd": figures.published(record),
            "volgende_ingangsdatum": figures.next_start(record, today),
            "omzettingstermijnen": record["transposition_deadlines"],
            **{name: record["identifiers"].get(name) for name in IDENTIFIERS},
            "verantwoordelijk": record["responsible"],
            "laatste_wijziging": record["last_changed"],
            "bron": record["url"],
            "lexscope": _page(record, base_url),
            "licentie": LICENCES[record["origin"]],
            "sector_volgens_lexscope": [item.name for item in sectors[record["id"]]],
            "sector_volgt_uit": _origins(sectors[record["id"]]),
        }
        for record in records
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file, delimiter=";", lineterminator="\r\n")
        writer.writerows(rows[:1])  # De kolomnamen
        writer.writerows([_cell(value) for value in row.values()] for row in rows)


def _origins(sectors: list[Assignment]) -> list[str]:
    """De officiële onderwerpen en trefwoorden waaruit de sectoren volgen, elk één keer."""
    names = [reason.name.replace(DIVIDER, ": ") for item in sectors for reason in item.reasons]
    return list(dict.fromkeys(names))


def _cell(value: str | list[str] | None) -> str:
    """Eén regel tekst. Een `'` ervoor voorkomt dat een rekenprogramma er een formule van maakt."""
    text = " | ".join(value) if isinstance(value, list) else value or ""
    text = " ".join(FORBIDDEN.sub("", text).split())
    return f"'{text}" if text.startswith(FORMULA) else text
