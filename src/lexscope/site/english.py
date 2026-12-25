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
EUR_LEX = re.compile(r"(https://eur-lex\.europa\.eu/legal-content)/NL/(TXT/\?uri=CELEX:(.+))")


@cache
def load() -> dict[str, str]:
    """De Engelse tekst bij elke Nederlandse, uit beide delen van het bestand."""
    parts = tomllib.loads(TEXTS.read_text("utf-8"))
    return {dutch: text for part in parts.values() for dutch, text in part.items()}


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
    steps, amended = raw.get("labels_en", {}), raw.get("amended_en", {})
    subjects, bodies = subject_names(dataset), _names(raw, "corporate-body")
    keywords = {rule["naam"] for rule in sectors.load().keywords.values()}
    dutch = keywords - subjects.keys()
    items = raw["proposals"] | raw["acts"]
    in_english = {celex for celex, item in items.items() if "ENG" in item["titles"]} | set(amended)

    def show(text: str, english: str | None) -> str:
        if english is None:
            dutch.add(text)
            return text
        return english

    def own(text: str) -> str:
        return show(text, _own(text))

    def link(url: str) -> str:
        match = EUR_LEX.fullmatch(url)
        return f"{match[1]}/EN/{match[2]}" if match and unquote(match[3]) in in_english else url

    def titled(item: dict, english: str | None) -> dict:
        if item["language"] == "en":  # De bron had alleen een Engelse titel.
            return item
        language = "nl" if english is None else "en"
        return item | {"title": show(item["title"], english), "language": language}

    def step(event: dict) -> dict:
        english = steps.get(f"event/{event['kind']}") or _own(event["label"])
        return event | {
            "label": show(event["label"], english),
            "note": own(event["note"]),
            "url": link(event["url"]),
        }

    def relation(item: dict) -> dict:
        note, target = item["note"], item["target"]
        if item["kind"] == "genoemd-kamerstuk":
            english = _own(note)
        elif item["kind"] == "nederlandse-omzetting":
            place, comma, rest = note.partition(",")
            english = translate(place) + comma + rest if place == texts.NO_JOURNAL else None
        else:  # Zonder titel staat er het nummer, of niets.
            english = amended.get(target, note if note in ("", target) else None)
        return item | {"note": show(note, english), "url": link(item["url"])}

    def localized(record: dict) -> dict:
        european = record["origin"] == "eu"
        titles = _titles(record, raw)
        by_name = {item["title"]: titles[item["id"]] for item in _leading_last(record, raw)}

        def names(found: list[str]) -> list[str]:
            return [show(name, bodies.get(name) if european else _own(name)) for name in found]

        return titled(record, by_name.get(record["title"])) | {
            "url": link(record["url"]),
            "alternative_titles": [show(t, by_name.get(t)) for t in record["alternative_titles"]],
            "subjects": [
                show(name, subjects.get(name) if european else None) for name in record["subjects"]
            ],
            "responsible": names(record["responsible"]),
            "institutions": names(record["institutions"]),
            "status": record["status"] | {"uncertainty": own(record["status"]["uncertainty"])},
            "quality_notes": [own(note) for note in record["quality_notes"]],
            "events": [step(event) for event in record["events"]],
            "documents": [
                titled(item, titles[item["id"]])
                | {"kind": own(item["kind"]), "url": link(item["url"])}
                for item in record["documents"]
            ],
            "relations": [relation(item) for item in record["relations"]],
        }

    records = {key: localized(record) for key, record in dataset.records.items()}
    sources = {}
    for key, state in dataset.sources.items():
        sources[key] = state | {"name": own(state["name"]), "content": own(state["content"])}
        if state["last_error"]:
            dutch.add(state["last_error"]["message"])
    for item in dataset.voorhang.get("items", []):
        dutch |= {item["subject"], item["article"]}
    return replace(dataset, records=records, sources=sources), frozenset(dutch - {""})


def subject_names(dataset: Dataset) -> dict[str, str]:
    """De officiële Engelse naam bij Europese onderwerpen, en bij trefwoorden in de sectortabel."""
    raw = dataset.raw["eu-cellar"]
    english = raw.get("labels_en", {})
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
    found = defaultdict(set)
    for code, dutch in raw["labels"].items():
        if code.startswith(f"{table}/"):
            found[dutch].add(raw.get("labels_en", {}).get(code, ""))
    return {
        dutch: max(names)
        for dutch, names in found.items()
        if all(names) and len({name.casefold() for name in names}) == 1
    }


def _titles(record: dict, raw: dict) -> dict[str, str | None]:
    """De Engelse titel per document. Een Nederlands stuk heeft er geen."""
    items = raw["proposals"] | raw["acts"]
    found = {item["id"]: items.get(item["id"]) for item in record["documents"]}
    return {key: item["titles"].get("ENG") if item else None for key, item in found.items()}


def _leading_last(record: dict, raw: dict) -> list[dict]:
    """De documenten, met achteraan het stuk waarvan `normalize` de titel van het dossier nam."""
    return sorted(
        record["documents"],
        key=lambda item: (item["id"] in raw["acts"], item["date"] or "", item["id"]),
    )


@cache
def _own(text: str) -> str | None:
    """De Engelse versie van een tekst die LexScope in een dossier zet, ook als die is ingevuld."""
    if not text or text in load():
        return load().get(text, "")
    for pattern, english in _patterns():
        if match := pattern.fullmatch(text):
            return english.format(**match.groupdict())
    return None


@cache
def _patterns() -> list[tuple[re.Pattern, str]]:
    """Elke tekst met een invulplek, als patroon dat de ingevulde waarde teruggeeft."""
    return [
        (re.compile(re.sub(r"\\\{(\w+)\\\}", r"(?P<\1>.+)", re.escape(dutch))), english)
        for dutch, english in load().items()
        if re.search(r"\{\w+\}", dutch)
    ]
