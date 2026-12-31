# Fase 2 – Ingetrokken wetsvoorstellen

Onderzoek voor [#123](https://github.com/DaLuSt/LexScope/issues/123), uitgevoerd op 31 december 2026 met de open data van de Tweede Kamer (OData v5), overheid.nl en de dataset van die dag. Aantallen zijn momentopnames.

De vraag: is officieel vast te stellen dat een Nederlands wetsvoorstel is ingetrokken?

**Stand op 31 december 2026:** het voorstel hieronder is goedgekeurd en gebouwd. Noemt het onderwerp het nummer van een ander voorstel, dan telt de brief niet mee.

## Conclusie

1. **Ja, met de intrekkingsbrief.** De intrekking gebeurt bij die brief zelf. Een apart veld of besluit voor een intrekking is er niet.
2. **Het gaat om elf dossiers, niet om negen.** Twee staan nu ten onrechte als lopend in LexScope: `nl-36364` en `nl-35825`.
3. **De brief is betrouwbaar te herkennen** aan drie gegevens van de Tweede Kamer samen: de koppeling aan het voorstel, de documentsoort en de vaste formulering van het onderwerp.

## Waarom de brief genoeg is

De Staatssecretaris van Justitie en Veiligheid legt de procedure uit in [Kamerstuk 35825, nr. 22](https://repository.overheid.nl/frbr/officielepublicaties/kst/35825/kst-35825-22/1/html/kst-35825-22.html):

- **Grondwet, artikel 86, eerste lid:** de indiener kan een voorstel intrekken zolang de Staten-Generaal het niet heeft aangenomen. Een vorm schrijft de Grondwet niet voor.
- **Aanwijzingen voor de regelgeving, 7.22:** een bewindspersoon doet dat met een brief, gemachtigd door de Koning.

## De elf dossiers

Alle elf brieven zijn gelezen. Elke brief trekt het hele voorstel in waaraan de Tweede Kamer hem heeft gekoppeld.

| Dossier | Datum volgens de Tweede Kamer | Fase in LexScope nu |
|---|---|---|
| `nl-27653` | 22 mei 2026 | beëindigd, reden onbekend |
| `nl-34698` | 9 december 2026 | beëindigd, reden onbekend |
| `nl-35101` | 3 februari 2025 | beëindigd, reden onbekend |
| `nl-35247` | 13 maart 2025 | beëindigd, reden onbekend |
| `nl-35384` | 24 januari 2025 | beëindigd, reden onbekend |
| `nl-35691` | 29 oktober 2026 | beëindigd, reden onbekend |
| `nl-36032` | 23 april 2025 | beëindigd, reden onbekend |
| `nl-36680` | 2 juni 2025 | beëindigd, reden onbekend |
| `nl-36831` | 13 mei 2026 | beëindigd, reden onbekend |
| `nl-36364` | 13 mei 2026 | **aangenomen door de Tweede Kamer** |
| `nl-35825` | 13 januari 2026 | **in behandeling bij de Tweede Kamer** |

- **`nl-36364`** is ingetrokken toen het bij de Eerste Kamer lag. LexScope kijkt nu alleen naar de aanneming.
- **`nl-35825`** heet bij de Tweede Kamer nog niet afgedaan. Volgens Kamerstuk 35825, nr. 22 is het wel ingetrokken: de brief is van 11 augustus 2025, maar pas op 13 januari 2026 gepubliceerd.

## Hoe betrouwbaar is de formulering?

Gezocht is in alle brieven sinds 2012 met "intrekking van" en "voorstel" in het onderwerp: 168 stuks.

| Groep | Aantal |
|---|---|
| Vaste formulering, gekoppeld aan één wetsvoorstel | 135 |
| – waarvan afgedaan volgens de Tweede Kamer | 134 (alleen 35825 niet) |
| – waarvan later toch in het Staatsblad | 0 |
| Andere formulering of niet gekoppeld aan een wetsvoorstel | 33 |

De vaste formulering is "Brief houdende intrekking van het wetsvoorstel" of "het voorstel", eventueel met "overname en" of de naam van het Kamerlid ervoor.

- **Terecht niet herkend:** onder meer brieven over een behandelvoorbehoud, een toelichting op een intrekking, en adviestrajecten over een voorstel dat zelf een wet intrekt.
- **Gemist:** ruim tien echte intrekkingen met andere woorden, zoals "Intrekking van het bij de Eerste Kamer aanhangige wetsvoorstel". De laatste is van april 2022. Zo'n voorstel houdt de fase die het nu krijgt. Dat past bij betrouwbaarheid boven volledigheid.

## Voorstel

Een voorstel krijgt de fase "ingetrokken" als alles hieronder klopt:

1. De Tweede Kamer koppelt de brief aan het voorstel zelf.
2. De soort is "Brief regering" of "Brief lid / fractie".
3. Het onderwerp begint met de vaste formulering.
4. Het voorstel staat niet in het Staatsblad.

Verder:

- **Datum:** die van de Tweede Kamer. Dat is de dag van publicatie, en bij 35825 dus niet die van de brief zelf.
- **Nog niet afgedaan:** dan toont LexScope toch "ingetrokken", met een zin erbij dat de Tweede Kamer het voorstel nog niet als afgedaan markeert.
- **Tijdlijn:** de brief wordt een gebeurtenis, met de officiële link.
- **`RULES_VERSION`** gaat omhoog, want de betekenis van de fase verandert.
- **Extra aanvragen:** geen. Alle gegevens worden al opgehaald.

## Voor oudere jaren

Van de voorstellen die sinds 2012 zijn ingediend, zijn er 102 afgedaan zonder stemuitslag. Daarvan hebben er 75 een herkenbare intrekkingsbrief, en 27 geen. Bij 20 initiatiefvoorstellen noemt de Tweede Kamer een ander officieel besluit: "[Vervallen] - Initiatiefwetsvoorstel of initiatiefnota als vervallen te beschouwen". In de huidige gegevens komt dat niet voor. Het wordt pas nuttig als er oudere jaren bijkomen ([#8](https://github.com/DaLuSt/LexScope/issues/8)).

## Niet onderzocht

- Brieven die alleen aan de Eerste Kamer zijn gestuurd en niet bij de Tweede Kamer staan.
- Brieven met een onderwerp zonder "intrekking van", zoals "ingetrokken" of "trekt in".
- Alle 135 brieven in hun geheel: gelezen zijn de elf uit de huidige gegevens.
