# Fase 2 – Architectuurvoorstel

Status: **goedgekeurd op 24 december 2026**, inclusief alle vijf adviezen hieronder. Onderbouwing: [fase 1](fase-1-bronnenonderzoek.md).

## Genomen besluiten

| # | Besluit | Uitkomst | Gevolg van het alternatief |
|---|---|---|---|
| 1 | BWB als vierde bron toevoegen? | **Ja** | Zonder BWB toont "Binnenkort van kracht" vrijwel alleen EU-wetgeving |
| 2 | Gedelegeerde en uitvoeringsverordeningen van de EU opnemen? | **Nee**, later | Wel opnemen voegt tot circa 3.000 vooral technische handelingen toe aan circa 1.300 dossiers |
| 3 | Begrotingswetten opnemen? | **Nee**, wel vermelden op "Over LexScope" | Wel opnemen maakt ongeveer de helft van de Staatsbladwetten begroting |
| 4 | Staatscourant in de MVP? | **Nee**, later | Wel opnemen vergt eerst onderzoek naar selectie uit 87.000 publicaties |
| 5 | Softwarelicentie | **MIT** | EUPL-1.2 verplicht anderen om aanpassingen te delen |

Daarnaast wijk ik op één punt af van de opdracht: Tweede Kamer OData **v5** in plaats van v4/2.0, omdat v4 is uitgefaseerd.

## Architectuur

```
GitHub Actions (dagelijks)
  connectors → normalisatie → koppeling → validatie → vergelijking → publicatiepoort
     4 bronnen                                                          │ alles geslaagd
                                                                        ▼
                               branch `data` (JSON) → sitegenerator → GitHub Pages
```

| Onderdeel | Taak |
|---|---|
| `connectors/` | Eén module per bron: ophalen, pagineren, opnieuw proberen, structuurcontrole |
| `normalize/` | Bronvelden omzetten naar het interne model en dossiers koppelen op officiële identificaties |
| `validate/` | Schema's, wetgevingslogica, afwijkingsdetectie |
| `store/` | Staging, wijzigingslog, laatst goede dataset |
| `site/` | HTML, zoekindex, RSS, JSON en CSV genereren |
| `monitor/` | Bronstatus en storingsissues |

### Technische keuzes

- **Python 3.13** voor de hele keten. Datums, XML, CSV en HTTP zitten in de standaardbibliotheek. Beoogde afhankelijkheden: Jinja2 en jsonschema.
- **Statische HTML met Jinja2 en gewone JavaScript**, zonder framework of bundler. Bij circa 1.300 dossiers is een framework niet nodig, en de inhoud blijft zonder JavaScript leesbaar.
- **Zoeken in de browser** via één compacte JSON-index, zonder zoekbibliotheek.
- **Alleen voor tests:** pytest, Playwright en axe-core.

## Gegevensmodel

Alle velden uit paragraaf 6.2 van de opdracht komen terug. De belangrijkste keuzes:

- **Interne ID** komt van de sterkste officiële sleutel en verandert daarna niet: `nl-36932`, `nl-stb-2026-338`, `eu-2021-0106-cod`, `eu-32025R0130`.
- **Gebeurtenis** heeft drie datums: officieel, geregistreerd door de bron en ontdekt door LexScope. Daarnaast een datumstatus (`vastgesteld`, `verwacht`, `onbekend`), bron en bronlink.
- **Status** wordt nooit los ingevoerd, maar afgeleid uit gebeurtenissen. De bepalende gebeurtenis wordt erbij bewaard.
- **Relatie** heeft altijd een type en bron. "Genoemd Kamerstuk" is een zwakker type dan "zelfde dossier".
- **Sectoren** krijgen een optioneel, leeg veld.
- **Personen** worden niet opgeslagen. Verantwoordelijken worden vastgelegd als ministerie, commissie of instelling.

### Fasen

| Nederland | Bewijs |
|---|---|
| Ingediend | Zaak met voorstel van wet |
| In behandeling Tweede Kamer | Commissie- of plenair besluit |
| Aangenomen door Tweede Kamer | Besluit "aangenomen" of "zonder stemming aannemen" |
| Besluit Eerste Kamer genomen | Brief Eerste Kamer; uitkomst nog niet bevestigd |
| Gepubliceerd | Staatsblad, met een dossier dat het BWB bevestigt. Staat de wet nog niet in het BWB, dan alleen als het Staatsblad één dossier noemt en de zaak is afgedaan |
| In werking / gedeeltelijk in werking | BWB-datum is bereikt |
| Verworpen | Besluit "verworpen" |
| Beëindigd, reden onbekend | Afgedaan zonder aanname of verwerping |

| Europese Unie | Bewijs |
|---|---|
| Voorstel | Commissievoorstel |
| In behandeling | Gebeurtenissen van Parlement of Raad |
| Voorlopig akkoord | `ENDORSE_AGRPROV…`; uitdrukkelijk niet "vastgesteld" |
| Vastgesteld | Vaststelling door de Raad of ondertekening. Goedkeuring door de Raad van een standpunt van het Parlement telt alleen als dat standpunt er is |
| Gepubliceerd | Publicatieblad |
| In werking | Datumcode `EV` bereikt; `MA` wordt apart getoond als toepassing |
| Niet meer geldig | Laatste einddatum van de geldigheid is verstreken |
| Ingetrokken | Vlag "withdrawn" |

AMvB's beginnen bij publicatie in het Staatsblad. Hun voorfase staat niet betrouwbaar in de onderzochte bronnen.
Spreken bronnen elkaar tegen, dan krijgt het dossier kwaliteitsstatus `tegenstrijdig` en toont de site de voorzichtigste status.

## Synchronisatie

1. **Dagelijks:** alle bronnen volledig. Dat duurt ongeveer tien minuten en maakt een aparte wijzigingsquery met overlap overbodig. Dossiers die al gevolgd worden, blijven meekomen als ze buiten de periode vallen.
2. **EU:** elke lijstquery meermaals uitvoeren en de resultaten samenvoegen.
3. **SRU:** elke `diagnostic` in een antwoord is een fout, nooit een resultaat.
4. **Verdwenen records** worden niet verwijderd. Na drie opeenvolgende gemiste volledige controles volgt een melding.
5. **Per bron gescheiden:** valt een bron uit, dan blijven haar laatst goede gegevens staan en gaan de andere door.

## Opslag en publicatie

- `main` bevat alleen code en is beschermd. Een aparte branch `data` bevat de dataset, per herkomst en jaar gesplitst, plus een wijzigingslog per maand.
- De workflow schrijft pas naar `data` als alle controles slagen. Elke publicatie is daardoor een herleidbare commit en terug te draaien.
- Synchroniseren, bouwen en publiceren gebeuren in **één workflow**. Zo is er geen tweede workflow nodig die door `GITHUB_TOKEN` niet zou starten.

| Workflow | Wanneer | Inhoud |
|---|---|---|
| `dagelijks.yml` | Elke nacht, buiten het hele uur | Volledige keten tot en met publicatie |
| `wekelijks.yml` | Zondag | Volledige controle, bronlinks, datums |
| `controle.yml` | Elk pull request | Tests, schema's, build, browser, toegankelijkheid, afhankelijkheden |
| `codeql.yml` | Pull request en wekelijks | Beveiligingsanalyse |

## Kwaliteitscontroles

- **Schema:** verplichte velden, geldige datums, unieke identificaties, bestaande verwijzingen.
- **Wetgevingslogica:** alle voorbeelden uit paragraaf 13.2 worden losse, geteste regels.
- **Afwijkingen**, instelbaar in één configuratiebestand. Bij meer dan 2% verdwenen records of meer dan 15% stijging blijven de vorige gegevens van die bron staan. Bij meer dan 10% statuswijzigingen of meer dan 5% gewijzigde vaststaande datums wordt er niets gepubliceerd. Een fase die alleen verandert doordat een bekende datum is bereikt, telt niet mee; anders zou elke 1 januari blokkeren.
- **Structuur:** dagelijkse vergelijking van vereiste velden met de werkelijke respons. Een uitgefaseerde API zoals v4 valt dan direct op.

## Dashboardontwerp

```
┌──────────────────────────────────────────────────────────┐
│ LexScope   Dashboard Nieuw Tijdlijn Dossiers Bronnen Over │
├──────────────────────────────────────────────────────────┤
│ [ Zoek op titel, dossier-, CELEX- of COM-nummer        ] │
│ Bijgewerkt 24 dec, 05:47 · alle bronnen werken           │
├─────────┬─────────┬─────────┬─────────┬────────┬─────────┤
│ Actief  │ Nieuw   │ In par- │ Recent  │ Binnen-│ Met     │
│         │ 30 dgn  │ lement  │ vastgest│ kort   │ deadline│
├─────────┴─────────┴─────────┼─────────┴────────┴─────────┤
│ Recente ontwikkelingen      │ Binnenkort van kracht      │
│ datum · NL/EU · wat · titel │ datum · vast/verwacht      │
├─────────────────────────────┼────────────────────────────┤
│ Wetgeving in behandeling    │ Nederland versus Europa    │
│ per fase, doorklikbaar      │ staafdiagram plus tabel    │
└─────────────────────────────┴────────────────────────────┘
```

- Elk kerncijfer linkt naar de gefilterde dossierlijst waaruit het is berekend.
- Fase en datumstatus krijgen altijd tekst, nooit alleen kleur.
- Op mobiel staat alles in één kolom. Het thema volgt het systeem en is om te schakelen.
- De tijdlijn heeft een toegankelijke lijstweergave met dezelfde gegevens.

## Teststrategie

- **Eenheid:** parsers en statusregels tegen de vastgelegde bronantwoorden.
- **Keten:** nagebootste storing, leeg antwoord, genegeerd filter, half antwoord en herstel.
- **Browser:** alle punten uit paragraaf 13.5, op mobiel en desktop.
- **Steekproef:** tien dossiers per primaire bron handmatig vergeleken en gerapporteerd.

## MVP-afbakening

**Omvang:** circa 1.300 dossiers. Dat zijn ongeveer 430 wetsvoorstellen, 290 AMvB's en 580 EU-dossiers, plus Staatsbladwetten zonder eigen Tweede Kamer-dossier.

**Bewust niet in de MVP:** alles uit paragraaf 2.3 van de opdracht, plus de onderdelen waarvoor besluit 2 tot en met 4 "nee" is.

### Pull requests

1. Repositorystructuur, licentie, testinfrastructuur en bereikbaarheidstest vanaf GitHub Actions
2. Connectors voor de bronnen, met contracttests
3. Gegevensmodel, normalisatie en koppeling
4. Validatie, afwijkingsdetectie, staging en opslag
5. Dashboard en basisontwerp
6. Dossierpagina's, zoeken, filters, tijdlijn
7. Dagelijkse en wekelijkse workflows met publicatie
8. RSS, JSON en CSV
9. Storingsissues, statuspagina, documentatie, beveiliging

## Risico's

| Risico | Maatregel |
|---|---|
| Bron weigert GitHub-servers | Testen in de eerste pull request, vóór verdere bouw |
| Migratie Tweede Kamer rond de jaarwisseling | Storingspad bewaart laatst goede gegevens |
| Uitkomst Eerste Kamer niet gestructureerd | Neutrale status tot publicatie in het Staatsblad |
| BWB-bestanden tot 59 MB | Elke regeling één keer per run lezen, met beperkt geheugengebruik |
| Geplande workflow stopt bij inactiviteit van de repository | Storing zichtbaar maken op de statuspagina; gedrag controleren in fase 4 |

## Zelf in te stellen in GitHub

- Pages: bron op "GitHub Actions" zetten.
- `main` beveiligen: pull request, review en geslaagde controles verplicht.
- Dependabot-meldingen en secret scanning aanzetten.
- Actions: standaard alleen-lezenrechten voor `GITHUB_TOKEN`.
