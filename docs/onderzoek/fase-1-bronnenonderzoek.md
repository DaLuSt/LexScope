# Fase 1 – Bronnenonderzoek

Uitgevoerd op 24 december 2026 met echte HTTP-aanvragen. Venster voor alle aantallen: 24 december 2024 tot en met 24 december 2026.
Aantallen zijn momentopnames.

## Conclusie

Alle drie de primaire bronnen zijn bereikbaar, vrij te hergebruiken en geschikt voor automatische verwerking. Vier bevindingen bepalen het ontwerp:

1. **De Tweede Kamer-URL uit de opdracht is uitgefaseerd.** `OData/v4/2.0` zou volgens de aankondiging vanaf 1 oktober geen resultaat meer geven. Hij antwoordt vandaag nog, maar LexScope moet `OData/v5` gebruiken.
2. **De primaire bronnen bevatten geen gestructureerde Nederlandse inwerkingtredingsdatum.** Het Basiswettenbestand (BWB) heeft die wel.
3. **Het EU-endpoint geeft wisselende resultaten.** Zes identieke aanvragen gaven 372 of 375 handelingen, samen 377 unieke.
4. **De overheid.nl-zoekdienst negeert een onbruikbaar filter en geeft dan alles terug.** Alleen een diagnostische melding in het antwoord verraadt dat.

## Overzicht

| Bron | Rol | Methode | Identificatie | Actualiteit | Licentie | Geschikt |
|---|---|---|---|---|---|---|
| Tweede Kamer | Primair | OData v5, JSON | Zaaknummer, dossiernummer met toevoeging, GUID | Wijzigingen van dezelfde week aanwezig | CC0 1.0 | Ja |
| Officiële publicaties | Primair | SRU 2.0, XML | `stb-JJJJ-N`, `behandeldDossier` | Publicaties tot en met 21 december gezien | CC0 1.0 (data.overheid.nl) | Ja, met controle op diagnostiek |
| EU Publications Office | Primair | SPARQL, CSV of JSON | CELEX, COM-nummer, procedurenummer | Publicaties tot en met 23 december gezien | CC BY 4.0 voor EU-inhoud | Ja, met herhaalde bevraging |
| Basiswettenbestand | Aanvullend | SRU 1.2 plus XML-bestanden | BWBR-nummer, Staatsbladnummer | Wijzigingen tot en met 23 december gezien | CC0 1.0 (data.overheid.nl) | Ja, aanbevolen |

## Tweede Kamer

**Getest endpoint:** `https://gegevensmagazijn.tweedekamer.nl/OData/v5`

- v5 geeft dezelfde 255 zaken en 1.945 besluiten als v4. Veel velden zijn hernoemd, bijvoorbeeld `GestartOp` naar `Datum` en `BesluitSoort` naar `Soort`. Oude namen geven een foutmelding.
- 255 wetsvoorstellen zijn in het venster gestart: 234 van de regering en 21 initiatiefvoorstellen. Nog eens 172 oudere voorstellen zijn open of kregen in het venster een document.
- Alle 427 voorstellen horen bij precies één Kamerstukdossier, en geen dossier heeft er meer dan één.
- Eén aanvraag kan dossier, documenten, besluiten en vergaderdata samen ophalen. Het maximum is 250 resultaten; pagineren werkt met `$skip`.
- Wijzigingen zijn op te vragen met `ApiGewijzigdOp`. Verwijderde records blijven bestaan met `Verwijderd = true`.
- `Kamerstukdossier.Afgesloten` was in het hele venster `false` en is dus onbruikbaar als status. `Zaak.Afgedaan` is wel bruikbaar.
- Alle 1.945 besluiten zijn via het agendapunt aan een vergaderdatum te koppelen. Toekomstige vergaderingen hebben status `Gepland`.
- **Eerste Kamer:** documenten van de soort `Brief Eerste Kamer` dragen onderwerpen als "Besluit Eerste Kamer inzake…". Ze bewijzen dat er een besluit is, maar de metadata noemt de uitkomst niet. Enkele brieven hebben een afwijkend onderwerp.
- **Beschikbaarheid:** er is geen querylimiet; bandbreedte kan per IP-adres worden verdeeld. Rond de jaarwisseling is een migratie gepland met ongeveer één werkdag uitval.

## Officiële publicaties (Staatsblad)

**Getest endpoint:** `https://repository.overheid.nl/sru`, versie 2.0

- 974 Staatsbladpublicaties: 465 wetten, 6 rijkswetten, 282 AMvB's, 5 rijks-AMvB's, 196 kleine koninklijke besluiten en 20 verbeterbladen. Alles kwam in één aanvraag van 1.000 records.
- 231 van de 471 wetten en rijkswetten hebben "begroting" in de titel.
- 458 van de 471 wetten noemen een Kamerstukdossier in `behandeldDossier`; 36 daarvan noemen er meer dan één. De 13 zonder dossiernummer worden zelfstandige dossiers.
- Koppeling met de Tweede Kamer werkt: 93 van de 255 nieuwe voorstellen hebben een Staatsbladwet, en die zijn alle 93 ook als afgedaan gemarkeerd.
- **Ook bij wetten bewijst een dossiernummer niet dat dat voorstel wet is geworden.** Van de 202 wetten buiten de begroting noemen er 36 meer dan één dossier. Soms loopt een genoemd voorstel nog (35844, 36047, 36295 en 36587), en 35968 staat bij drie wetten.
- **Het BWB noemt wel het eigen dossier.** Bij 33 wetten met meerdere genoemde dossiers gaf het BWB er precies één. Drie wetten van 21 december 2026 stonden er nog niet met een dossier in; LexScope koppelt die pas als het BWB het dossier bevestigt.
- **Noemt het Staatsblad één dossier, dan klopt dat bijna altijd.** In 127 van de 128 vergelijkbare gevallen kwam het overeen met het BWB. Bij `stb-2025-35` niet (33136 tegenover 36544); het BWB gaat voor.
- **Bij AMvB's is `behandeldDossier` geen dossieridentiteit.** Het besluit `stb-2026-338` over het Kadaster noemt ook 36761, het dossier over de Terugkeerverordening. LexScope toont dit als "genoemd Kamerstuk" en voegt dossiers er niet op samen.
- **Het documenttype is niet foutloos.** `stb-2025-303` heeft type "Wet", maar de titel begint met "Besluit van". Validatie moet zulke gevallen signaleren.
- `inwerkingtredingsdatum` staat in de index, maar was bij 0 van de 974 records gevuld.
- **Stil genegeerde filters:** een filter op `cd.datumTijdstipWijzigingWork` gaf alle 974 records met melding `SEARCH-IGNOREDQTEXT`. `dt.modified` werkt wel (37 records sinds 15 december).
- De Staatscourant heeft 87.228 publicaties in het venster. Er is geen veld gevonden dat daar betrouwbaar wetgevingstrajecten uit selecteert.
- `robots.txt` weert crawlers van deze host. LexScope gebruikt alleen de gedocumenteerde SRU-dienst en volgt geen links als crawler.

## EU Publications Office (Cellar)

**Getest endpoint:** `https://publications.europa.eu/webapi/rdf/sparql`

- 246 Commissievoorstellen voor verordeningen of richtlijnen, alle met procedurenummer: 196 COD, 36 NLE, 9 CNS en 5 APP. Daarnaast zijn 47 oudere voorstellen als lopend gemarkeerd.
- 377 vastgestelde verordeningen en richtlijnen: 131 van Parlement en Raad, 95 van de Raad en 151 van Commissie of ECB.
- **Verschillende servers:** het adres verdeelt vragen willekeurig over servers die niet even ver zijn bijgewerkt. Dezelfde vraag gaf nu eens 371 en dan weer 377 handelingen. Een grote vraag voor alle kenmerken liep bovendien op één server steeds vast. De koppeling haalt daarom eerst de nummers op, vraagt details per 100 nummers en voegt herhaalde antwoorden samen.
- Een ongefilterde telling is bijna vier keer te hoog door rectificaties. Alleen CELEX-nummers als `32025R0130` en `52025PC0101` tellen mee.
- **Tijdlijn uit officiële gebeurtenissen:** elke procedure heeft gebeurtenissen met datum, type en instelling, en officiële Nederlandse labels. Het voorlopig akkoord (`ENDORSE_AGRPROV…`) staat los van vaststelling (`APR_R1_byCONSIL`) en ondertekening (`SIGN_byEP_CONSIL`).
- **Voorstel naar wet:** `resource_legal_adopts_resource_legal` koppelt 87 van de 246 voorstellen aan de vastgestelde handeling.
- **Statusvlaggen zijn niet altijd consistent:** bij 10 van de 246 voorstellen spreken de vlag "aangenomen" en de koppeling elkaar tegen. Eén voorstel is als ingetrokken gemarkeerd.
- **Datums:** alle 377 handelingen hebben een datum met code `EV` (in werking); 123 hebben ook `MA` (toepassing). Zonder die codes lijkt de AI-verordening vijf inwerkingtredingsdatums te hebben.
- **Omzettingstermijn:** 38 vastgestelde richtlijnen hebben `directive_date_transposition`.
- **Nederlandse omzetting:** door Nederland gemelde maatregelen bevatten het Staatsbladnummer. Bij een deel ontbreekt de naam van het publicatieblad. Dan is controle tegen het Staatsblad nodig.
- **Taal:** Nederlandse titels waren er voor 599 van 623 documenten. De rest krijgt de Engelse titel met taalaanduiding.

## Basiswettenbestand (aanvullend)

**Getest:** `https://zoekservice.overheid.nl/sru/Search` (`x-connection=BWB`) en de WTI-bestanden

- Zoeken op `overheidbwb.bekendmaking=="stb-2026-27"` geeft de geraakte regelingen.
- Het WTI-bestand van zo'n regeling noemt per ingangsdatum het wijzigende Staatsblad, het Kamerstukdossier en het inwerkingtredingsbesluit.
- In een steekproef van 24 wetten en AMvB's (zonder begrotingswetten) werd voor 21 een datum gevonden met het kleinste bestand per publicatie. Twee stonden niet in het BWB.
- In een volledige run over 24 maanden hadden 415 van de 518 wetten en AMvB's (zonder publicaties met "begroting" in de titel) minstens één ingangsdatum. De overige staan niet in het BWB, of staan er zonder datum in omdat die nog niet bekend is.
- Een volledige run leest 1.164 regelingen en duurde bijna tien minuten.
- Gefaseerde inwerkingtreding is zichtbaar: `stb-2026-27` heeft 1 januari 2027 en 1 januari 2028.
- Bestanden zijn meestal kleiner dan 5 MB, met uitschieters tot 59 MB. Het kleinste bestand is niet genoeg: gefaseerde inwerkingtreding kan per regeling verschillen. De koppeling leest daarom elke geraakte regeling, één keer per run.
- Zoekresultaten zijn versies van regelingen, tot 2.247 per publicatie. Pagineren is dus nodig.
- Op één ingangsdatum kunnen wijzigingen uit verschillende Staatsbladen samenkomen, elk met een eigen inwerkingtredingsbesluit. Ze staan in aparte `details`-blokken.
- Verbeterbladen (`stb-2025-188-n1`) en losse bijlagen (`stb-2026-396-b4`) gaven bij zes geteste nummers geen treffers.
- Zonder BWB blijft alleen de wettekst over. Die verwijst vaak naar "een bij koninklijk besluit te bepalen tijdstip" en vergt interpretatie.

## Overige aanvullende bronnen

| Bron | Bevinding | Advies |
|---|---|---|
| Eerste Kamer | Website bereikbaar; geen open-data-API gevonden. Kamerstukken staan wel in de SRU-dienst. | Via bestaande bronnen |
| Wetgevingskalender | Website bereikbaar; `robots.txt` weert algemene crawlers; geen API gevonden. | Niet gebruiken |
| Internetconsultatie | Idem. `/rss` gaf een HTML-pagina. | Niet gebruiken, onderzoek als issue |
| EUR-Lex | Startpagina gaf een leeg 202-antwoord aan een script. | Alleen als link; data komt uit Cellar |
| Europees Parlement | Open-data-API v2 antwoordt. Inhoud niet onderzocht. | Onderzoek als issue |

## Niet vastgesteld

- Expliciete rate limits van overheid.nl en Cellar. Enkele parallelle aanvragen aan overheid.nl werden wel verbroken.
- Een licentie die specifiek voor Cellar-metadata geldt. De gelezen voorwaarden gaan over EU-inhoud in het algemeen.
- De exacte uitschakeldatum van v4. De aankondiging spreekt zichzelf tegen over jaartallen, maar niet over de overstap.
