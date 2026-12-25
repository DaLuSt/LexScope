"""EU-dossiers uit Cellar: voorstel, procedure en vastgestelde handeling."""

import re
from collections import defaultdict
from urllib.parse import quote

from lexscope.model import DateStatus, Document, Dossier, Event, Phase, Relation, Status
from lexscope.normalize import CELLAR
from lexscope.normalize.effective import phase_in_force

KINDS = {
    "PROP_REG": "verordening",
    "REG": "verordening",
    "PROP_DIR": "richtlijn",
    "DIR": "richtlijn",
}
ADOPTION = {"APR_R2_POS_CONSIL_byEP", "ADP_FRM_byCONSIL", "SIGN_byEP_CONSIL"}
COUNCIL_APPROVES = "APR_R1_byCONSIL"  # Goedkeuring van het standpunt van het Parlement.
PARLIAMENT_POSITION = {"ADP_R1_POS_byEP", "AMEND_R1_byEP", "VOTE_byEP"}
PROVISIONAL = re.compile(r"(ENDORSE|APR)_AGRPROV")
PENDING = re.compile(r"by(EP|CONSIL|COREPER)")
NOT_A_DATE = {"1001-01-01", "9999-12-31"}  # Opvulwaarden van de bron.
UNLINKED = (
    "De bron meldt dat de wet is gepubliceerd, maar LexScope heeft de "
    "vastgestelde tekst niet aan dit voorstel kunnen koppelen."
)


def normalize(data: dict, today: str) -> list[Dossier]:
    labels = data["labels"]
    titles = data.get("amended", {})  # Ontbreekt in gegevens van vóór regelversie 7.
    adopted = defaultdict(list)
    for act in sorted(data["acts"].values(), key=lambda act: (act["published"][0], act["celex"])):
        for proposal in act["adopts"]:
            adopted[proposal].append(act)
    procedures = defaultdict(list)
    for proposal in sorted(
        data["proposals"].values(), key=lambda item: (item["document_date"][0], item["celex"])
    ):
        procedures[_identity(proposal)].append(proposal)
    dossiers = []
    for identity, proposals in procedures.items():
        dossier = _procedure_dossier(identity, proposals, labels)
        acts = {act["celex"]: act for item in proposals for act in adopted[item["celex"]]}
        for act in acts.values():
            _add_act(dossier, act, titles)
        dossier.status = _status(dossier, proposals[-1], list(acts.values()), today)
        dossiers.append(dossier)
    for celex, act in data["acts"].items():
        if any(proposal in data["proposals"] for proposal in act["adopts"]):
            continue
        dossier = _start(f"eu-{celex}", act, labels)
        _add_act(dossier, act, titles)
        dossier.status = _status(dossier, {}, [act], today)
        dossiers.append(dossier)
    _add_measures(dossiers, data["measures"])
    for dossier in dossiers:
        dossier.finish()
    return dossiers


def _link(celex: str) -> str:
    return f"https://eur-lex.europa.eu/legal-content/NL/TXT/?uri=CELEX:{quote(celex)}"


def _title(item: dict) -> tuple[str, str]:
    language = "NLD" if "NLD" in item["titles"] else "ENG"
    return item["titles"][language], {"NLD": "nl", "ENG": "en"}[language]


def _names(codes: list[str], labels: dict[str, str], table: str) -> list[str]:
    return sorted({labels.get(f"{table}/{code}", code) for code in codes})


def _start(identifier: str, item: dict, labels: dict[str, str]) -> Dossier:
    title, language = _title(item)
    service = item.get("service", [])
    return Dossier(
        id=identifier,
        origin="eu",
        kind=KINDS[item["type"][0]],
        title=title,
        language=language,
        url=_link(item["celex"]),
        identifiers={},
        subjects=_names(item.get("subjects", []), labels, "subject-matter"),
        responsible=_names(service or item.get("authors", []), labels, "corporate-body"),
        institutions=_names(item.get("authors", []), labels, "corporate-body"),
    )


def _add_document(dossier: Dossier, item: dict, kind: str, day: str) -> None:
    title, language = _title(item)
    dossier.identifiers.setdefault("celex", []).append(item["celex"])
    keywords = {uri.rpartition("/")[2] for uri in item.get("eurovoc", [])}
    dossier.eurovoc = sorted({*dossier.eurovoc, *keywords})
    for identifier in item.get("identifiers", []):
        if match := re.fullmatch(r"comnat:COM_(\d{4})_0*(\d+)_FIN", identifier):
            dossier.identifiers.setdefault("com", []).append(f"COM({match[1]}) {match[2]}")
    dossier.documents.append(
        Document(item["celex"], title, kind, day, CELLAR, _link(item["celex"]), language)
    )


def _identity(proposal: dict) -> str:
    """Het dossier-ID. Kies bij meer dan één procedure die uit het jaar van het voorstel.

    Een nieuw voorstel heeft soms nog geen procedure. Dan geldt voorlopig het CELEX-nummer.
    """
    codes = proposal.get("procedure")
    if not codes:
        return f"eu-{proposal['celex']}"
    year = proposal["celex"][1:5]
    code = next((code for code in codes if code.startswith(year)), codes[0])
    return f"eu-{code.replace('/', '-').lower()}"


def _procedure_dossier(identity: str, proposals: list[dict], labels: dict[str, str]) -> Dossier:
    """Eén dossier per procedure. Het meest recente voorstel staat achteraan en is leidend."""
    dossier = _start(identity, proposals[-1], labels)
    known = list(dict.fromkeys(code for item in proposals for code in item.get("procedure", [])))
    if known:
        dossier.identifiers["procedure"] = known
    for proposal in proposals:
        _add_document(dossier, proposal, "Voorstel van de Commissie", proposal["document_date"][0])
    if len(proposals) > 1:
        numbers = ", ".join(proposal["celex"] for proposal in proposals)
        dossier.quality_notes.append(
            f"Deze procedure heeft meer dan één voorstel: {numbers}. "
            "De status volgt uit het meest recente voorstel."
        )
    for event in (event for proposal in proposals for event in proposal["events"]):
        dossier.events.append(
            Event(
                event["type"],
                labels.get(f"event/{event['type']}", event["type"]),
                event["date"],
                DateStatus.ESTABLISHED,
                CELLAR,
                dossier.url,
            )
        )
    # De stap van de Commissie volgt in de bron soms later dan het voorstel zelf.
    if not any(event.kind.endswith("byCOM") for event in dossier.events):
        day, state = proposals[0]["document_date"][0], DateStatus.ESTABLISHED
        dossier.events.append(
            Event("voorstel", "Datum van het voorstel", day, state, CELLAR, dossier.url)
        )
    if len(known) > 1:
        dossier.contradict(
            "De bron koppelt dit voorstel aan meer dan één procedure: "
            f"{', '.join(known)}. "
            "De tijdlijn kan gebeurtenissen van beide bevatten."
        )
    return dossier


def _add_act(dossier: Dossier, act: dict, titles: dict[str, str]) -> None:
    published = act["published"][0]
    kind = KINDS[act["type"][0]].capitalize()
    _add_document(dossier, act, f"Vastgestelde {kind.lower()}", published)
    title, language = _title(act)
    if title != dossier.title:
        dossier.alternative_titles.append(dossier.title)
        dossier.title, dossier.language = title, language
    dossier.url = url = _link(act["celex"])

    def event(kind: str, label: str, day: str) -> None:
        dossier.events.append(Event(kind, label, day, DateStatus.ESTABLISHED, CELLAR, url))

    event("vastgesteld", "Datum van de handeling", act["document_date"][0])
    event("gepubliceerd", "Gepubliceerd in het Publicatieblad", published)
    for day in _dates(act["in_force"]):
        event("in-werking", "Inwerkingtreding", day)
    for day in _dates(act["application"]):
        event("toepassing", "Van toepassing", day)
    ends = act.get("end_of_validity", [])
    for day in _dates(ends):
        partly = " van een deel" if day < max(ends) else ""
        event("einde-geldigheid", f"Einde van de geldigheid{partly}", day)
    deadlines = _dates(act.get("transposition_deadlines", []))
    dossier.transposition_deadlines = sorted({*dossier.transposition_deadlines, *deadlines})
    for day in deadlines:
        event("omzettingstermijn", "Uiterste datum voor omzetting in nationaal recht", day)
    for proposal in act["adopts"]:
        if proposal not in dossier.identifiers["celex"]:
            dossier.relations.append(
                Relation("vastgesteld-voorstel", proposal, CELLAR, _link(proposal))
            )
    for celex in act.get("amends", []):
        note = titles.get(celex, celex)
        dossier.relations.append(Relation("wijzigt", celex, CELLAR, _link(celex), note))


def _dates(values: list[str]) -> list[str]:
    return [value for value in values if value not in NOT_A_DATE]


def _status(dossier: Dossier, proposal: dict, acts: list[dict], today: str) -> Status:
    flags = {name: proposal.get(f"flag_{name}", []) for name in ("pending", "adopted", "withdrawn")}
    if acts:
        # Onderdelen kunnen eerder vervallen; pas na de laatste einddatum is de handeling ongeldig.
        end = max((day for act in acts for day in act.get("end_of_validity", [])), default="")
        if end not in {"", *NOT_A_DATE} and end < today:
            return Status(Phase.EXPIRED, end, CELLAR)
        started = [day for act in acts for day in _dates(act["in_force"]) or [None]]
        if found := phase_in_force(started, today):
            return Status(*found, CELLAR)
        return Status(Phase.PUBLISHED, acts[-1]["published"][0], CELLAR)

    past = [event for event in dossier.events if event.date and event.date <= today]
    adoption = _adoption(dossier, past)
    if "1" in flags["withdrawn"] and "0" not in flags["withdrawn"]:
        if "1" in flags["pending"]:
            dossier.contradict("De bron markeert dit voorstel als lopend én als ingetrokken.")
        return Status(Phase.WITHDRAWN, None, CELLAR, "De bron vermeldt geen datum van intrekking.")
    if adoption:
        # De vlag "lopend" loopt achter tot de publicatie en telt hier niet als tegenspraak.
        if journal := [event.date for event in past if event.kind == "PUB_OJ"]:
            return Status(Phase.PUBLISHED, max(journal), CELLAR, UNLINKED)
        return Status(Phase.ADOPTED, max(adoption), CELLAR, "Publicatie nog niet gevonden.")
    if "1" in flags["adopted"] and "0" not in flags["adopted"]:
        return Status(Phase.ADOPTED, None, CELLAR, "De bron vermeldt geen datum van vaststelling.")
    if agreement := [event.date for event in past if PROVISIONAL.match(event.kind)]:
        return Status(Phase.PROVISIONAL, min(agreement), CELLAR, "Nog niet formeel vastgesteld.")
    if steps := [event.date for event in past if PENDING.search(event.kind)]:
        return Status(Phase.EU_PENDING, min(steps), CELLAR)
    return Status(Phase.PROPOSED, proposal["document_date"][0], CELLAR)


def _adoption(dossier: Dossier, past: list[Event]) -> list[str]:
    dates = [event.date for event in past if event.kind in ADOPTION]
    positions = [event.date for event in past if event.kind in PARLIAMENT_POSITION]
    for event in past:
        if event.kind != COUNCIL_APPROVES:
            continue
        if positions and min(positions) <= event.date:
            dates.append(event.date)
        else:
            dossier.contradict(
                f"De bron meldt op {event.date} goedkeuring door de Raad van een standpunt van het "
                "Parlement, maar dat standpunt ontbreekt. Dit telt niet als vaststelling."
            )
    return dates


def _add_measures(dossiers: list[Dossier], measures: list[dict]) -> None:
    """Koppel door Nederland gemelde omzetting aan de richtlijn."""
    by_celex = {
        celex: dossier for dossier in dossiers for celex in dossier.identifiers.get("celex", [])
    }
    for measure in measures:
        if dossier := by_celex.get(measure["directive"]):
            place = measure["journal"].partition(" (")[0] or "Publicatieblad niet vermeld"
            details = [place, measure["number"], *_dates([measure["date"]])]
            dossier.relations.append(
                Relation(
                    "nederlandse-omzetting",
                    measure["measure"],
                    CELLAR,
                    _link(measure["directive"]),
                    ", ".join(filter(None, details)),
                )
            )
