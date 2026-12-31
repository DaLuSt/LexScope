"""EU-dossiers uit Cellar: voorstel, procedure en vastgestelde handeling."""

import re
from collections import defaultdict
from urllib.parse import quote

from lexscope.model import DateStatus, Document, Dossier, Event, Phase, Relation, Status
from lexscope.normalize import CELLAR, texts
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
ADOPTED = {"verordening": texts.ADOPTED_REGULATION, "richtlijn": texts.ADOPTED_DIRECTIVE}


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


def eur_lex_url(celex: str) -> str:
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
        url=eur_lex_url(item["celex"]),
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
        Document(item["celex"], title, kind, day, CELLAR, eur_lex_url(item["celex"]), language)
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
        _add_document(dossier, proposal, texts.COMMISSION_PROPOSAL, proposal["document_date"][0])
    if len(proposals) > 1:
        numbers = ", ".join(proposal["celex"] for proposal in proposals)
        dossier.quality_notes.append(texts.SEVERAL_PROPOSALS.format(numbers=numbers))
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
        dossier.events.append(Event("voorstel", texts.PROPOSED, day, state, CELLAR, dossier.url))
    if len(known) > 1:
        dossier.contradict(texts.SEVERAL_PROCEDURES.format(numbers=", ".join(known)))
    return dossier


def _add_act(dossier: Dossier, act: dict, titles: dict[str, str]) -> None:
    published = act["published"][0]
    _add_document(dossier, act, ADOPTED[KINDS[act["type"][0]]], published)
    title, language = _title(act)
    if title != dossier.title:
        dossier.alternative_titles.append(dossier.title)
        dossier.title, dossier.language = title, language
    dossier.url = url = eur_lex_url(act["celex"])

    def event(kind: str, label: str, day: str) -> None:
        dossier.events.append(Event(kind, label, day, DateStatus.ESTABLISHED, CELLAR, url))

    event("vastgesteld", texts.ACT_DATE, act["document_date"][0])
    event("gepubliceerd", texts.PUBLISHED_EU, published)
    for day in _dates(act["in_force"]):
        event("in-werking", texts.IN_FORCE, day)
    for day in _dates(act["application"]):
        event("toepassing", texts.APPLICABLE, day)
    ends = act.get("end_of_validity", [])
    for day in _dates(ends):
        partly = day < max(ends)
        label = texts.END_OF_VALIDITY_PARTLY if partly else texts.END_OF_VALIDITY
        event("einde-geldigheid", label, day)
    deadlines = _dates(act.get("transposition_deadlines", []))
    dossier.transposition_deadlines = sorted({*dossier.transposition_deadlines, *deadlines})
    for day in deadlines:
        event("omzettingstermijn", texts.TRANSPOSITION, day)
    for proposal in act["adopts"]:
        if proposal not in dossier.identifiers["celex"]:
            dossier.relations.append(
                Relation("vastgesteld-voorstel", proposal, CELLAR, eur_lex_url(proposal))
            )
    for celex in act.get("amends", []):
        note = titles.get(celex, celex)
        dossier.relations.append(Relation("wijzigt", celex, CELLAR, eur_lex_url(celex), note))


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
            dossier.contradict(texts.PENDING_AND_WITHDRAWN)
        return Status(Phase.WITHDRAWN, None, CELLAR, texts.NO_WITHDRAWAL_DATE)
    if adoption:
        # De vlag "lopend" loopt achter tot de publicatie en telt hier niet als tegenspraak.
        if journal := [event.date for event in past if event.kind == "PUB_OJ"]:
            return Status(Phase.PUBLISHED, max(journal), CELLAR, texts.UNLINKED)
        return Status(Phase.ADOPTED, max(adoption), CELLAR, texts.NOT_PUBLISHED)
    if "1" in flags["adopted"] and "0" not in flags["adopted"]:
        return Status(Phase.ADOPTED, None, CELLAR, texts.NO_ADOPTION_DATE)
    if agreement := [event.date for event in past if PROVISIONAL.match(event.kind)]:
        return Status(Phase.PROVISIONAL, min(agreement), CELLAR, texts.NOT_ADOPTED)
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
            dossier.contradict(texts.POSITION_MISSING.format(day=event.date))
    return dates


def _add_measures(dossiers: list[Dossier], measures: list[dict]) -> None:
    """Koppel door Nederland gemelde omzetting aan de richtlijn."""
    by_celex = {
        celex: dossier for dossier in dossiers for celex in dossier.identifiers.get("celex", [])
    }
    for measure in measures:
        if dossier := by_celex.get(measure["directive"]):
            place = measure["journal"].partition(" (")[0] or texts.NO_JOURNAL
            details = [place, measure["number"], *_dates([measure["date"]])]
            dossier.relations.append(
                Relation(
                    "nederlandse-omzetting",
                    measure["measure"],
                    CELLAR,
                    eur_lex_url(measure["directive"]),
                    ", ".join(filter(None, details)),
                )
            )
