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

De website komt op `https://dalust.github.io/LexScope/`. Pull request 5 en 6 bouwen de pagina's; vanaf pull request 7 staan ze online en worden ze dagelijks bijgewerkt. Daarvoor moet de eigenaar eenmalig onder Settings → Pages de bron op "GitHub Actions" zetten.

## Phase 2 – Data enrichment

| Issue | Prioriteit | Omvang | Afhankelijk van |
|---|---|---|---|
| [#1 Uitkomst van besluiten Eerste Kamer vaststellen](https://github.com/DaLuSt/LexScope/issues/1) | high | Middel | MVP |
| [#2 Voorfase van AMvB's zichtbaar maken (voorhang, Staatscourant)](https://github.com/DaLuSt/LexScope/issues/2) | high | Groot | MVP |
| [#3 EU-implementatiemonitor voor Nederlandse omzetting](https://github.com/DaLuSt/LexScope/issues/3) | high | Groot | MVP |
| [#4 Gedelegeerde en uitvoeringsverordeningen van de EU](https://github.com/DaLuSt/LexScope/issues/4) | medium | Middel | MVP |
| [#5 Begrotingswetten opnemen als apart type](https://github.com/DaLuSt/LexScope/issues/5) | low | Klein | MVP |
| [#6 Internetconsultatie: toegestane koppeling onderzoeken](https://github.com/DaLuSt/LexScope/issues/6) | medium | Klein | MVP |
| [#7 Open data Europees Parlement onderzoeken](https://github.com/DaLuSt/LexScope/issues/7) | medium | Middel | MVP |
| [#8 Dossiers ouder dan 24 maanden inladen](https://github.com/DaLuSt/LexScope/issues/8) | medium | Middel | MVP |
| [#9 Uitgebreid zoeken, ook in documenttekst](https://github.com/DaLuSt/LexScope/issues/9) | medium | Groot | #8 |
| [#10 Uitgebreidere rapportages en exports](https://github.com/DaLuSt/LexScope/issues/10) | low | Middel | MVP |
| [#28 Regel voor dossiers die uit de bron verdwijnen](https://github.com/DaLuSt/LexScope/issues/28) | medium | Klein | MVP |
| [#33 Massale wijziging van titels en omschrijvingen herkennen](https://github.com/DaLuSt/LexScope/issues/33) | medium | Klein | MVP |
| [#29 Website opnieuw publiceren zonder de bronnen op te halen](https://github.com/DaLuSt/LexScope/issues/29) | low | Klein | MVP |
| [#30 Eigen pagina voor een adres dat niet bestaat](https://github.com/DaLuSt/LexScope/issues/30) | low | Klein | MVP |

## Phase 3 – Sector intelligence

| Issue | Prioriteit | Omvang | Afhankelijk van |
|---|---|---|---|
| [#11 Configureerbare sectorindeling, inclusief toets aan bestaande standaarden](https://github.com/DaLuSt/LexScope/issues/11) | high | Groot | MVP |
| [#12 Sectorgerichte impactanalyse met bronpassages](https://github.com/DaLuSt/LexScope/issues/12) | medium | Groot | #11 |
| [#13 Impactdashboard per sector](https://github.com/DaLuSt/LexScope/issues/13) | medium | Middel | #11, #12 |

## Phase 4 – Legislative relationships

| Issue | Prioriteit | Omvang | Afhankelijk van |
|---|---|---|---|
| [#14 Wijzigingsrelaties tussen wetten uit BWB en Cellar](https://github.com/DaLuSt/LexScope/issues/14) | high | Groot | MVP |
| [#15 AMvB koppelen aan wettelijke grondslag](https://github.com/DaLuSt/LexScope/issues/15) | medium | Middel | MVP |
| [#16 Interactieve relatievisualisatie](https://github.com/DaLuSt/LexScope/issues/16) | medium | Groot | #14 |

## Phase 5 – Personal monitoring

| Issue | Prioriteit | Omvang | Afhankelijk van |
|---|---|---|---|
| [#17 RSS-feeds per sector of onderwerp](https://github.com/DaLuSt/LexScope/issues/17) | medium | Klein | #11 |
| [#18 Persoonlijk dashboard met lokale opslag, zonder account](https://github.com/DaLuSt/LexScope/issues/18) | medium | Middel | #11 |
| [#19 Infrastructuur en privacy voor e-mailmeldingen](https://github.com/DaLuSt/LexScope/issues/19) | low | Groot | #18 |

## Phase 6 – Advanced intelligence & AI

| Issue | Prioriteit | Omvang | Afhankelijk van |
|---|---|---|---|
| [#20 AI-samenvattingen en -voorstellen via pull request](https://github.com/DaLuSt/LexScope/issues/20) | low | Groot | #11 |

## Phase 7 – International expansion

| Issue | Prioriteit | Omvang | Afhankelijk van |
|---|---|---|---|
| [#21 Architectuur en bronnen voor andere landen](https://github.com/DaLuSt/LexScope/issues/21) | low | Groot | #14 |
| [#25 Engelse versie van de website](https://github.com/DaLuSt/LexScope/issues/25) | medium | Middel | MVP |
