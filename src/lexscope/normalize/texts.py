"""Alle teksten die LexScope zelf in een dossier zet, op één plek.

Aan deze teksten is te herkennen wat van LexScope komt en wat uit een bron. Zo kan een andere taal
er een vertaling bij zoeken. Tussen accolades staat een invulplek voor een nummer, dag of titel.
De namen van de fasen staan in `model.py`.

Pas je een tekst aan, dan veranderen de dossiers. Verhoog dan `RULES_VERSION`.
"""

# Stappen van een Nederlands dossier
SUBMITTED = "Ingediend bij de Tweede Kamer"
COUNCIL_OF_STATE = "Advies van de Raad van State bij de Kamer"
REFERRED = "In handen gesteld van een commissie"
REPORT_INPUT = "Commissie levert inbreng voor het verslag"
COMMITTEE_DEBATE = "Wetgevingsoverleg"
PLENARY_DEBATE = "Plenair debat"
ROUND_TABLE = "Rondetafelgesprek"
BRIEFING = "Technische briefing"
HOUSE_ADOPTED = "Aangenomen door de Tweede Kamer"
HOUSE_ADOPTED_WITHOUT_VOTE = "Zonder stemming aangenomen door de Tweede Kamer"
HOUSE_REJECTED = "Verworpen door de Tweede Kamer"
SENATE_REPORTED = "Besluit van de Eerste Kamer gemeld"
SENATE_REPORTED_ADOPTED = "Besluit van de Eerste Kamer gemeld: aangenomen"
SENATE_REPORTED_REJECTED = "Besluit van de Eerste Kamer gemeld: verworpen"
SENATE_ADOPTED = "Besluit van de Eerste Kamer: aangenomen"
SENATE_REJECTED = "Besluit van de Eerste Kamer: verworpen"
WITHDRAWAL_LETTER = "Brief over intrekking gepubliceerd"
SIGNED = "Ondertekend"
PUBLISHED_NL = "Gepubliceerd in het Staatsblad ({number})"
IN_FORCE_UNKNOWN = "Inwerkingtreding, datum nog niet bekend"

# Stappen van een EU-dossier. De andere stappen krijgen hun naam van de bron.
PROPOSED = "Datum van het voorstel"
ACT_DATE = "Datum van de handeling"
PUBLISHED_EU = "Gepubliceerd in het Publicatieblad"
APPLICABLE = "Van toepassing"
END_OF_VALIDITY = "Einde van de geldigheid"
END_OF_VALIDITY_PARTLY = "Einde van de geldigheid van een deel"
TRANSPOSITION = "Uiterste datum voor omzetting in nationaal recht"

# Beide
IN_FORCE = "Inwerkingtreding"

# Bij de uitvoeringsregels van de EU kan een datum voor een deel van de regel gelden.
IN_FORCE_PARTLY = "Inwerkingtreding van een deel"
APPLICABLE_PARTLY = "Van toepassing voor een deel"

# Soorten documenten
GAZETTE = "Staatsblad"
GAZETTE_APPENDIX = "Verbeterblad of bijlage"
GAZETTE_ADVICE = "Advies Raad van State (Staatscourant)"
COMMISSION_PROPOSAL = "Voorstel van de Commissie"
ADOPTED_REGULATION = "Vastgestelde verordening"
ADOPTED_DIRECTIVE = "Vastgestelde richtlijn"

# Indieners
MEMBERS = "Leden van de Tweede Kamer"
UNKNOWN_ROLE = "Onbekend"

# Wat bij de status nog onzeker is
UNCLEAR_LETTER = (
    "De Eerste Kamer stuurde daarna een brief over dit voorstel. "
    "Het is niet automatisch te lezen of dat haar besluit is."
)
UNREAD_LETTER = "De uitkomst is niet automatisch uit de brief te lezen."
NO_DATE = "De ingangsdatum is nog niet bekend."
NO_BUDGET_DATE = (
    "LexScope kent de ingangsdatum niet: bij een begrotingswet staat die alleen in de wettekst."
)
ENDED = "Afgedaan volgens de Tweede Kamer, zonder stemuitslag of publicatie."
STILL_MARKED_OPEN = "De Tweede Kamer markeert dit voorstel nog niet als afgedaan."
UNLINKED = (
    "De bron meldt dat de wet is gepubliceerd, maar LexScope heeft de "
    "vastgestelde tekst niet aan dit voorstel kunnen koppelen."
)
NOT_PUBLISHED = "Publicatie nog niet gevonden."
NO_ADOPTION_DATE = "De bron vermeldt geen datum van vaststelling."
NO_WITHDRAWAL_DATE = "De bron vermeldt geen datum van intrekking."
NOT_ADOPTED = "Nog niet formeel vastgesteld."

# Opmerkingen over de kwaliteit
ONLY_TITLE = (
    "Het Staatsblad geeft bij deze wet een ander onderwerp dan begroting, en LexScope heeft geen "
    "bijbehorende zaak van de Tweede Kamer. Het type volgt alleen uit de titel."
)
SEVERAL_CONFIRMED = "Het BWB noemt meer dan één dossier: {numbers}."
STILL_OPEN = "Dossier {number} loopt volgens de Tweede Kamer nog."
NOT_CONFIRMED = "Eigen dossier nog niet bevestigd; genoemd zijn {numbers}."
SEVERAL_PROPOSALS = (
    "Deze procedure heeft meer dan één voorstel: {numbers}. "
    "De status volgt uit het meest recente voorstel."
)
SEVERAL_PROCEDURES = (
    "De bron koppelt dit voorstel aan meer dan één procedure: {numbers}. "
    "De tijdlijn kan gebeurtenissen van beide bevatten."
)
PENDING_AND_WITHDRAWN = "De bron markeert dit voorstel als lopend én als ingetrokken."
POSITION_MISSING = (
    "De bron meldt op {day} goedkeuring door de Raad van een standpunt van het "
    "Parlement, maar dat standpunt ontbreekt. Dit telt niet als vaststelling."
)

# Toelichting bij een stap of relatie
CONCERNS = "Betreft {numbers}"
MENTIONED = "Genoemd bij de publicatie. Dit is geen bewijs van een inhoudelijke relatie."
UNOFFICIAL_TITLE = "{title} (redactionele titel)"
NO_JOURNAL = "Publicatieblad niet vermeld"
