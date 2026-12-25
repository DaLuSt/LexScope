"""Bronvelden omzetten naar het gegevensmodel. Elke regel hier is herleidbaar tot een bronveld."""

# Verhoog dit als een regel verandert. Zo is in de historie te zien of een wijziging uit de bron
# komt of uit onze eigen normalisatie.
RULES_VERSION = 10

TWEEDE_KAMER = "tweede-kamer"
STAATSBLAD = "officiele-publicaties"
BWB = "bwb"
CELLAR = "eu-cellar"
# Een lijst van de Tweede Kamer die los van de dossiers staat, met een eigen toestand.
VOORHANG = "voorhang"
