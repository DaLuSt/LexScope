"""Komende datums als agendabestand (iCalendar, RFC 5545)."""

import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING

from lexscope.model import DateStatus
from lexscope.site import figures
from lexscope.site.texts import AGENDA, FEED, ORIGINS

if TYPE_CHECKING:
    from lexscope.site.exports import Edition

# Wat er in de agenda van alle dossiers staat. Die van één dossier heeft elke komende datum.
KINDS = frozenset({"in-werking", "toepassing", "omzettingstermijn"})
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
WIDTH = 75  # Bytes per regel, zonder het regeleinde.


def upcoming(record: dict, today: str) -> list[tuple[str, str, int, list[dict]]]:
    """Datums vanaf vandaag, als `(dag, soort, volgnummer, gebeurtenissen)`.

    Het volgnummer telt alle datums van die soort, ook de voorbije. Schuift een datum op, dan houdt
    de afspraak dus haar nummer.
    """
    days: dict[str, dict[str, list[dict]]] = {}
    for event in record["events"]:
        if event["date"]:
            days.setdefault(event["kind"], {}).setdefault(event["date"], []).append(event)
    return sorted(
        (day, kind, number, found[day])
        for kind, found in days.items()
        for number, day in enumerate(sorted(found), 1)
        if day >= today
    )


def write(out: Path, records: list[dict], edition: "Edition") -> None:
    """Schrijf `agenda.ics`, en een bestand per dossier dat nog een datum heeft."""
    today = edition.moment.date().isoformat()
    entries = []
    (out / "dossier").mkdir(exist_ok=True)
    counted = {record["id"] for record in figures.counted(records)}
    for record in records:
        found = [
            (item[0], item[1], _entry(record, *item, edition)) for item in upcoming(record, today)
        ]
        if found:
            content = _calendar([entry for *_, entry in found], edition)
            (out / f"dossier/{record['id']}.ics").write_bytes(content)
        if record["id"] in counted:
            entries += [(day, record["id"], entry) for day, kind, entry in found if kind in KINDS]
    entries.sort(key=lambda item: item[:2])
    (out / "agenda.ics").write_bytes(_calendar([entry for *_, entry in entries], edition))


def _entry(
    record: dict, day: str, kind: str, number: int, events: list[dict], edition: "Edition"
) -> list[str]:
    translate, soort = edition.translate, record["kind"]
    label = " · ".join(dict.fromkeys(event["label"] for event in events))
    name = f"{label}: {edition.short_title(record)}"
    # Is één stap op die dag vastgesteld, dan staat de datum vast.
    expected = all(event["date_status"] == DateStatus.EXPECTED for event in events)
    if expected:
        name = translate(AGENDA["expected"]) % {"afspraak": name}
    page = f"{edition.base_url}dossier/{record['id']}.html"
    description = [
        translate(FEED["kind"]) % {"soort": edition.kinds.get(soort, soort)},
        translate(FEED["origin"]) % {"herkomst": translate(ORIGINS[record["origin"]])},
        translate(FEED["phase"]) % {"fase": translate(record["status"]["phase"])},
        f"LexScope: {page}",
        f"{translate(FEED['source'])}: {record['url']}",
    ]
    after = date.fromisoformat(day) + timedelta(days=1)
    return [
        "BEGIN:VEVENT",
        f"UID:{edition.guid}{record['id']}/{kind}/{number}",
        f"DTSTAMP:{_stamp(edition.moment)}",
        f"DTSTART;VALUE=DATE:{day.replace('-', '')}",
        f"DTEND;VALUE=DATE:{after:%Y%m%d}",
        f"SUMMARY:{_text(name)}",
        f"DESCRIPTION:{_text(chr(10).join(description))}",
        f"URL:{page}",
        f"STATUS:{'TENTATIVE' if expected else 'CONFIRMED'}",
        "TRANSP:TRANSPARENT",  # Een hele dag "bezet" zou in een agenda in de weg zitten.
        "END:VEVENT",
    ]


def _calendar(entries: list[list[str]], edition: "Edition") -> bytes:
    name = _text(edition.translate(AGENDA["title"]))
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:-//LexScope//LexScope//{edition.language.upper()}",
        "METHOD:PUBLISH",
        f"NAME:{name}",
        f"X-WR-CALNAME:{name}",
        "REFRESH-INTERVAL;VALUE=DURATION:P1D",
        "X-PUBLISHED-TTL:P1D",
        *(line for entry in entries for line in entry),
        "END:VCALENDAR",
    ]
    return b"".join(_fold(line) for line in lines)


def _stamp(moment: datetime) -> str:
    return f"{moment.astimezone(UTC):%Y%m%dT%H%M%SZ}"


def _text(value: str) -> str:
    """Maak tekst uit een bron onschadelijk: ze kan geen regel of eigenschap toevoegen."""
    value = CONTROL.sub("", value.replace("\r\n", "\n").replace("\r", "\n"))
    return re.sub(r"([\\;,])", r"\\\1", value).replace("\n", "\\n")


def _fold(line: str) -> bytes:
    """Breek een lange regel af op hele tekens. Een vervolgregel begint met een spatie."""
    parts, size = [""], 0
    for character in line:
        length = len(character.encode())
        if size + length > WIDTH:
            parts.append(" ")
            size = 1
        parts[-1] += character
        size += length
    return "".join(f"{part}\r\n" for part in parts).encode()
