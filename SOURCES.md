# Bronnen

LexScope gebruikt alleen officiële bronnen met een open koppeling. Er wordt niets van webpagina's gelezen. De metingen en vondsten per bron staan in het [bronnenonderzoek](docs/onderzoek/fase-1-bronnenonderzoek.md).

| Bron | Rol | Koppeling | Levert | Licentie |
|---|---|---|---|---|
| Tweede Kamer | Primair | OData v5, JSON | Wetsvoorstellen, stukken, vergaderingen, besluiten, voorhangzaken | CC0 1.0 |
| Officiële publicaties | Primair | SRU 2.0, XML | Staatsblad: wetten en AMvB's; Staatscourant: adviezen van de Raad van State; Handelingen: besluiten van de Eerste Kamer | CC0 1.0 |
| Publicatiebureau van de EU (Cellar) | Primair | SPARQL, CSV | Voorstellen, procedures, verordeningen en richtlijnen, en welke handelingen die wijzigen | CC BY 4.0 |
| Basiswettenbestand (BWB) | Aanvullend | SRU 1.2 en XML-bestanden | Ingangsdatums, gewijzigde en ingetrokken regelingen, de wettelijke grondslag van AMvB's, en het eigen Kamerstukdossier van een wet | CC0 1.0 |

De code staat per bron in [`connectors/`](src/lexscope/connectors).

## Wat elke koppeling doet

- **Tweede Kamer.** Haalt voorstellen op die na de begindatum zijn gestart, nog open zijn of na de begindatum een document kregen. Het adres `v4/2.0` is uitgefaseerd; LexScope gebruikt `v5`.
- **Begrotingswetten.** Komen in dezelfde vraag mee als zaken van de soort `Begroting`; dat zijn hoogstens drie aanvragen extra per run. Een begroting heeft pas met de toevoeging een uniek nummer, zoals 36800-XV. Tot en met 25 december 2026 waren het 272 zaken. Twee daarvan, 36714 en 36919, zijn ramingen van de Tweede Kamer zonder voorstel van wet en vallen af. Het Staatsblad had 281 begrotings- en slotwetten; 215 daarvan noemen het nummer van een opgehaalde zaak. Bij alle 215 past de titel bij die zaak. Bij 142 zaken staat een brief van de Eerste Kamer; bij 113 is de uitkomst te lezen, telkens aangenomen. LexScope vraagt elke brief één keer op. Bij een begroting moet ook de toevoeging in de brief kloppen, en de Handelingen worden niet doorzocht.
- **Voorhang en nahang.** Haalt zaken sinds de begindatum op waarbij het veld `Voorhang` is gevuld: onderwerp, wetsartikel, einddatum en de brief. Dat kost drie aanvragen per run. Zaken van de soort `Verdrag` en zaken onder de Rijkswet goedkeuring en bekendmaking verdragen vallen af. De bron zegt niet of een ontwerp een AMvB is en noemt de latere publicatie niet, dus LexScope koppelt niets. Tot en met 24 december 2026 waren het 251 zaken; bij één ontbrak de brief en die is weggelaten.
- **Uitkomst in de Eerste Kamer.** De Eerste Kamer meldt haar besluit in een brief, die de Tweede Kamer als gescande PDF aanbiedt. LexScope leest alleen de tekstlaag en neemt de uitkomst alleen over als het dossiernummer en de vaste zin ("heeft aangenomen" of "heeft verworpen") kloppen. Elke brief wordt één keer opgehaald. Van de 124 brieven tot en met 24 december 2026 waren er 98 zo te lezen: 96 aangenomen en 2 verworpen, allemaal gelijk aan wat er met het oog te lezen is. De andere 26 zijn beelden zonder tekst.
- **Handelingen van de Eerste Kamer.** Alleen voor voorstellen waarvan geen brief te lezen is. Eén extra aanvraag per run zoekt de stemmingen en hamerstukken bij die dossiers; elk stuk wordt één keer opgehaald. LexScope neemt de uitkomst alleen over als het stuk naar het dossier linkt en een vaste zin bevat. Dat gaf bij 24 van de 26 brieven een uitkomst, waarvan 2 verworpen ([onderzoek](docs/onderzoek/fase-2-uitkomst-eerste-kamer.md)). De Handelingen verschijnen meestal pas na zeven tot negen weken.
- **Officiële publicaties.** Haalt het Staatsblad op. De dienst negeert een onbruikbaar filter en geeft dan alles terug; de koppeling leest daarom de diagnostische meldingen en stopt als er een is.
- **Advies van de Raad van State bij een AMvB.** Staat los in de Staatscourant en heeft daar een eigen publicatietype. Eén extra aanvraag per run haalt ze op. De koppeling is het adviesnummer, dat ook bij het Staatsblad staat. Een ministerie vult soms een verkeerd nummer in. Noemen beide publicaties Kamerstukken maar geen enkel gezamenlijk dossier, dan koppelt LexScope daarom niet. Tot en met 24 december 2026 gaf dat 200 adviezen bij 280 AMvB's. Alle 202 koppelingen op nummer zijn op titel gelezen: 2 waren fout, en die vallen door deze regel weg.
- **EU.** Het adres verdeelt vragen over servers die niet even ver zijn bijgewerkt. Daarom wordt elke vraag meermaals gesteld en worden de antwoorden samengevoegd: ruim driehonderd vragen per run, hoogstens vier per seconde. Ontbreekt daarna een handeling, relatie, gebeurtenis of ingangsdatum die de vorige keer bekend was, dan vraagt LexScope er opnieuw naar. Dat geldt ook voor het procedurenummer en de status van elk voorstel. Blijft een handeling weg, of past haar soort of publicatiedatum niet meer, dan blijft haar vorige record hoogstens drie runs staan. Daarna vervalt ze, en valt een dossier met een voorstel terug op wat het voorstel zelf vermeldt. Beide staan in het logboek van de run, niet op de website. Zonder die stap leken op 25 december 2026 twee gepubliceerde verordeningen in één run ineens niet meer gepubliceerd. Weigert de bron, dan wacht LexScope steeds langer. De titel van een gewijzigde handeling wordt één keer opgehaald; lukt dat niet, dan staat het CELEX-nummer er en volgt de volgende run een nieuwe poging.
- **Uitvoeringsregels van de EU.** Haalt gedelegeerde en uitvoeringshandelingen op waarvan Cellar een ingangs- of toepassingsdatum vanaf vandaag noemt, tot 15 jaar vooruit, met hun basishandeling. Dat volgt op de EU-dossiers en kost 60 tot 80 vragen per run; titels worden één keer gevraagd. Op 31 december 2026 waren het er 147. Drie daarvan vervallen al vóór hun datum en staan niet in de lijst. Bij veertien handelingen is de datum vergeleken met de officiële tekst ([uitkomst](docs/onderzoek/fase-2-gedelegeerd.md#besluit-van-31-december-2026)).
- **BWB.** Zoekt per Staatsbladnummer de geraakte regelingen en leest daar de ingangsdatums uit, en welke regelingen de publicatie wijzigt of intrekt. De titel van een regeling is `officieel` of `redactioneel`; dat blijft zichtbaar. Het zoekresultaat alleen is geen bewijs van een wijziging. Dit is veruit het langste deel van een run, ongeveer vijf minuten. Valt het Staatsblad uit, dan wordt het BWB overgeslagen.
  - **Oude publicaties:** verscheen een publicatie meer dan twee jaar geleden en staat er geen ingangsdatum meer open, dan vraagt LexScope er één keer per week naar, elk op een vaste dag. Op de andere dagen geldt de vorige uitkomst. Een correctie in de bron komt dus hooguit een week later binnen, of twee weken als de bron net op die dag uitvalt. Na nieuwe verwerkingsregels (`RULES_VERSION`) wordt alles opnieuw gevraagd.

Dossiers die LexScope al volgt, blijven meekomen als ze zijn afgedaan.

**Publicaties van vóór de begindatum.** Een voorstel dat LexScope volgt, kan vóór de begindatum al een wet zijn geworden. Zonder die publicatie lijkt het nog te lopen. Daarom vraagt LexScope het Staatsblad ook naar oudere publicaties die het dossiernummer van zo'n voorstel noemen, en Cellar naar handelingen die zo'n voorstel vaststellen. Een oudere Staatsbladpublicatie telt alleen mee bij een bekend voorstel, met dezelfde regels voor de koppeling, en wordt nooit een eigen dossier. Op 26 december 2026 stonden daardoor twee dossiers met een verkeerde status op de website: `nl-36618` en `eu-2024-0213-nle`.

## Synchronisatie

Elke nacht wordt alles volledig opgehaald. Dat is eenvoudiger en betrouwbaarder dan alleen wijzigingen vragen, en het duurt ongeveer tien minuten. Per bron wordt bijgehouden wanneer het ophalen lukte, wat de laatste fout was en van wanneer de gebruikte gegevens zijn.

## Engelse namen en titels

Cellar geeft titels en namen ook in het Engels. De Engelse titels van EU-dossiers komen al mee met de Nederlandse. Voor de titels van gewijzigde handelingen en de namen van gebeurtenissen, instellingen, onderwerpen en twaalf EuroVoc-trefwoorden zijn eigen vragen nodig. LexScope vraagt die maar één keer en bewaart het antwoord.

Op 25 december 2026 ging het om 224 titels en 242 namen. Dat kostte zes vragen en drie seconden, en er ontbrak niets. Een dag zonder nieuwe codes of gewijzigde handelingen kost geen extra vragen; komt er iets bij, dan is het er meestal één of twee. Verandert de bron later een Engelse naam, dan merkt LexScope dat niet.

## Links naar de bronnen

- Een wetsvoorstel linkt naar het voorstel bij de Tweede Kamer, een vergadering naar haar eigen pagina. De overzichtspagina per wetsvoorstel wordt niet gebruikt: die bestond bij acht van tien gecontroleerde voorstellen niet.
- Publicaties linken naar officielebekendmakingen.nl, EU-documenten naar EUR-Lex.
- **Onderwerpen.** Het Staatsblad en EUR-Lex geven zelf een onderwerp aan een publicatie. Van de EU komen daar de codes van EuroVoc-trefwoorden bij, in dezelfde vraag als de andere kenmerken.
- Een gewijzigde of ingetrokken regeling linkt naar `wetten.overheid.nl/{BWB-nummer}`. Dat adres stuurt door naar een versie met een datum. Op 25 december 2026 werkte dat bij alle vier gecontroleerde regelingen; bij de ingetrokken regeling meldt de pagina dat die niet meer geldig is.

## Hergebruik van de gegevens

De softwarelicentie (MIT) geldt niet voor de gegevens.

- **Nederlandse gegevens:** CC0 1.0. Vrij te gebruiken; bronvermelding is niet verplicht, wel netjes.
- **EU-inhoud:** CC BY 4.0. Vermeld "© Europese Unie" en geef aan dat LexScope de gegevens heeft samengevoegd en bewerkt.
- Voor de metadata van Cellar is geen aparte licentie gevonden. LexScope past er de algemene voorwaarden voor EU-inhoud op toe.

## Niet gebruikt

De website van de Eerste Kamer, de wetgevingskalender en internetconsultatie hebben geen onderzochte of toegestane koppeling. De open data van het Europees Parlement is [onderzocht](docs/onderzoek/fase-2-europees-parlement.md) en voegt voor afgeronde stappen vrijwel niets toe. De Staatscourant heeft, behalve voor adviezen van de Raad van State, geen veld waarmee wetgeving betrouwbaar te selecteren is; de [voorfase van AMvB's](docs/onderzoek/fase-2-amvb-voorfase.md) is daarom niet gekoppeld. Zie de issues [#6](https://github.com/DaLuSt/LexScope/issues/6) en [#49](https://github.com/DaLuSt/LexScope/issues/49).
