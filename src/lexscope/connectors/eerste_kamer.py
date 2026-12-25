"""De uitkomst uit de brief waarmee de Eerste Kamer haar besluit aan de Tweede Kamer meldt.

De brieven zijn scans in PDF, meestal met een tekstlaag. Alleen die laag wordt gelezen, en alleen
de vaste zin over het juiste dossier telt. In alle andere gevallen is er geen uitkomst.
"""

import re
import zlib
from collections.abc import Iterator
from itertools import islice

from lexscope.connectors.tweede_kamer import BUDGET
from lexscope.http import SourceError, fetch

URL = "https://gegevensmagazijn.tweedekamer.nl/OData/v5/Document"
LETTER = "Brief Eerste Kamer"
MAX_BYTES = 2_000_000  # De grootste brief tot nu toe is 290 kB.
MAX_PART = 200_000  # Uitgepakt. De tekst van een brief is ongeveer 6 kB.
MAX_PARTS = 200  # Een brief heeft er ongeveer tien.
MAX_FAILURES = 3

PART = re.compile(rb"/FlateDecode[^<>]{0,100}>>\s{0,4}stream\r?\n")
GLYPHS = re.compile(rb"<([0-9A-F]{4})><([0-9A-F]{4})><([0-9A-F]{4})>")
SHOWN = re.compile(rb"<([0-9A-F]+)>\s?Tj|\)\s?Tj|\]\s?TJ")
DECISION = re.compile(r"heeft (aangenomen|verworpen)\b")


def add_outcomes(bills: list[dict], previous: list[dict], *, get=fetch) -> None:
    """Zet bij elke brief de `Uitkomst`: aangenomen, verworpen of niets als die niet te lezen is.

    Een brief die al is gelezen, wordt niet opnieuw opgehaald. Lukt het ophalen niet, dan blijft
    het veld weg en probeert de volgende run het weer.
    """
    known = {
        letter["Id"]: letter["Uitkomst"]
        for bill in previous
        for letter in _letters(bill)
        if "Uitkomst" in letter
    }
    failures = 0
    for bill in bills:
        for letter in _letters(bill):
            if letter["Id"] in known:
                letter["Uitkomst"] = known[letter["Id"]]
            elif failures < MAX_FAILURES:
                address = f"{URL}({letter['Id']})/resource"
                try:
                    body = get(address, max_bytes=MAX_BYTES, attempts=1)
                except SourceError as exc:
                    print(f"brief {letter['Id']}: {exc}")
                    failures += 1
                else:
                    chamber = bill["Kamerstukdossier"][0]
                    # Een reeks begrotingen deelt één nummer; de toevoeging maakt het uniek.
                    suffix = chamber["Toevoeging"] if bill.get("Soort") == BUDGET else None
                    letter["Uitkomst"] = outcome(body, chamber["Nummer"], suffix)
                    failures = 0


def _letters(bill: dict) -> list[dict]:
    return [item for item in bill.get("Document", []) if item["Soort"] == LETTER]


def outcome(pdf: bytes, number: int, suffix: str | None = None) -> str | None:
    text = _text(pdf)
    # De tekst is met tekenherkenning gemaakt, dus alleen het nodige deel moet precies kloppen.
    title = f"{number // 1000} {number % 1000:03}" + (f" {suffix}" if suffix else "")
    subject = rf"van wet betreffende {title}\b"
    sentence = r"aan haar door de Tweede Kamer toegezonden, " + DECISION.pattern + r"\."
    found = re.search(rf"{subject}.*{sentence}", text)
    return found[1] if found and len(DECISION.findall(text)) == 1 else None


def _text(pdf: bytes) -> str:
    """De tekstlaag. Wat niet te lezen is, wordt een vervangteken."""
    glyphs: dict[int, str] = {}
    shown: list[bytes] = []
    for part in _parts(pdf):
        if b"begincmap" not in part:
            shown += (match[1] or b"" for match in SHOWN.finditer(part))
            continue
        for match in GLYPHS.finditer(part):
            first, last, target = (int(value, 16) for value in match.groups())
            for offset in range(min(last - first, 255) + 1):
                character = chr(target + offset)
                # Een brief heeft per lettertype een tekenlijst; die horen het eens te zijn.
                if glyphs.setdefault(first + offset, character) != character:
                    return ""
    codes = (
        int(item[i : i + 4] or b"0", 16) for item in shown for i in range(0, len(item) or 1, 4)
    )
    return " ".join("".join(glyphs.get(code, "\ufffd") for code in codes).split())


def _parts(pdf: bytes) -> Iterator[bytes]:
    data = memoryview(pdf)
    for match in islice(PART.finditer(pdf), MAX_PARTS):
        unpacker = zlib.decompressobj()
        try:
            part = unpacker.decompress(data[match.end() :], MAX_PART)
        except zlib.error:
            continue
        if unpacker.eof:
            yield part
