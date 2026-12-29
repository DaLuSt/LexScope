# Roadmap

De [GitHub Issues](https://github.com/DaLuSt/LexScope/issues) zijn leidend; elke fase is een [milestone](https://github.com/DaLuSt/LexScope/milestones).
Een fase start pas na een expliciete opdracht.

## Phase 1 – Foundation & MVP

| # | Pull request |
|---|---|
| 1 | Repositorystructuur, licentie, tests en bereikbaarheid van de bronnen |
| 2 | Connectors voor de vier bronnen, met contracttests |
| 3 | Gegevensmodel, normalisatie en koppeling |
| 4 | Validatie, afwijkingsdetectie, staging en opslag |
| 5 | Dashboard en basisontwerp |
| 6 | Dossierpagina's, zoeken, filters en tijdlijn |
| 7 | Dagelijkse en wekelijkse workflows; **website online via GitHub Pages** |
| 8 | RSS, JSON en CSV |
| 9 | Storingsissues, statuspagina, documentatie en beveiliging |

De website staat op https://dalust.github.io/LexScope/ en wordt vanaf pull request 7 dagelijks bijgewerkt.

## Phase 2 – Data enrichment

| Issue | Prioriteit | Omvang | Afhankelijk van |
|---|---|---|---|
| [#4 Gedelegeerde en uitvoeringsverordeningen van de EU](https://github.com/DaLuSt/LexScope/issues/4) | medium | Middel | MVP |
| [#6 Internetconsultatie: toegestane koppeling onderzoeken](https://github.com/DaLuSt/LexScope/issues/6) | medium | Klein | MVP |
| [#49 Geplande stemmingen in het Europees Parlement tonen](https://github.com/DaLuSt/LexScope/issues/49) | medium | Middel | #7 (onderzocht) |
| [#8 Dossiers ouder dan 24 maanden inladen](https://github.com/DaLuSt/LexScope/issues/8) | medium | Middel | Enkele weken stabiele gegevens ([vooronderzoek](docs/onderzoek/fase-2-oudere-dossiers.md)) |
| [#107 Oudere dossiers: een recente omzetting telt mee](https://github.com/DaLuSt/LexScope/issues/107) | medium | Klein | Vóór het inladen van 2024 (#8) |
| [#9 Uitgebreid zoeken, ook in documenttekst](https://github.com/DaLuSt/LexScope/issues/9) | medium | Groot | #8 |
| [#28 Regel voor dossiers die uit de bron verdwijnen](https://github.com/DaLuSt/LexScope/issues/28) | medium | Klein | MVP |

### Verbeteringen van de website

Gevonden bij een meting van de website op 26 december 2026.

| Issue | Prioriteit | Omvang | Afhankelijk van |
|---|---|---|---|
| [#91 EU-titels in lijsten: onderwerp eerst](https://github.com/DaLuSt/LexScope/issues/91) | high | Klein | – |
| [#98 Browsertests ook in Firefox en Safari (WebKit)](https://github.com/DaLuSt/LexScope/issues/98) | high | Middel | – |
| [#92 Dossiers, Tijdlijn en Mijn overzicht sneller openen](https://github.com/DaLuSt/LexScope/issues/92) | medium | Klein | – |
| [#93 Telefoon: resultaten zichtbaar zonder te scrollen](https://github.com/DaLuSt/LexScope/issues/93) | medium | Middel | – |
| [#94 Lijst met dossiers sorteren](https://github.com/DaLuSt/LexScope/issues/94) | medium | Klein | Liefst na #93 |
| [#95 Tijdlijn van een dossier: herhaalde stappen samenvatten](https://github.com/DaLuSt/LexScope/issues/95) | medium | Middel | – |
| [#96 Dashboard en Nieuw: minder herhaling](https://github.com/DaLuSt/LexScope/issues/96) | medium | Klein | – |
| [#97 Vindbaarheid in zoekmachines en bij delen](https://github.com/DaLuSt/LexScope/issues/97) | medium | Klein | – |
| [#99 Een fout in de gegevens kunnen melden](https://github.com/DaLuSt/LexScope/issues/99) | medium | Klein | Keuze van het kanaal |
| [#101 Printweergave voor dossiers](https://github.com/DaLuSt/LexScope/issues/101) | low | Klein | – |

## Phase 3 – Sector intelligence

| Issue | Prioriteit | Omvang | Afhankelijk van |
|---|---|---|---|
| [#12 Sectorgerichte impactanalyse met bronpassages](https://github.com/DaLuSt/LexScope/issues/12) | medium | Groot | #11 |
| [#13 Impactdashboard per sector](https://github.com/DaLuSt/LexScope/issues/13) | medium | Middel | #11, #12 |

## Phase 4 – Legislative relationships

Alles wat hier gepland was, is gebouwd.

## Phase 5 – Personal monitoring

Wat hier eerder gepland was, is gebouwd of onderzocht. Het advies is om e-mailmeldingen voorlopig niet te bouwen ([onderzoek](docs/onderzoek/fase-5-e-mailmeldingen.md)).

| Issue | Prioriteit | Omvang | Afhankelijk van |
|---|---|---|---|
| [#100 Agenda met ingangsdatums en omzettingstermijnen](https://github.com/DaLuSt/LexScope/issues/100) | low | Klein | – |

## Phase 6 – Advanced intelligence & AI

| Issue | Prioriteit | Omvang | Afhankelijk van |
|---|---|---|---|
| [#20 AI-samenvattingen en -voorstellen via pull request](https://github.com/DaLuSt/LexScope/issues/20) | low | Groot | #11 |

## Phase 7 – International expansion

| Issue | Prioriteit | Omvang | Afhankelijk van |
|---|---|---|---|
| [#88 Ierland als eerste extra land](https://github.com/DaLuSt/LexScope/issues/88) | low | Groot | #8 ([onderzoek](docs/onderzoek/fase-7-andere-landen.md)) |
| [#86 Franse en Duitse versie van de website](https://github.com/DaLuSt/LexScope/issues/86) | low | Groot | #25 (klaar) |
