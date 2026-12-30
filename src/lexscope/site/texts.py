"""De vaste teksten van de website die niet in een sjabloon staan, op één plek per soort.

De Nederlandse tekst is ook de sleutel voor een vertaling. Een invulplek is `%(naam)s`, net als in
de sjablonen. Heeft een tekst een enkelvoud en een meervoud, dan staan die in een paar.
"""

from collections.abc import Callable

from lexscope import normalize
from lexscope.model import Phase

type Translate = Callable[[str], str]

MONTHS = "januari februari maart april mei juni juli augustus september oktober november december"
MOMENT = "%(dag)s, %(tijd)s uur"

ORIGINS = {"nl": "Nederland", "eu": "Europese Unie"}
KINDS = {
    "wet": "Wet",
    "rijkswet": "Rijkswet",
    "amvb": "AMvB",
    "rijks-amvb": "Rijks-AMvB",
    normalize.BUDGET: "Begrotingswet",
    "verordening": "Verordening",
    "richtlijn": "Richtlijn",
}
KINDS_PLURAL = {
    "wet": "Wetten",
    "rijkswet": "Rijkswetten",
    "amvb": "AMvB's",
    "rijks-amvb": "Rijks-AMvB's",
    "verordening": "Verordeningen",
    "richtlijn": "Richtlijnen",
}
PHASES = {str(phase): str(phase) for phase in Phase}
IDENTIFIERS = {
    "kamerstuk": "Kamerstuk",
    "zaak": "Zaak Tweede Kamer",
    "staatsblad": "Staatsblad",
    "bwb": "Regeling in het Basiswettenbestand",
    "procedure": "Procedure",
    "com": "COM-nummer",
    "celex": "CELEX-nummer",
}
RELATIONS = {
    "genoemd-kamerstuk": "Noemt Kamerstuk %(nummer)s",
    "vastgesteld-voorstel": "Komt voort uit voorstel %(nummer)s",
}
# De Tweede Kamer gebruikt een paar soortnamen met alle varianten erin.
DOCUMENTS = {
    "Nota n.a.v. het (nader/tweede nader/enz.) verslag": "Nota naar aanleiding van een verslag",
    "Verslag (initiatief)wetsvoorstel (nader)": "Verslag van een commissie",
}

SOURCES = {
    normalize.TWEEDE_KAMER: "Tweede Kamer",
    normalize.STAATSBLAD: "Officiële publicaties",
    normalize.BWB: "Basiswettenbestand",
    normalize.CELLAR: "EUR-Lex",
}
STATUSES = {
    "in orde": "in orde",
    "storing": "storing",
    "afwijking": "afwijking",
    "overgeslagen": "overgeslagen",
}
STATUS_NOTES = {
    "in orde": "Het laatste antwoord was bruikbaar.",
    "storing": "De bron was niet bereikbaar of gaf een onbruikbaar antwoord.",
    "afwijking": "Het antwoord week te veel af van de vorige keer en is niet overgenomen.",
    "overgeslagen": "Niet opgehaald, omdat een andere bron uitviel die hiervoor nodig is.",
}

# Kerncijfers: naam en toelichting. De aantallen dagen staan in `figures.py`.
FIGURES = {
    "actief": ("Actief", "nog geen bevestigde publicatie"),
    "nieuw": ("Nieuw", "eerste datum in de afgelopen %(recent)s dagen"),
    "parlement": (
        "In het parlement",
        "bij de Tweede of Eerste Kamer, of in behandeling bij de EU",
    ),
    "vastgesteld": ("Recent vastgesteld", "gepubliceerd in de afgelopen %(recent)s dagen"),
    "binnenkort": ("Binnenkort van kracht", "geheel of deels, binnen %(binnenkort)s dagen"),
    "termijn": ("Met omzettingstermijn", "EU-richtlijnen met een deadline die nog komt"),
}
EFFECTS = {
    "ja": "In werking",
    "deels": "Gedeeltelijk in werking",
    "toekomst": "Nog niet, datum bekend",
    "onbekend": "Nog niet, geen datum bekend",
    "verlopen": "Niet meer geldig",
    "nee": "Gaat niet door of beëindigd",
}
STEPS = {"eerste": "Eerste datum", "laatste": "Meest recent", "volgende": "Hierna"}
STARTS = {"geheel": "Treedt in werking", "deel": "Een volgend deel treedt in werking"}

NO_SECTOR = "Geen sector bekend"
SECTOR_REASONS = {
    "onderwerp": "het onderwerp “%(naam)s”",
    "trefwoord": "het EuroVoc-trefwoord “%(naam)s”",
}
LIST_END = "%(eerdere)s en %(laatste)s"  # Eerdere, met komma's ertussen, en de laatste.

AGENDA = {
    "title": "LexScope: ingangsdatums en termijnen",
    "expected": "Verwacht: %(afspraak)s",
}

FEED = {
    "title": "LexScope: ontwikkelingen in wetgeving",
    "description": (
        "Nederlandse en Europese wetgeving: ontwikkelingen van de afgelopen %(dagen)s dagen"
    ),
    "sector": (
        "%(sector)s: ontwikkelingen van de afgelopen %(dagen)s dagen in Nederlandse en Europese "
        "wetgeving. De sector is een indeling van LexScope op basis van officiële onderwerpen. "
        "Niet elk dossier heeft een sector, en lopende Nederlandse voorstellen meestal nog niet. "
        "Deze feed is dus niet volledig."
    ),
    "copyright": (
        "Nederlandse gegevens: CC0 1.0. EU-inhoud: © Europese Unie, CC BY 4.0. "
        "Samengevoegd en bewerkt door LexScope. Geen officiële publicatie."
    ),
    "kind": "Soort: %(soort)s",
    "origin": "Herkomst: %(herkomst)s",
    "phase": "Huidige fase: %(fase)s",
    "source": "Officiële bron",
}

# Wat de scripts tonen. De build maakt van elk deel `static/teksten-{deel}.js`, zodat een pagina
# alleen haar eigen teksten ophaalt.
BROWSER = {
    "gedeeld": {
        "months": MONTHS,
        "phases": PHASES,
        "latest": "Meest recent: %(datum)s",
        "noDateYet": "Nog geen datum bereikt",
        "older": (
            "Er is ook 1 ouder, afgerond dossier.",
            "Er zijn ook %(aantal)s oudere, afgeronde dossiers.",
        ),
        "filtersChosen": "Filters, %(aantal)s gekozen",
        "expected": "verwachte datum",
        "established": "vastgestelde datum",
        "loadFailed": (
            "De gegevens konden niet worden geladen. Laad de pagina opnieuw of bekijk %(dossiers)s."
        ),
        "allDossiers": "alle dossiers",
        "unknownValue": (
            "De link bevat een onbekende waarde bij %(filter)s: “%(waarde)s”. "
            "Dat filter is niet toegepast."
        ),
    },
    "dossiers": {
        "dossiers": ("1 dossier", "%(aantal)s dossiers"),
        "noDossiers": "Geen dossiers gevonden. Pas je zoekvraag of filters aan.",
        "budgetsToo": (
            "Ook %(aantal)s begrotingswet gevonden.",
            "Ook %(aantal)s begrotingswetten gevonden.",
        ),
        "budgetsOnly": (
            "Wel %(aantal)s begrotingswet gevonden.",
            "Wel %(aantal)s begrotingswetten gevonden.",
        ),
        "showBudgets": "Toon begrotingswetten",
        "download": "Download %(dossiers)s (CSV)",
        "downloadBusy": "Het bestand wordt gemaakt …",
        "downloadDone": "Het bestand bevat %(dossiers)s, met de gegevens van %(datum)s.",
        "downloadOutdated": "De gegevens zijn intussen bijgewerkt. Er is geen bestand gemaakt.",
        "downloadFailed": "Het bestand kon niet worden gemaakt. Probeer het opnieuw.",
        "reload": "Laad de pagina opnieuw",
    },
    "tijdlijn": {
        "shortMonths": "jan feb mrt apr mei jun jul aug sep okt nov dec",
        "dates": ("1 datum", "%(aantal)s datums"),
        "bar": "%(periode)s: %(datums)s, Nederland %(nl)s, Europese Unie %(eu)s",
        "allYears": "Alle jaren",
        "period": "Periode",
        "summary": "%(datums)s: %(geweest)s geweest, %(komend)s nog te komen",
        "summaryExpected": (
            "%(datums)s: %(geweest)s geweest, %(komend)s nog te komen, waarvan %(verwacht)s "
            "verwacht"
        ),
        "noDates": "Geen datums gevonden. Kies een andere periode of andere filters.",
    },
    "mijn": {
        "choose": "Kies een sector, herkomst of type. Dan zie je hier wat daarbij hoort.",
        "matches": ("1 dossier past bij je keuze.", "%(aantal)s dossiers passen bij je keuze."),
        "noMatches": "Geen dossiers bij deze keuze.",
        "recent": (
            "1 belangrijke datum in de afgelopen %(dagen)s dagen.",
            "%(aantal)s belangrijke datums in de afgelopen %(dagen)s dagen.",
        ),
        "noRecent": "Geen belangrijke datums in de afgelopen %(dagen)s dagen.",
        "coming": ("1 datum.", "%(aantal)s datums."),
        "comingExpected": (
            "1 datum, waarvan %(verwacht)s verwacht.",
            "%(aantal)s datums, waarvan %(verwacht)s verwacht.",
        ),
        "noComing": "Geen datums bekend.",
        "running": (
            "1 dossier, nog zonder bevestigde publicatie.",
            "%(aantal)s dossiers, nog zonder bevestigde publicatie.",
        ),
        "noRunning": "Geen dossiers zonder bevestigde publicatie.",
        "notKept": (
            "Je browser bewaart je keuze niet. "
            "De pagina werkt wel, maar bij het sluiten verdwijnt je keuze."
        ),
        "notCleared": (
            "Je browser kon je bewaarde keuze niet wissen. "
            "Bij een volgend bezoek staat die er weer."
        ),
        "oldKept": (
            "Je browser kon deze keuze niet bewaren. "
            "Bij een volgend bezoek staat je vorige keuze er weer."
        ),
        "changedElsewhere": "Je keuze is elders aangepast en hier overgenomen.",
        "clearedElsewhere": "Je keuze is elders gewist.",
        "cleared": "Je keuze is gewist.",
        "unchecked": "Alle vinkjes staan uit.",
        "unreadable": "De bewaarde keuze was niet te lezen.",
        "unreadableCleared": "De bewaarde keuze was niet te lezen en is gewist.",
        "unknownKept": (
            "1 waarde uit je bewaarde keuze kent LexScope niet. Die is niet overgenomen.",
            (
                "%(aantal)s waarden uit je bewaarde keuze kent LexScope niet. "
                "Die zijn niet overgenomen."
            ),
        ),
        "unknownInFile": (
            "1 waarde uit het bestand kent LexScope niet. Die is niet overgenomen.",
            "%(aantal)s waarden uit het bestand kent LexScope niet. Die zijn niet overgenomen.",
        ),
        "fileUsed": "Je keuze uit het bestand is overgenomen.",
        "fileTooBig": "Dit bestand is te groot voor een keuze. Er is niets veranderd.",
        "fileWithoutChoice": (
            "Dit bestand bevat geen keuze die LexScope kent. Er is niets veranderd."
        ),
        "fileUnreadable": "Het bestand was niet te lezen. Er is niets veranderd.",
    },
}


def translated(texts, translate: Translate):
    """Dezelfde teksten, elk vertaald. De namen in een tabel blijven gelijk."""
    if isinstance(texts, str):
        return translate(texts)
    if isinstance(texts, dict):
        return {name: translated(text, translate) for name, text in texts.items()}
    return tuple(translated(text, translate) for text in texts)
