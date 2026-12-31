"""De Engelse vaste teksten, uit `engels.toml`, en de dossiers zoals de Engelse website ze toont.

Een mens keurt elke vertaling goed. Ontbreekt er een, dan stopt de build: een pagina met twee
talen door elkaar is geen Engelse pagina. Woorden van een bron vertaalt LexScope nooit zelf. Geeft
de bron geen Engels, dan blijven ze Nederlands.
"""

import re
import tomllib
from collections import defaultdict
from dataclasses import replace
from functools import cache
from pathlib import Path
from urllib.parse import unquote

from lexscope.normalize import texts
from lexscope.site import sectors
from lexscope.store.files import Dataset

TEXTS = Path(__file__).with_name("engels.toml")
EUR_LEX = re.compile(r"https://eur-lex\.europa\.eu/legal-content/NL/TXT/\?uri=CELEX:(.+)")


# Wat LexScope zelf in een veld van een dossier zet. De rest van dat veld komt uit een bron.
OWN = {
    "stap-nl": frozenset(
        {
            texts.SUBMITTED,
            texts.COUNCIL_OF_STATE,
            texts.REFERRED,
            texts.REPORT_INPUT,
            texts.COMMITTEE_DEBATE,
            texts.PLENARY_DEBATE,
            texts.ROUND_TABLE,
            texts.BRIEFING,
            texts.HOUSE_ADOPTED,
            texts.HOUSE_ADOPTED_WITHOUT_VOTE,
            texts.HOUSE_REJECTED,
            texts.SENATE_REPORTED,
            texts.SENATE_REPORTED_ADOPTED,
            texts.SENATE_REPORTED_REJECTED,
            texts.SENATE_ADOPTED,
            texts.SENATE_REJECTED,
            texts.WITHDRAWAL_LETTER,
            texts.SIGNED,
            texts.PUBLISHED_NL,
            texts.IN_FORCE,
            texts.IN_FORCE_UNKNOWN,
        }
    ),
    "stap-eu": frozenset(
        {
            texts.PROPOSED,
            texts.ACT_DATE,
            texts.PUBLISHED_EU,
            texts.IN_FORCE,
            texts.APPLICABLE,
            texts.END_OF_VALIDITY,
            texts.END_OF_VALIDITY_PARTLY,
            texts.TRANSPOSITION,
        }
    ),
    "toelichting": frozenset({texts.CONCERNS}),
    "indiener": frozenset({texts.MEMBERS, texts.UNKNOWN_ROLE}),
    "onzekerheid": frozenset(
        {
            texts.UNCLEAR_LETTER,
            texts.UNREAD_LETTER,
            texts.NO_DATE,
            texts.NO_BUDGET_DATE,
            texts.ENDED,
            texts.STILL_MARKED_OPEN,
            texts.UNLINKED,
            texts.NOT_PUBLISHED,
            texts.NO_ADOPTION_DATE,
            texts.NO_WITHDRAWAL_DATE,
            texts.NOT_ADOPTED,
        }
    ),
    "kwaliteit": frozenset(
        {
            texts.ONLY_TITLE,
            texts.SEVERAL_CONFIRMED,
            texts.STILL_OPEN,
            texts.NOT_CONFIRMED,
            texts.SEVERAL_PROPOSALS,
            texts.SEVERAL_PROCEDURES,
            texts.PENDING_AND_WITHDRAWN,
            texts.POSITION_MISSING,
        }
    ),
    "document": frozenset(
        {
            texts.GAZETTE,
            texts.GAZETTE_APPENDIX,
            texts.GAZETTE_ADVICE,
            texts.COMMISSION_PROPOSAL,
            texts.ADOPTED_REGULATION,
            texts.ADOPTED_DIRECTIVE,
        }
    ),
    "relatie": frozenset({texts.MENTIONED}),
}
NUMBER = r"[\w/-]*\d[\w/-]*"
VALUES = {"number": NUMBER, "numbers": f"{NUMBER}(?:, {NUMBER})*", "day": r"\d{4}-\d\d-\d\d"}


@cache
def _parts() -> dict[str, dict[str, str]]:
    return tomllib.loads(TEXTS.read_text("utf-8"))


@cache
def load() -> dict[str, str]:
    """De Engelse tekst bij elke Nederlandse, uit beide delen van het bestand."""
    return {dutch: text for part in _parts().values() for dutch, text in part.items()}


def translate(text: str) -> str:
    """De Engelse vaste tekst. Een onbekende tekst geeft een `KeyError`."""
    return load()[text]


def localize(dataset: Dataset) -> tuple[Dataset, frozenset[str]]:
    """De dataset om in het Engels te tonen, en alle teksten daaruit die Nederlands bleven.

    Lijsten houden hun volgorde. ID's, soorten, fasen en datums blijven gelijk. Een link naar
    EUR-Lex wijst naar de Engelse pagina als de bron van dat stuk een Engelse titel heeft. Bepaal
    de sectoren vooraf: de sectortabel kent alleen de Nederlandse onderwerpen.
    """
    raw = dataset.raw["eu-cellar"]
    steps, amended = _filled(raw.get("labels_en", {})), _filled(raw.get("amended_en", {}))
    subjects, bodies = subject_names(dataset), _names(raw, "corporate-body")
    keywords = {rule["naam"] for rule in sectors.load().keywords.values()}
    dutch = keywords - subjects.keys()
    items = raw["proposals"] | raw["acts"]
    titles = _filled({celex: item["titles"].get("ENG", "") for celex, item in items.items()})
    kinds = {dutch: translate(dutch) for dutch in _document_kinds()}

    def show(text: str, english: str | None) -> str:
        if english is None:
            dutch.add(text)
            return text
        return english

    def own(field: str, text: str) -> str:
        return show(text, _own(field, text))

    def link(url: str) -> str:
        celex = _celex(url)
        return url.replace("/NL/", "/EN/", 1) if celex in titles or celex in amended else url

    def titled(item: dict, english: str | None) -> dict:
        if item["language"] == "en":  # De bron had alleen een Engelse titel.
            return item
        language = "nl" if english is None else "en"
        return item | {"title": show(item["title"], english), "language": language}

    def step(event: dict, field: str) -> dict:
        # Een code van EUR-Lex heeft hoofdletters, zoals `PUB_OJ`. Een stap van LexScope niet.
        own_step = event["kind"].islower()
        english = _own(field, event["label"]) if own_step else steps.get(f"event/{event['kind']}")
        return event | {
            "label": show(event["label"], english),
            "note": own("toelichting", event["note"]),
            "url": link(event["url"]),
        }

    def relation(item: dict) -> dict:
        note, target = item["note"], item["target"]
        if item["kind"] == "genoemd-kamerstuk":
            english = _own("relatie", note)
        elif item["kind"] == "nederlandse-omzetting":
            place, comma, rest = note.partition(",")
            english = translate(place) + comma + rest if place == texts.NO_JOURNAL else None
        else:  # Zonder titel staat er het nummer, of niets.
            english = amended.get(target, note if note in ("", target) else None)
        return item | {"note": show(note, english), "url": link(item["url"])}

    def localized(record: dict) -> dict:
        european = record["origin"] == "eu"
        by_name = {item["title"]: titles.get(item["id"]) for item in record["documents"]}
        # Het adres wijst naar het stuk waarvan `normalize` de titel nam.
        return titled(record, titles.get(_celex(record["url"]))) | {
            "url": link(record["url"]),
            "alternative_titles": [show(t, by_name.get(t)) for t in record["alternative_titles"]],
            "subjects": [
                show(name, subjects.get(name) if european else None) for name in record["subjects"]
            ],
            "responsible": [
                show(name, bodies.get(name) if european else _own("indiener", name))
                for name in record["responsible"]
            ],
            "institutions": [
                show(name, bodies.get(name) if european else None)
                for name in record["institutions"]
            ],
            "status": record["status"]
            | {"uncertainty": own("onzekerheid", record["status"]["uncertainty"])},
            "quality_notes": [own("kwaliteit", note) for note in record["quality_notes"]],
            "events": [step(event, f"stap-{record['origin']}") for event in record["events"]],
            "documents": [
                titled(item, titles.get(item["id"]))
                | {"kind": show(item["kind"], kinds.get(item["kind"])), "url": link(item["url"])}
                for item in record["documents"]
            ],
            "relations": [relation(item) for item in record["relations"]],
        }

    records = {key: localized(record) for key, record in dataset.records.items()}
    sources = {}
    for key, state in dataset.sources.items():
        sources[key] = state | {
            field: show(state[field], load().get(state[field])) for field in ("name", "content")
        }
        if state["last_error"]:
            dutch.add(state["last_error"]["message"])
    for item in dataset.voorhang.get("items", []):
        dutch |= {item["subject"], item["article"]}
    return replace(dataset, records=records, sources=sources), frozenset(dutch - {""})


def subject_names(dataset: Dataset) -> dict[str, str]:
    """De officiële Engelse naam bij Europese onderwerpen, en bij trefwoorden in de sectortabel."""
    raw = dataset.raw["eu-cellar"]
    english = _filled(raw.get("labels_en", {}))
    keywords = {
        rule["naam"]: english[f"eurovoc/{code}"]
        for code, rule in sectors.load().keywords.items()
        if f"eurovoc/{code}" in english
    }
    return keywords | _names(raw, "subject-matter")


def _names(raw: dict, table: str) -> dict[str, str]:
    """Nederlandse naam naar Engelse. Een dossier heeft alleen de naam, niet de code.

    Hoort een naam bij codes met een verschillend Engels, dan is niet te zeggen welk Engels klopt.
    Alleen een ander gebruik van hoofdletters telt niet als verschil.
    """
    found, english = defaultdict(set), _filled(raw.get("labels_en", {}))
    for code, dutch in raw["labels"].items():
        if code.startswith(f"{table}/"):
            found[dutch].add(english.get(code, ""))
    return {
        dutch: max(names)
        for dutch, names in found.items()
        if all(names) and len({name.casefold() for name in names}) == 1
    }


def _celex(url: str) -> str:
    """Het CELEX-nummer in een adres van EUR-Lex, of leeg."""
    match = EUR_LEX.fullmatch(url)
    return unquote(match[1]) if match else ""


def _filled(found: dict[str, str]) -> dict[str, str]:
    """Zonder lege teksten: een lege Engelse titel of naam telt als ontbrekend."""
    return {key: text for key, text in found.items() if text.strip()}


def _own(field: str, text: str) -> str | None:
    """De Engelse versie van een tekst die LexScope zelf in dit veld zet, ook als die is ingevuld.

    Een woord van een bron kan toevallig op een vaste tekst lijken. Zoek daarom alleen in de
    teksten van het veld.
    """
    for dutch in OWN[field]:
        if match := _pattern(dutch).fullmatch(text):
            return translate(dutch).format(**match.groupdict())
    return None


@cache
def _pattern(dutch: str) -> re.Pattern:
    """De tekst als patroon, dat op een invulplek alleen nummers of een datum toelaat."""
    return re.compile(
        re.sub(
            r"\\\{(\w+)\\\}", lambda place: f"(?P<{place[1]}>{VALUES[place[1]]})", re.escape(dutch)
        )
    )


@cache
def _document_kinds() -> frozenset[str]:
    """Soorten van LexScope, en die van de Tweede Kamer waarvan een mens het Engels goedkeurde."""
    others = frozenset().union(*(found for field, found in OWN.items() if field != "document"))
    return OWN["document"] | (_parts()["dossiers"].keys() - others)
