"""Bronvelden omzetten naar het gegevensmodel. Elke regel hier is herleidbaar tot een bronveld."""

# Verhoog dit als een regel verandert. Zo is in de historie te zien of een wijziging uit de bron
# komt of uit onze eigen normalisatie.
RULES_VERSION = 14

TWEEDE_KAMER = "tweede-kamer"
STAATSBLAD = "officiele-publicaties"
BWB = "bwb"
CELLAR = "eu-cellar"
# Een lijst van de Tweede Kamer die los van de dossiers staat, met een eigen toestand.
VOORHANG = "voorhang"
# Gedelegeerde en uitvoeringshandelingen van de EU die nog ingaan. Ook dat zijn geen dossiers.
EU_RULES = "uitvoeringsregels"

# Begrotings- en slotwetten hebben een eigen type. Op de website tellen ze nergens mee.
BUDGET = "begrotingswet"

# Een relatie met een regeling die vervalt zonder dat de publicatie haar intrekt. Zij zegt niets
# over het dossier zelf: niet over de status, en niet over de laatste wijziging.
LAPSES = "vervalt-van-rechtswege"
