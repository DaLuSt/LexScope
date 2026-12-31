"""JSON-schema van een opgeslagen dossier, afgeleid van de waarden in het gegevensmodel."""

from jsonschema import Draft202012Validator

from lexscope.model import DateStatus, Phase, Quality
from lexscope.normalize import BUDGET, BWB, CELLAR, STAATSBLAD, TWEEDE_KAMER

TEXT = {"type": "string", "minLength": 1}
TEXTS = {"type": "array", "items": TEXT, "uniqueItems": True}
DAY = {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$"}
MAYBE_DAY = {"anyOf": [DAY, {"type": "null"}]}
SOURCE = {"enum": [TWEEDE_KAMER, STAATSBLAD, BWB, CELLAR]}
URL = {
    "type": "string",
    "pattern": r"^https://(www\.tweedekamer\.nl|zoek\.officielebekendmakingen\.nl"
    r"|wetten\.overheid\.nl|eur-lex\.europa\.eu)/",
}


def _object(**properties) -> dict:
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


def _list(**properties) -> dict:
    return {"type": "array", "items": _object(**properties)}


DOSSIER = _object(
    id={
        "type": "string",
        "pattern": r"^(nl-(\d+(-[A-Z]+)?|stb-\d{4}-\d+)"
        r"|eu-(\d{4}-\d{4}-[a-z]+|\d{5}([RL]|PC)\d{4}))$",
    },
    origin={"enum": ["nl", "eu"]},
    kind={
        "enum": ["wet", "rijkswet", "amvb", "rijks-amvb", BUDGET, "verordening", "richtlijn"],
    },
    title=TEXT,
    url=URL,
    language={"enum": ["nl", "en"]},
    alternative_titles=TEXTS,
    identifiers={
        "type": "object",
        "additionalProperties": {**TEXTS, "minItems": 1},
        "minProperties": 1,
    },
    subjects=TEXTS,
    eurovoc=TEXTS,
    responsible=TEXTS,
    institutions=TEXTS,
    status=_object(
        phase={"enum": list(Phase)}, date=MAYBE_DAY, source=SOURCE, uncertainty={"type": "string"}
    ),
    events={
        **_list(
            kind=TEXT,
            label=TEXT,
            date=MAYBE_DAY,
            date_status={"enum": list(DateStatus)},
            source=SOURCE,
            url=URL,
            note={"type": "string"},
            discovered=DAY,
        ),
        "minItems": 1,
    },
    documents={
        **_list(
            id=TEXT,
            title=TEXT,
            kind=TEXT,
            date=MAYBE_DAY,
            source=SOURCE,
            url=URL,
            language={"enum": ["nl", "en"]},
        ),
        "minItems": 1,
    },
    relations=_list(kind=TEXT, target=TEXT, source=SOURCE, url=URL, note={"type": "string"}),
    transposition_deadlines={"type": "array", "items": DAY},
    sources={"type": "array", "items": SOURCE, "minItems": 1},
    source_modified={"type": ["string", "null"]},
    quality={"enum": list(Quality)},
    quality_notes=TEXTS,
    first_fetched=DAY,
    last_changed=DAY,
    missing_checks={"type": "integer", "minimum": 0},
)
# Alleen bij verval van rechtswege, en alleen als de dag bekend is.
DOSSIER["properties"]["relations"]["items"]["properties"]["date"] = DAY
VOORHANG = _object(
    id={"type": "string", "pattern": r"^\d{4}Z\d+$"},
    subject=TEXT,
    article=TEXT,
    date=DAY,
    end_date=MAYBE_DAY,
    url=URL,
)
TITLES = {
    "type": "object",
    "properties": {"nl": TEXT, "en": TEXT},
    "additionalProperties": False,
}
EU_RULE = _object(
    id={"type": "string", "pattern": r"^3\d{4}[RL]\d{4}$"},
    titles=TITLES | {"minProperties": 1},
    published=MAYBE_DAY,
    dates={
        "type": "array",
        "minItems": 1,
        "items": _object(
            date=DAY, kind={"enum": ["in_force", "application"]}, partly={"type": "boolean"}
        ),
    },
    based_on={"type": "array", "items": _object(id=TEXT, titles=TITLES, url=URL)},
    url=URL,
)
VALIDATOR = Draft202012Validator(DOSSIER)
VOORHANG_VALIDATOR = Draft202012Validator(VOORHANG)
EU_RULE_VALIDATOR = Draft202012Validator(EU_RULE)


def errors(record: dict, validator: Draft202012Validator = VALIDATOR) -> list[str]:
    return [f"{error.json_path}: {error.message[:200]}" for error in validator.iter_errors(record)]
