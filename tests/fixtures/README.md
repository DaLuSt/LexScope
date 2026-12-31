# Testfixtures

Echte bronantwoorden, ongewijzigd of alleen opnieuw ingesprongen tenzij anders vermeld, opgehaald op 24 december 2026.
Persoonsgegevens zijn niet opgevraagd: `ZaakActor` staat er zonder naam in; `Stemming` en EU-ondertekenaars ontbreken bewust.

| Bestand | Bron | Waarvoor |
|---|---|---|
| `tweedekamer/zaak-36932-aangenomen.json` | Tweede Kamer OData v5 | Volledig traject tot en met besluit Eerste Kamer |
| `tweedekamer/zaak-36777-verworpen.json` | Tweede Kamer OData v5 | Verworpen wetsvoorstel |
| `tweedekamer/zaak-36364-ingetrokken.json` | Tweede Kamer OData v5 | Ingetrokken na aanneming door de Tweede Kamer. Opgehaald op 31 december 2026 |
| `tweedekamer/zaak-35825-ingetrokken.json` | Tweede Kamer OData v5 | Ingetrokken, maar nog niet als afgedaan gemarkeerd. Opgehaald op 31 december 2026 |
| `tweedekamer/zaak-36945-IIA-begroting.json` | Tweede Kamer OData v5 | Begrotingswet met een nummer dat pas met de toevoeging uniek is. Eén van de 272 zaken; het totaal is daarop aangepast. Opgehaald op 25 december 2026 |
| `tweedekamer/fout-top-limiet.json` | Tweede Kamer OData v5 | Foutantwoord bij `$top` boven 250 |
| `tweedekamer/voorhang.json` | Tweede Kamer OData v5 | Drie voorhangzaken: met alleen de brief, met latere stukken, en één zonder brief. Opgehaald op 25 december 2026 |
| `tweedekamer/brief-*.pdf` | Tweede Kamer OData v5, `/resource` | Brieven van de Eerste Kamer. Ingekort: alleen de tekenlijsten en de tekst tot en met de zin over de uitkomst, zonder beeld, ondertekening en metadata |
| `overheid/staatsblad-wet-amvb.xml` | repository.overheid.nl SRU 2.0 | Twee wetten (één met drie dossiers) en één AMvB |
| `overheid/staatscourant-adviezen.xml` | repository.overheid.nl SRU 2.0 | Vier adviezen van de Raad van State: twee met hetzelfde nummer over iets anders, en één zonder nummer. Vier van de 444 records; het totaal is daarop aangepast. Opgehaald op 25 december 2026 |
| `overheid/handelingen-zoeken.xml` | repository.overheid.nl SRU 2.0 | Drie stukken uit de Handelingen van de Eerste Kamer. Drie van de 22 records; het totaal is daarop aangepast. Opgehaald op 25 december 2026 |
| `overheid/h-ek-*.xml` | repository.overheid.nl | Stemmingen en hamerstukken van de Eerste Kamer. Ingekort: alleen het onderwerp en de alinea met de uitkomst, zonder metadata, sprekers en namen van leden (ook niet in de naam van een fractie). Opgehaald op 25 december 2026 |
| `bwb/sru-stb-2026-27.xml` | zoekservice.overheid.nl, BWB | Van Staatsbladnummer naar geraakte regeling |
| `bwb/BWBR0052660.WTI` | BWB-repository | Gestructureerde inwerkingtredingsdatum, redactionele citeertitel en grondslag |
| `bwb/BWBR0052753.WTI` | BWB-repository | Officiële citeertitel. Opgehaald op 25 december 2026 |
| `bwb/BWBR0052001.WTI` | BWB-repository | Twee versies van de wettelijke grondslag. Opgehaald op 25 december 2026 |
| `bwb/BWBR0052870-ingekort.WTI` | BWB-repository | Grondslag zonder BWB-nummer. Ingekort: alleen de algemene informatie en de grondslag. Opgehaald op 25 december 2026 |
| `eu/voorstel-52021PC0206.csv` | Cellar SPARQL | Eigenschappen van een Commissievoorstel |
| `eu/verordening-32024R1689.csv` | Cellar SPARQL | Eigenschappen van een vastgestelde verordening |
| `eu/gebeurtenissen-2021-106.csv` | Cellar SPARQL | Gebeurtenissen van één procedure |
| `eu/datumannotaties-32024R1689.csv` | Cellar SPARQL | Onderscheid inwerkingtreding en toepassing |
| `eu/nl-omzetting-32019L1937.csv` | Cellar SPARQL | Door Nederland gemelde omzettingsmaatregelen |
| `eu/engelse-namen.csv` | Cellar SPARQL | Engelse namen van een instelling, een gebeurtenis en een EuroVoc-trefwoord. Opgehaald op 25 december 2026 |
| `eu/koppeling.json` | Cellar SPARQL | Antwoorden op de vragen van de koppeling, voor één richtlijn, de richtlijn die ze wijzigt en één voorstel (per vraag een lijst CSV-regels). Relaties, trefwoorden en titel van de gewijzigde richtlijn opgehaald op 25 december 2026 |
| `eu/uitvoeringsregels.json` | Cellar SPARQL | Antwoorden over drie gedelegeerde en uitvoeringsverordeningen en hun basishandelingen, per vraag een lijst CSV-regels en uit acht herhalingen samengevoegd. Opgehaald op 31 december 2026 |
