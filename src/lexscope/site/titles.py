"""De titel van een EU-stuk in een lijst: zonder de vaste aanhef, zodat het onderwerp vooraan staat.

Alleen de instelling en de datum van vaststelling vallen weg. Er wordt niets herschreven of
samengevat, en de gegevens, de exports en de dossierpagina houden de officiële titel. Herkent de
regel de aanhef niet helemaal, dan blijft de titel zoals hij is.
"""

import re

from lexscope.site import texts

ENGLISH_MONTHS = (
    "January February March April May June July August September October November December"
)
# "(EU) 2026/2817" of "(EU, Euratom) 2024/2509". Een voorstel heeft nog geen nummer.
NUMBER = r"(?: \([a-z, ]+\) \d+/\d+)?"
# Hierna begint het onderwerp. Volgt er nog "van …", dan is de aanhef langer dan de regel kent.
SUBJECT = r"(?= (?!(?:van|en|of|and) )[a-z])"


def _day(months: str) -> str:
    return rf"\d{{1,2}} (?:{months.replace(' ', '|')}) \d{{4}}"


# Een groep valt weg. De rest van de aanhef blijft staan.
OPENINGS = {
    "nl": re.compile(
        r"(?:voorstel voor een )?(?:uitvoerings|gedelegeerde )?(?:verordening|richtlijn)"
        rf"{NUMBER}( van (?:het europees parlement en de raad|de raad|de commissie"
        rf"|de europese centrale bank)(?: van {_day(texts.MONTHS)})?){SUBJECT}",
        re.IGNORECASE,
    ),
    # De Raad en de Commissie staan in het Engels vooraan: "Council Regulation (EU) 2025/1 of …".
    "en": re.compile(
        r"(?:proposal for a )?((?:council|commission) )?(?:implementing |delegated )?"
        rf"(?:regulation|directive){NUMBER}( of the european parliament and of the council"
        rf"| of the european central bank)?( of {_day(ENGLISH_MONTHS)})?{SUBJECT}",
        re.IGNORECASE,
    ),
}


def without_opening(title: str, language: str) -> tuple[str, str]:
    """De titel zonder instelling en datum, en de woorden die zijn weggelaten."""
    title = " ".join(title.split())
    found = language in OPENINGS and OPENINGS[language].match(title)
    if not found:
        return title, ""
    omitted = [found.span(i) for i in range(1, found.re.groups + 1) if found[i]]
    kept = title
    for start, end in reversed(omitted):
        kept = kept[:start] + kept[end:]
    return kept, " ".join(title[start:end].strip() for start, end in omitted)
