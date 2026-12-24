# Voorstel backlog en roadmap

Status: **voorstel**. Deze issues zijn nog niet aangemaakt in GitHub. Na akkoord krijgt elk issue de tien onderdelen uit paragraaf 2.4 van de opdracht.

## Roadmap

| Fase | Inhoud | Start pas als |
|---|---|---|
| 1 – Foundation & MVP | Pull requests 1 tot en met 9 | Akkoord op het architectuurvoorstel |
| 2 – Data enrichment | Meer bronnen en rijkere gegevens | MVP stabiel opgeleverd |
| 3 – Sector intelligence | Sectoren en impact | Beleidsgebieden uit fase 2 op orde |
| 4 – Legislative relationships | Relaties en visualisatie | Betrouwbare relaties in fase 2 |
| 5 – Personal monitoring | Persoonlijke radar, meldingen | Sectorindeling uit fase 3 |
| 6 – Advanced intelligence & AI | Samenvattingen, voorstellen | Reviewproces voor AI ingericht |
| 7 – International expansion | Andere landen | Model bewezen voor NL en EU |

## Voorgestelde issues

Omvang: K = klein, M = middel, G = groot.

| # | Titel | Fase | Labels | Prioriteit | Omvang | Afhankelijk van |
|---|---|---|---|---|---|---|
| 1 | Uitkomst van besluiten Eerste Kamer vaststellen | 2 | `research` `data-quality` | high | M | – |
| 2 | Voorfase van AMvB's zichtbaar maken (voorhang, Staatscourant) | 2 | `research` `source-integration` | high | G | – |
| 3 | EU-implementatiemonitor voor Nederlandse omzetting | 2 | `feature` | high | G | – |
| 4 | Gedelegeerde en uitvoeringsverordeningen van de EU | 2 | `source-integration` | medium | M | – |
| 5 | Begrotingswetten opnemen als apart type | 2 | `enhancement` | low | K | – |
| 6 | Internetconsultatie: toegestane koppeling onderzoeken | 2 | `research` `source-integration` | medium | K | – |
| 7 | Open data Europees Parlement onderzoeken | 2 | `research` `source-integration` | medium | M | – |
| 8 | Dossiers ouder dan 24 maanden inladen | 2 | `enhancement` `performance` | medium | M | – |
| 9 | Uitgebreid zoeken, ook in documenttekst | 2 | `feature` `performance` | medium | G | 8 |
| 10 | Uitgebreidere rapportages en exports | 2 | `enhancement` | low | M | – |
| 11 | Configureerbare sectorindeling, inclusief toets aan bestaande standaarden | 3 | `feature` `research` | high | G | – |
| 12 | Sectorgerichte impactanalyse met bronpassages | 3 | `feature` | medium | G | 11 |
| 13 | Impactdashboard per sector | 3 | `feature` | medium | M | 11, 12 |
| 14 | Wijzigingsrelaties tussen wetten uit BWB en Cellar | 4 | `feature` `architecture` | high | G | BWB-koppeling |
| 15 | AMvB koppelen aan wettelijke grondslag | 4 | `research` `data-quality` | medium | M | – |
| 16 | Interactieve relatievisualisatie | 4 | `feature` `accessibility` | medium | G | 14 |
| 17 | RSS-feeds per sector of onderwerp | 5 | `feature` | medium | K | 11 |
| 18 | Persoonlijk dashboard met lokale opslag, zonder account | 5 | `feature` | medium | M | 11 |
| 19 | Infrastructuur en privacy voor e-mailmeldingen | 5 | `research` `security` | low | G | 18 |
| 20 | AI-samenvattingen en -voorstellen via pull request | 6 | `research` `future` | low | G | 11 |
| 21 | Architectuur en bronnen voor andere landen | 7 | `research` `future` | low | G | 14 |
