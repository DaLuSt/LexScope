"""Nederlandse dossiers uit Tweede Kamer, Staatsblad en Basiswettenbestand."""

import re
from collections import defaultdict
from urllib.parse import urlencode

from lexscope.model import DateStatus, Document, Dossier, Event, Phase, Relation, Status
from lexscope.normalize import BUDGET, BWB, LAPSES, STAATSBLAD, TWEEDE_KAMER
from lexscope.normalize.effective import phase_in_force

LAWS = {"Wet": "wet", "Rijkswet": "rijkswet"}
DECREES = {"AMvB": "amvb", "RijksAMvB": "rijks-amvb"}
REGULATION = "https://wetten.overheid.nl/"
INTRODUCED, REPEALED = "nieuwe-regeling", "intrekking-regeling"
# Een onbekende soort geeft geen relatie: dan is niet zeker wat de publicatie deed.
AMENDED = {"wijziging", "nieuw", "vervallen", "vernummering", "vernummerd-wijziging"}
BUDGET_CASE = "Begroting"
# Het nummer van een begroting, zoals 36800-XV. Zonder toevoeging hoort het bij een hele reeks.
BUDGET_NUMBER = re.compile(r"(?:kst-)?(\d+)(?:[-;]([A-Z]+))?")
BUDGET_SUBJECT = "Financiën | Begroting"
BUDGET_TITLE = re.compile(r"begrotingssta(at|ten)|slotwet", re.IGNORECASE)

OUTCOMES = {
    "Stemmen - aangenomen": ("tk-aangenomen", "Aangenomen door de Tweede Kamer"),
    "Stemmen - zonder stemming aannemen": (
        "tk-aangenomen",
        "Zonder stemming aangenomen door de Tweede Kamer",
    ),
    "Stemmen - verworpen": ("tk-verworpen", "Verworpen door de Tweede Kamer"),
}
REFERRALS = (
    "In handen van commissie stellen (algemeen)",
    "In handen van commissie stellen (initiatiefwetgeving)",
)
MEETINGS = {
    "Inbreng verslag (wetsvoorstel)": "Commissie levert inbreng voor het verslag",
    "Wetgevingsoverleg": "Wetgevingsoverleg",
    "Plenair debat (wetgeving)": "Plenair debat",
    "Plenair debat (initiatiefwetgeving)": "Plenair debat",
    "Rondetafelgesprek": "Rondetafelgesprek",
    "Technische briefing": "Technische briefing",
}
PROPOSALS = (
    "Voorstel van wet",
    "Voorstel van wet (initiatiefvoorstel)",
    "Voorstel van wet (tweede lezing)",
)
ADVICE = "Advies Afdeling advisering Raad van State"
# Het advies bij een AMvB. De datum is die van de Staatscourant, niet die van het advies.
GAZETTE_ADVICE = "Advies Raad van State (Staatscourant)"
# Werkt voor elke soort vergadering, ook plenair.
MEETING = "https://www.tweedekamer.nl/debat_en_vergadering/commissievergaderingen/details?id="
SENATE_LETTER = "Brief Eerste Kamer"
UNCLEAR_LETTER = (
    "De Eerste Kamer stuurde daarna een brief over dit voorstel. "
    "Het is niet automatisch te lezen of dat haar besluit is."
)
SENATE_DECISION = "Besluit van de Eerste Kamer gemeld"
SENATE_VOTE = "Besluit van de Eerste Kamer"
SENATE_OUTCOMES = {
    f"{SENATE_DECISION}: aangenomen": Phase.EK_ADOPTED,
    f"{SENATE_DECISION}: verworpen": Phase.REJECTED,
    f"{SENATE_VOTE}: aangenomen": Phase.EK_ADOPTED,
    f"{SENATE_VOTE}: verworpen": Phase.REJECTED,
}
UNREAD_LETTER = "De uitkomst is niet automatisch uit de brief te lezen."
NO_BUDGET_DATE = (
    "LexScope kent de ingangsdatum niet: bij een begrotingswet staat die alleen in de wettekst."
)
ONLY_TITLE = (
    "Het Staatsblad geeft bij deze wet een ander onderwerp dan begroting, en LexScope heeft geen "
    "bijbehorende zaak van de Tweede Kamer. Het type volgt alleen uit de titel."
)


def is_budget(publication: dict) -> bool:
    """Begrotings- en slotwetten, voor als er geen zaak van de Tweede Kamer bij is."""
    return BUDGET_SUBJECT in publication["subjects"] or bool(
        BUDGET_TITLE.search(publication["title"])
    )


def normalize(bills: list[dict], publications: list[dict], bwb: dict, today: str) -> list[Dossier]:
    bills = [bill for bill in bills if not _is_estimate(bill)]
    dossiers = [_bill(bill, today) for bill in bills]
    budgets = {dossier.id: dossier for dossier in dossiers if dossier.kind == BUDGET}
    proposals = {dossier.id: dossier for dossier in dossiers if dossier.kind != BUDGET}
    closed = {_number(bill): bill["Afgedaan"] for bill in bills}
    changes = _changes_by_publication(bwb)
    titles = bwb.get("titles", {})  # Ontbreekt in gegevens van vóór regelversie 7.
    grounds = _grounds_by_publication(bwb)
    corrections = _corrections(publications)

    for item in publications:
        if item["type"] in LAWS and (
            (dossier := budgets.get(f"nl-{_budget_number(item)}")) or is_budget(item)
        ):
            if not budgets:
                continue  # Anders krijgen ze eerst een Staatsbladnummer als ID, en later een ander.
            if dossier is None:
                dossier = _published(item, BUDGET)
                if BUDGET_SUBJECT not in item["subjects"]:
                    dossier.quality_notes.append(ONLY_TITLE)
                dossiers.append(dossier)
        elif item["type"] in LAWS:
            number, reason = _own_dossier(item, changes[item["id"]], closed)
            dossier = proposals.get(f"nl-{number}") if number else None
            if dossier is None:
                dossier = _published(item, LAWS[item["type"]])
                if reason:
                    dossier.quality_notes.append(reason)
                dossiers.append(dossier)
        elif item["type"] in DECREES and not _is_appendix(item["id"]):
            dossier = _published(item, DECREES[item["type"]])
            dossiers.append(dossier)
            _add_advice(dossier, item)
            dossier.relations += grounds[item["id"]]
        else:
            continue
        _add_publication(dossier, item, changes[item["id"]], corrections[item["id"]])
        dossier.relations += _amendments(changes[item["id"]], titles)
        dossier.relations += _lapses(changes[item["id"]], titles)

    for dossier in dossiers:
        dossier.status = _status(dossier, closed, today)
        dossier.finish()
    return dossiers


def _is_estimate(bill: dict) -> bool:
    """De raming van de Tweede Kamer zelf heet ook een begroting, maar is geen wet."""
    kinds = {document["Soort"] for document in bill["Document"]}
    return bill["Soort"] == BUDGET_CASE and kinds.isdisjoint(PROPOSALS)


def _number(bill: dict) -> str:
    """Het unieke nummer van het dossier."""
    chamber = bill["Kamerstukdossier"][0]
    if bill["Soort"] == BUDGET_CASE and chamber["Toevoeging"]:
        return f"{chamber['Nummer']}-{chamber['Toevoeging']}"
    return str(chamber["Nummer"])


def _exact(number: str) -> str:
    """Het nummer van een begroting in één schrijfwijze, of leeg."""
    match = BUDGET_NUMBER.fullmatch(number)
    return "-".join(filter(None, match.groups())) if match else ""


def _budget_number(item: dict) -> str:
    """Het nummer als de publicatie er precies één noemt, of leeg."""
    numbers = {_exact(number) for number in item["dossiers"]}
    return numbers.pop() if len(numbers) == 1 else ""


def _bill(bill: dict, today: str) -> Dossier:
    number = _number(bill)
    chamber = bill["Kamerstukdossier"][0]
    kingdom = (chamber["Toevoeging"] or "").startswith("(R")
    budget = bill["Soort"] == BUDGET_CASE
    actors = bill["ZaakActor"]
    dossier = Dossier(
        id=f"nl-{number}",
        origin="nl",
        kind=BUDGET if budget else "rijkswet" if kingdom else "wet",
        title=bill["Titel"].strip(),
        url=f"https://zoek.officielebekendmakingen.nl/dossier/{number}",
        alternative_titles=[bill["Citeertitel"]] if bill["Citeertitel"] else [],
        identifiers={
            "kamerstuk": [number if budget else f"{number} {chamber['Toevoeging'] or ''}".strip()],
            "zaak": [bill["Nummer"]],
        },
        responsible=sorted({_role(a["Functie"]) for a in actors if a["Rol"] == "Indiener"}),
        institutions=sorted({a["Commissie"]["NaamNL"] for a in actors if a["Commissie"]}),
        source_modified=bill["GewijzigdOp"],
    )
    for item in bill["Document"]:
        dossier.documents.append(
            Document(
                id=item["Nummer"],
                title=(item["Onderwerp"] or item["Titel"]).strip(),
                kind=item["Soort"],
                date=item["Datum"][:10],
                source=TWEEDE_KAMER,
                url=document_url(item["Nummer"]),
            )
        )
    # De Kamer heeft lang niet voor elk wetsvoorstel een eigen pagina; elk stuk heeft die wel.
    if proposal := _proposal(dossier.documents):
        dossier.url = proposal.url
    outcomes = {item["Nummer"]: item.get("Uitkomst") for item in bill["Document"]}
    dossier.events += _document_events(dossier.documents, outcomes, bill["Datum"][:10], dossier.url)
    if not any(outcomes.values()) and (vote := _senate_vote(bill.get("Handelingen", []))):
        dossier.events = [e for e in dossier.events if e.kind != vote.kind] + [vote]
    dossier.events += _meeting_events(bill["Besluit"], today)
    return dossier


def _senate_vote(items: list[dict]) -> Event | None:
    """Het besluit volgens de Handelingen, als die het over de uitkomst eens zijn."""
    decided = [item for item in items if item["Uitkomst"]]
    if len({item["Uitkomst"] for item in decided}) != 1:
        return None
    label = f"{SENATE_VOTE}: {decided[0]['Uitkomst']}"
    day, url = decided[0]["Datum"], decided[0]["Url"]
    return Event("ek-besluit", label, day, DateStatus.ESTABLISHED, STAATSBLAD, url)


def document_url(number: str) -> str:
    query = urlencode({"id": number, "did": number})
    return f"https://www.tweedekamer.nl/kamerstukken/detail?{query}"


def _role(function: str | None) -> str:
    if not function:
        return "Onbekend"
    return "Leden van de Tweede Kamer" if function == "Tweede Kamerlid" else function


def _proposal(documents: list[Document]) -> Document | None:
    by_date = sorted(documents, key=lambda d: (d.date, d.id))
    return next((d for d in by_date if d.kind in PROPOSALS), None)


def _document_events(
    documents: list[Document], outcomes: dict[str, str | None], opened: str, url: str
) -> list[Event]:
    def event(kind: str, label: str, document: Document) -> Event:
        return Event(kind, label, document.date, DateStatus.ESTABLISHED, TWEEDE_KAMER, document.url)

    events = []
    by_date = sorted(documents, key=lambda d: (d.date, d.id))
    label = "Ingediend bij de Tweede Kamer"
    if proposal := _proposal(documents):
        events.append(event("ingediend", label, proposal))
    else:
        events.append(Event("ingediend", label, opened, DateStatus.ESTABLISHED, TWEEDE_KAMER, url))
    if advice := next((d for d in by_date if d.kind.startswith(ADVICE)), None):
        events.append(event("rvs-advies", "Advies van de Raad van State bij de Kamer", advice))
    for document in by_date:
        if document.kind != SENATE_LETTER:
            continue
        if outcome := outcomes[document.id]:
            events.append(event("ek-besluit", f"{SENATE_DECISION}: {outcome}", document))
        elif document.title.lower().startswith("besluit eerste kamer"):
            events.append(event("ek-besluit", SENATE_DECISION, document))
    return events


def _meeting_events(decisions: list[dict], today: str) -> list[Event]:
    events = []
    for decision in decisions:
        meeting = (decision["Agendapunt"] or {}).get("Activiteit")
        if not meeting or meeting["Status"] == "Geannuleerd":
            continue
        day = meeting["Datum"][:10] if meeting["Datum"] else None
        url = MEETING + meeting["Nummer"]
        planned = meeting["Status"] != "Uitgevoerd"
        if planned and day and day < today:
            continue  # De bron meldt niet of deze vergadering is doorgegaan.
        date_status = DateStatus.EXPECTED if planned else DateStatus.ESTABLISHED
        if day is None:
            date_status = DateStatus.UNKNOWN

        def add(kind: str, label: str, day=day, date_status=date_status, url=url) -> None:
            events.append(Event(kind, label, day, date_status, TWEEDE_KAMER, url))

        if meeting["Soort"] in MEETINGS:
            add("tk-vergadering", MEETINGS[meeting["Soort"]])
        if decision["Status"] != "Besluit" or planned:
            continue
        if decision["Soort"] in OUTCOMES:
            add(*OUTCOMES[decision["Soort"]])
        elif decision["Soort"] in REFERRALS:
            add("tk-commissie", "In handen gesteld van een commissie")
    return events


def _changes_by_publication(bwb: dict) -> dict[str, list[dict]]:
    found: dict[str, list[dict]] = defaultdict(list)
    for regulation, changes in bwb["changes"].items():
        for change in changes:
            found[change["publication"]].append({**change, "regulation": regulation})
    return found


def _grounds_by_publication(bwb: dict) -> dict[str, list[Relation]]:
    """De wettelijke grondslag bij de publicatie die de regeling invoerde.

    De bron noemt bij een grondslag alleen een dag. Wijzigde op die dag ook een andere
    publicatie de regeling, dan is niet zeker van welke van de twee de grondslag is.
    """
    found: dict[str, list[Relation]] = defaultdict(list)
    # `grounds` ontbreekt in gegevens van vóór regelversie 8.
    for regulation, first in bwb.get("grounds", {}).items():
        introduced = {
            change["publication"]
            for change in bwb["changes"][regulation]
            if change["change"] == INTRODUCED and change["date"] == first["visible"]
        }
        if len(introduced) == 1 and first["publications"] == list(introduced):
            relations = found[introduced.pop()]
            known = {relation.target for relation in relations}
            relations += [
                Relation("grondslag", number, BWB, REGULATION + number, name)
                for number, name in first["laws"].items()
                if number not in known
            ]
    return found


def _is_appendix(identifier: str) -> bool:
    return re.fullmatch(r"stb-\d{4}-\d+", identifier) is None


def _corrections(publications: list[dict]) -> dict[str, list[dict]]:
    """Verbeterbladen en bijlagen dragen het nummer van de publicatie waar ze bij horen."""
    found: dict[str, list[dict]] = defaultdict(list)
    for item in publications:
        if _is_appendix(item["id"]):
            found[item["id"].rpartition("-")[0]].append(item)
    return found


def _base(number: str) -> str:
    match = re.match(r"\d+", number)
    return match[0] if match else ""


def _own_dossier(
    item: dict, changes: list[dict], closed: dict[str, bool]
) -> tuple[str | None, str]:
    """Bepaal uit welk Kamerstukdossier een wet voortkomt, met de reden als dat niet lukt."""
    confirmed = {_base(number) for change in changes for number in change["dossiers"]} - {""}
    if len(confirmed) == 1:
        return confirmed.pop(), ""
    if len(confirmed) > 1:
        return None, f"Het BWB noemt meer dan één dossier: {', '.join(sorted(confirmed))}."
    named = {_base(number) for number in item["dossiers"]} - {""}
    if len(named) == 1:
        number = named.pop()
        if closed.get(number, True):
            return number, ""
        return None, f"Dossier {number} loopt volgens de Tweede Kamer nog."
    if named:
        return None, f"Eigen dossier nog niet bevestigd; genoemd zijn {', '.join(sorted(named))}."
    return None, ""


def _published(item: dict, kind: str) -> Dossier:
    return Dossier(
        id=f"nl-{item['id']}",
        origin="nl",
        kind=kind,
        title=item["title"],
        url=item["url"],
        alternative_titles=[item["alternative_title"]] if item["alternative_title"] else [],
        source_modified=item["modified"],
    )


def _own(changes: list[dict]) -> list[dict]:
    """Wat één publicatie zelf doet, van alles waarbij de bron haar noemt.

    Een novelle wijzigt een voorstel en niet de regeling zelf. En een regeling die van rechtswege
    vervalt, wordt niet door de publicatie ingetrokken; de bron zegt dat soms alleen per artikel.
    """
    lapsed = _lapsed(changes)
    return [
        change
        for change in changes
        if not change.get("juncto")
        and not change.get("lapsed")
        and not (change["change"] == REPEALED and change["regulation"] in lapsed)
    ]


def _lapsed(changes: list[dict]) -> dict[str, set[str | None]]:
    """De regelingen die als geheel van rechtswege vervallen, met elke dag die de bron noemt.

    De bron meldt het verval vaak in twee regels, en zegt maar in één daarvan "van rechtswege".
    """
    repeals = [change for change in changes if change["change"] == REPEALED]
    days: dict[str, set[str | None]] = {
        change["regulation"]: set() for change in repeals if change.get("lapsed")
    }
    for change in repeals:
        if change["regulation"] in days:
            days[change["regulation"]].add(change["date"])
    return days


def _touched(changes: list[dict]) -> dict[str, set[str]]:
    """Per regeling wat één publicatie er zelf mee doet."""
    kinds: dict[str, set[str]] = defaultdict(set)
    for change in _own(changes):
        if change["change"] in AMENDED | {INTRODUCED, REPEALED}:
            kinds[change["regulation"]].add(change["change"])
    return kinds


def _amendments(changes: list[dict], titles: dict[str, dict]) -> list[Relation]:
    """De regelingen die één publicatie wijzigt of intrekt, zonder de regeling die ze invoert."""
    return [
        _relation("trekt-in" if REPEALED in found else "wijzigt", regulation, titles)
        for regulation, found in _touched(changes).items()
        if INTRODUCED not in found
    ]


def _lapses(changes: list[dict], titles: dict[str, dict]) -> list[Relation]:
    """De regelingen die door één publicatie van rechtswege vervallen, zonder haar eigen regeling.

    Noemt de bron meer dan één dag, dan is niet zeker wanneer de regeling als geheel vervalt.
    """
    touched = _touched(changes)
    return [
        _relation(LAPSES, regulation, titles, next(iter(days)) if len(days) == 1 else None)
        for regulation, days in _lapsed([c for c in changes if not c.get("juncto")]).items()
        if INTRODUCED not in touched.get(regulation, ())
    ]


def _relation(
    kind: str, regulation: str, titles: dict[str, dict], day: str | None = None
) -> Relation:
    title = _regulation_title(titles.get(regulation)) or regulation
    return Relation(kind, regulation, BWB, REGULATION + regulation, title, day)


def _regulation_title(title: dict | None) -> str:
    """De citeertitel, of leeg als niet bekend is of die officieel is."""
    forms = {"officieel": "{}", "redactioneel": "{} (redactionele titel)"}
    return forms.get(title["status"], "").format(title["text"]) if title else ""


def _add_publication(
    dossier: Dossier, item: dict, changes: list[dict], corrections: list[dict]
) -> None:
    dossier.url = item["url"]
    dossier.identifiers.setdefault("staatsblad", []).append(item["id"])
    dossier.subjects = sorted({*dossier.subjects, *item["subjects"]})
    if item["creator"] not in dossier.responsible:
        dossier.responsible.append(item["creator"])
    for publication in (item, *corrections):
        dossier.documents.append(
            Document(
                id=publication["id"],
                title=publication["title"],
                kind="Staatsblad" if publication is item else "Verbeterblad of bijlage",
                date=publication["published"],
                source=STAATSBLAD,
                url=publication["url"],
            )
        )

    def event(kind: str, label: str, day: str | None, source=STAATSBLAD, note="") -> None:
        status = DateStatus.ESTABLISHED if day else DateStatus.UNKNOWN
        dossier.events.append(Event(kind, label, day, status, source, item["url"], note))

    if item["signed"]:
        event("ondertekend", "Ondertekend", item["signed"])
    event("gepubliceerd", f"Gepubliceerd in het Staatsblad ({item['id']})", item["published"])
    regulations: dict[str | None, set[str]] = defaultdict(set)
    for change in _own(changes):  # De datum van een andere wet zegt niets over deze publicatie.
        regulations[change["date"]].add(change["regulation"])
    for day, touched in regulations.items():
        label = "Inwerkingtreding" if day else "Inwerkingtreding, datum nog niet bekend"
        event("in-werking", label, day, BWB, f"Betreft {', '.join(sorted(touched))}")
    if touched := _touched(changes).keys():
        known = dossier.identifiers.get("bwb", [])
        dossier.identifiers["bwb"] = sorted({*known, *touched})

    clean = _exact if dossier.kind == BUDGET else _base
    own = clean(dossier.id.removeprefix("nl-"))
    for number in sorted({clean(n) for n in item["dossiers"]} - {own, ""}):
        dossier.relations.append(
            Relation(
                "genoemd-kamerstuk",
                number,
                STAATSBLAD,
                item["url"],
                "Genoemd bij de publicatie. Dit is geen bewijs van een inhoudelijke relatie.",
            )
        )


def _add_advice(dossier: Dossier, item: dict) -> None:
    """Alleen als document: van het advies zelf is geen datum bekend, dus ook geen gebeurtenis."""
    for advice in item.get("advice_documents", []):
        dossier.documents.append(
            Document(
                id=advice["id"],
                title=advice["title"],
                kind=GAZETTE_ADVICE,
                date=advice["published"],
                source=STAATSBLAD,
                url=advice["url"],
            )
        )


def _status(dossier: Dossier, closed: dict[str, bool], today: str) -> Status:
    latest = {e.kind: e for e in sorted(dossier.events, key=lambda e: e.date or "") if e.date}
    if "gepubliceerd" in latest:
        dates = [e.date for e in dossier.events if e.kind == "in-werking"]
        if found := phase_in_force(dates, today):
            return Status(*found, BWB)
        unknown = "De ingangsdatum is nog niet bekend."
        if dossier.kind == BUDGET:
            unknown = NO_BUDGET_DATE
        uncertainty = "" if any(dates) else unknown
        return Status(Phase.PUBLISHED, latest["gepubliceerd"].date, STAATSBLAD, uncertainty)
    adopted = latest["tk-aangenomen"].date if "tk-aangenomen" in latest else ""
    letters = [d.date for d in dossier.documents if d.kind == SENATE_LETTER]
    letter = "" if not adopted or max(letters, default="") <= adopted else UNCLEAR_LETTER
    decision = latest["ek-besluit"].label if "ek-besluit" in latest else ""
    for kind, phase, uncertainty in (
        ("tk-verworpen", Phase.REJECTED, ""),
        (
            "ek-besluit",
            SENATE_OUTCOMES.get(decision, Phase.EK_DECIDED),
            UNREAD_LETTER if decision == SENATE_DECISION else "",
        ),
        ("tk-aangenomen", Phase.TK_ADOPTED, letter),
    ):
        if kind in latest:
            return Status(phase, latest[kind].date, latest[kind].source, uncertainty)
    if closed.get(dossier.id.removeprefix("nl-")):
        return Status(
            Phase.ENDED,
            None,
            TWEEDE_KAMER,
            "Afgedaan volgens de Tweede Kamer, zonder stemuitslag of publicatie.",
        )
    held = [
        e.date
        for e in dossier.events
        if e.kind in ("tk-commissie", "tk-vergadering") and e.date_status == DateStatus.ESTABLISHED
    ]
    if held:
        return Status(Phase.TK_PENDING, min(held), TWEEDE_KAMER)
    return Status(Phase.SUBMITTED, latest["ingediend"].date, TWEEDE_KAMER)
