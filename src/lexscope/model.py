"""Het interne gegevensmodel. Een dossier staat centraal; de status volgt uit gebeurtenissen."""

from dataclasses import asdict, dataclass, field
from enum import StrEnum


class DateStatus(StrEnum):
    ESTABLISHED = "vastgesteld"
    EXPECTED = "verwacht"
    UNKNOWN = "onbekend"


class Quality(StrEnum):
    OK = "in orde"
    CONTRADICTORY = "tegenstrijdig"


class Phase(StrEnum):
    # Nederland
    SUBMITTED = "ingediend"
    TK_PENDING = "in behandeling bij de Tweede Kamer"
    TK_ADOPTED = "aangenomen door de Tweede Kamer"
    EK_DECIDED = "besluit Eerste Kamer genomen"
    EK_ADOPTED = "aangenomen door de Eerste Kamer"
    REJECTED = "verworpen"
    ENDED = "beëindigd, reden onbekend"
    # Europese Unie
    PROPOSED = "voorstel"
    EU_PENDING = "in behandeling bij Parlement en Raad"
    PROVISIONAL = "voorlopig akkoord"
    ADOPTED = "vastgesteld"
    WITHDRAWN = "ingetrokken"
    # Beide
    PUBLISHED = "gepubliceerd"
    PARTLY_IN_FORCE = "gedeeltelijk in werking"
    IN_FORCE = "in werking"
    EXPIRED = "niet meer geldig"


@dataclass(frozen=True)
class Event:
    kind: str
    label: str
    date: str | None
    date_status: DateStatus
    source: str
    url: str
    note: str = ""


@dataclass(frozen=True)
class Document:
    id: str
    title: str
    kind: str
    date: str | None
    source: str
    url: str
    language: str = "nl"


@dataclass(frozen=True)
class Relation:
    """Een door een officiële bron vastgelegde relatie met iets buiten dit dossier."""

    kind: str
    target: str
    source: str
    url: str
    note: str = ""
    date: str | None = None  # Alleen bij verval van rechtswege, en alleen als die dag bekend is.


@dataclass(frozen=True)
class Status:
    phase: Phase
    date: str | None
    source: str
    uncertainty: str = ""


@dataclass
class Dossier:
    id: str
    origin: str  # "nl" of "eu"
    kind: str
    title: str
    url: str
    language: str = "nl"
    alternative_titles: list[str] = field(default_factory=list)
    identifiers: dict[str, list[str]] = field(default_factory=dict)
    subjects: list[str] = field(default_factory=list)
    eurovoc: list[str] = field(default_factory=list)  # Codes van trefwoorden, alleen bij de EU.
    responsible: list[str] = field(default_factory=list)
    institutions: list[str] = field(default_factory=list)
    status: Status | None = None
    events: list[Event] = field(default_factory=list)
    documents: list[Document] = field(default_factory=list)
    relations: list[Relation] = field(default_factory=list)
    transposition_deadlines: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    source_modified: str | None = None
    quality: Quality = Quality.OK
    quality_notes: list[str] = field(default_factory=list)

    def contradict(self, note: str) -> None:
        self.quality = Quality.CONTRADICTORY
        self.quality_notes.append(note)

    def finish(self) -> None:
        """Zet gebeurtenissen en documenten op datum, en relaties op soort en nummer.

        Onbekende datums komen achteraan.
        """
        self.events = sorted(
            dict.fromkeys(self.events),
            key=lambda e: (e.date is None, e.date or "", e.kind, e.label),
        )
        self.documents = sorted(
            dict.fromkeys(self.documents), key=lambda d: (d.date is None, d.date or "", d.id)
        )
        self.relations = sorted(dict.fromkeys(self.relations), key=lambda r: (r.kind, r.target))
        self.sources = sorted({e.source for e in self.events} | {d.source for d in self.documents})

    def to_dict(self) -> dict:
        record = asdict(self)
        for relation in record["relations"]:
            if relation["date"] is None:
                del relation["date"]
        return record
