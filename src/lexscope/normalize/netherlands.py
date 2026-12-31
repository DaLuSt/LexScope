"""Nederlandse dossiers uit Tweede Kamer, Staatsblad en Basiswettenbestand."""

import re
from collections import defaultdict
from urllib.parse import urlencode

from lexscope.model import DateStatus, Document, Dossier, Event, Phase, Relation, Status
from lexscope.normalize import BUDGET, BWB, LAPSES, STAATSBLAD, TWEEDE_KAMER, texts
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
    "Stemmen - aangenomen": ("tk-aangenomen", texts.HOUSE_ADOPTED),
    "Stemmen - zonder stemming aannemen": ("tk-aangenomen", texts.HOUSE_ADOPTED_WITHOUT_VOTE),
    "Stemmen - verworpen": ("tk-verworpen", texts.HOUSE_REJECTED),
}
REFERRALS = (
    "In handen van commissie stellen (algemeen)",
    "In handen van commissie stellen (initiatiefwetgeving)",
)
MEETINGS = {
    "Inbreng verslag (wetsvoorstel)": texts.REPORT_INPUT,
    "Wetgevingsoverleg": texts.COMMITTEE_DEBATE,
    "Plenair debat (wetgeving)": texts.PLENARY_DEBATE,
    "Plenair debat (initiatiefwetgeving)": texts.PLENARY_DEBATE,
    "Rondetafelgesprek": texts.ROUND_TABLE,
    "Technische briefing": texts.BRIEFING,
}
PROPOSALS = (
    "Voorstel van wet",
    "Voorstel van wet (initiatiefvoorstel)",
    "Voorstel van wet (tweede lezing)",
)
ADVICE = "Advies Afdeling advisering Raad van State"
# Werkt voor elke soort vergadering, ook plenair.
MEETING = "https://www.tweedekamer.nl/debat_en_vergadering/commissievergaderingen/details?id="
SENATE_LETTER = "Brief Eerste Kamer"
# Een voorstel wordt ingetrokken bij brief van de indiener (Aanwijzingen voor de regelgeving, 7.22).
WITHDRAWAL_LETTERS = {"Brief regering", "Brief lid / fractie"}
WITHDRAWAL = re.compile(
    r"brief (van het lid .{2,60}? )?(houdende|ter) (overname (van de verdediging )?en )?"
    r"intrekking van het (wets)?voorstel\b",
    re.IGNORECASE,
)
BILL_NUMBER = re.compile(r"\b(\d{2}) ?(\d{3})\b")  # Zoals 36364 of 36 364.
# De uitkomst volgens een brief, en volgens de Handelingen.
LETTER_OUTCOMES = {
    "aangenomen": texts.SENATE_REPORTED_ADOPTED,
    "verworpen": texts.SENATE_REPORTED_REJECTED,
}
VOTE_OUTCOMES = {"aangenomen": texts.SENATE_ADOPTED, "verworpen": texts.SENATE_REJECTED}
SENATE_PHASES = {
    texts.SENATE_REPORTED_ADOPTED: Phase.EK_ADOPTED,
    texts.SENATE_REPORTED_REJECTED: Phase.REJECTED,
    texts.SENATE_ADOPTED: Phase.EK_ADOPTED,
    texts.SENATE_REJECTED: Phase.REJECTED,
}


def is_budget(publication: dict) -> bool:
    """Begrotings- en slotwetten, voor als er geen zaak van de Tweede Kamer bij is."""
    return BUDGET_SUBJECT in publication["subjects"] or bool(
        BUDGET_TITLE.search(publication["title"])
    )


def normalize(bills: list[dict], publications: list[dict], bwb: dict, today: str) -> list[Dossier]:
    bills = [bill for bill in bills if not _is_estimate(bill)]
    dossiers = [_bill(bill, today) for bill in bills]
    proposals = {dossier.id: dossier for dossier in dossiers}
    budgets = {key: proposals.pop(key) for key in list(proposals) if proposals[key].kind == BUDGET}
    closed = {dossier_number(bill): bill["Afgedaan"] for bill in bills}
    changes = _changes_by_publication(bwb)
    titles = bwb.get("titles", {})  # Ontbreekt in gegevens van vóór regelversie 7.
    grounds = _grounds_by_publication(bwb)
    corrections = _corrections(publications)

    for item in publications:
        if item["type"] in LAWS:
            number, reason = _own_dossier(item, changes[item["id"]], closed)
            # De soort van de zaak gaat voor: alleen zonder zaak tellen onderwerp en titel.
            dossier = budgets.get(f"nl-{_budget_number(item)}") or proposals.get(f"nl-{number}")
            if dossier is None:
                if item.get("earlier"):
                    # Van vóór de begindatum, en geen wet van een voorstel dat we volgen.
                    if reason:
                        print(
                            f"let op: {item['id']} van vóór de begindatum telt niet mee: {reason}"
                        )
                    continue
                budget = is_budget(item)
                if budget and not budgets:
                    continue  # Anders krijgt ze eerst een Staatsbladnummer als ID, later een ander.
                dossier = _published(item, BUDGET if budget else LAWS[item["type"]])
                if budget and BUDGET_SUBJECT not in item["subjects"]:
                    dossier.quality_notes.append(texts.ONLY_TITLE)
                if reason:
                    dossier.quality_notes.append(reason)
                dossiers.append(dossier)
        elif item["type"] in DECREES and not (_is_appendix(item["id"]) or item.get("earlier")):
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


def dossier_number(bill: dict) -> str:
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
    number = dossier_number(bill)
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
    dossier.events += _withdrawal(dossier.documents, _base(number))
    if not any(outcomes.values()) and (vote := _senate_vote(bill.get("Handelingen", []))):
        dossier.events = [e for e in dossier.events if e.kind != vote.kind] + [vote]
    dossier.events += _meeting_events(bill["Besluit"], today)
    return dossier


def _withdrawal(documents: list[Document], number: str) -> list[Event]:
    """De brief waarmee de indiener dit voorstel intrekt. Een herdruk telt niet nog een keer."""
    for document in sorted(documents, key=lambda d: (d.date, d.id)):
        subject = " ".join(document.title.split())
        others = {"".join(found) for found in BILL_NUMBER.findall(subject)} - {number}
        if document.kind in WITHDRAWAL_LETTERS and WITHDRAWAL.match(subject) and not others:
            label = texts.WITHDRAWAL_LETTER
            status = DateStatus.ESTABLISHED
            return [Event("ingetrokken", label, document.date, status, TWEEDE_KAMER, document.url)]
    return []


def _senate_vote(items: list[dict]) -> Event | None:
    """Het besluit volgens de Handelingen, als die het over de uitkomst eens zijn."""
    decided = [item for item in items if item["Uitkomst"]]
    if len({item["Uitkomst"] for item in decided}) != 1:
        return None
    label = VOTE_OUTCOMES[decided[0]["Uitkomst"]]
    day, url = decided[0]["Datum"], decided[0]["Url"]
    return Event("ek-besluit", label, day, DateStatus.ESTABLISHED, STAATSBLAD, url)


def document_url(number: str) -> str:
    query = urlencode({"id": number, "did": number})
    return f"https://www.tweedekamer.nl/kamerstukken/detail?{query}"


def _role(function: str | None) -> str:
    if not function:
        return texts.UNKNOWN_ROLE
    return texts.MEMBERS if function == "Tweede Kamerlid" else function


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
    label = texts.SUBMITTED
    if proposal := _proposal(documents):
        events.append(event("ingediend", label, proposal))
    else:
        events.append(Event("ingediend", label, opened, DateStatus.ESTABLISHED, TWEEDE_KAMER, url))
    if advice := next((d for d in by_date if d.kind.startswith(ADVICE)), None):
        events.append(event("rvs-advies", texts.COUNCIL_OF_STATE, advice))
    for document in by_date:
        if document.kind != SENATE_LETTER:
            continue
        if outcome := outcomes[document.id]:
            events.append(event("ek-besluit", LETTER_OUTCOMES[outcome], document))
        elif document.title.lower().startswith("besluit eerste kamer"):
            events.append(event("ek-besluit", texts.SENATE_REPORTED, document))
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
            add("tk-commissie", texts.REFERRED)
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
        return None, texts.SEVERAL_CONFIRMED.format(numbers=", ".join(sorted(confirmed)))
    named = {_base(number) for number in item["dossiers"]} - {""}
    if len(named) == 1:
        number = named.pop()
        if closed.get(number, True):
            return number, ""
        return None, texts.STILL_OPEN.format(number=number)
    if named:
        return None, texts.NOT_CONFIRMED.format(numbers=", ".join(sorted(named)))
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
    forms = {"officieel": "{title}", "redactioneel": texts.UNOFFICIAL_TITLE}
    return forms.get(title["status"], "").format(title=title["text"]) if title else ""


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
                kind=texts.GAZETTE if publication is item else texts.GAZETTE_APPENDIX,
                date=publication["published"],
                source=STAATSBLAD,
                url=publication["url"],
            )
        )

    def event(kind: str, label: str, day: str | None, source=STAATSBLAD, note="") -> None:
        status = DateStatus.ESTABLISHED if day else DateStatus.UNKNOWN
        dossier.events.append(Event(kind, label, day, status, source, item["url"], note))

    if item["signed"]:
        event("ondertekend", texts.SIGNED, item["signed"])
    event("gepubliceerd", texts.PUBLISHED_NL.format(number=item["id"]), item["published"])
    regulations: dict[str | None, set[str]] = defaultdict(set)
    for change in _own(changes):  # De datum van een andere wet zegt niets over deze publicatie.
        regulations[change["date"]].add(change["regulation"])
    for day, touched in regulations.items():
        label = texts.IN_FORCE if day else texts.IN_FORCE_UNKNOWN
        event(
            "in-werking", label, day, BWB, texts.CONCERNS.format(numbers=", ".join(sorted(touched)))
        )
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
                texts.MENTIONED,
            )
        )


def _add_advice(dossier: Dossier, item: dict) -> None:
    """Alleen als document: van het advies zelf is geen datum bekend, dus ook geen gebeurtenis."""
    for advice in item.get("advice_documents", []):
        dossier.documents.append(
            Document(
                id=advice["id"],
                title=advice["title"],
                kind=texts.GAZETTE_ADVICE,
                date=advice["published"],  # Van de Staatscourant, niet van het advies zelf.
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
        unknown = texts.NO_BUDGET_DATE if dossier.kind == BUDGET else texts.NO_DATE
        uncertainty = "" if any(dates) else unknown
        return Status(Phase.PUBLISHED, latest["gepubliceerd"].date, STAATSBLAD, uncertainty)
    adopted = latest["tk-aangenomen"].date if "tk-aangenomen" in latest else ""
    letters = [d.date for d in dossier.documents if d.kind == SENATE_LETTER]
    letter = "" if not adopted or max(letters, default="") <= adopted else texts.UNCLEAR_LETTER
    decision = latest["ek-besluit"].label if "ek-besluit" in latest else ""
    done = closed.get(dossier.id.removeprefix("nl-"))
    # Is over het hele voorstel besloten, dan kan het niet meer worden ingetrokken.
    if "ingetrokken" in latest and "tk-verworpen" not in latest and decision not in SENATE_PHASES:
        uncertainty = "" if done else texts.STILL_MARKED_OPEN
        return Status(Phase.WITHDRAWN, latest["ingetrokken"].date, TWEEDE_KAMER, uncertainty)
    for kind, phase, uncertainty in (
        ("tk-verworpen", Phase.REJECTED, ""),
        (
            "ek-besluit",
            SENATE_PHASES.get(decision, Phase.EK_DECIDED),
            texts.UNREAD_LETTER if decision == texts.SENATE_REPORTED else "",
        ),
        ("tk-aangenomen", Phase.TK_ADOPTED, letter),
    ):
        if kind in latest:
            return Status(phase, latest[kind].date, latest[kind].source, uncertainty)
    if done:
        return Status(
            Phase.ENDED,
            None,
            TWEEDE_KAMER,
            texts.ENDED,
        )
    held = [
        e.date
        for e in dossier.events
        if e.kind in ("tk-commissie", "tk-vergadering") and e.date_status == DateStatus.ESTABLISHED
    ]
    if held:
        return Status(Phase.TK_PENDING, min(held), TWEEDE_KAMER)
    return Status(Phase.SUBMITTED, latest["ingediend"].date, TWEEDE_KAMER)
