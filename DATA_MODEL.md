# Gegevensmodel

De centrale eenheid is het **dossier**: één wetgevingstraject met zijn gebeurtenissen, documenten en relaties. Het model staat in [`model.py`](src/lexscope/model.py); het schema waaraan elk opgeslagen dossier moet voldoen in [`validate/schema.py`](src/lexscope/validate/schema.py).

## Dossier

| Veld | Betekenis |
|---|---|
| `id` | Vast intern ID, zie hieronder |
| `origin` | `nl` of `eu` |
| `kind` | `wet`, `rijkswet`, `amvb`, `rijks-amvb`, `begrotingswet`, `verordening` of `richtlijn` |
| `title`, `language`, `alternative_titles` | Titel, de taal daarvan (`nl` of `en`) en andere titels |
| `url` | Belangrijkste officiële bronlink |
| `identifiers` | Officiële nummers: `kamerstuk`, `zaak`, `staatsblad`, `bwb`, `procedure`, `com`, `celex` |
| `subjects` | Onderwerpen volgens de bron. Hieruit leidt de website sectoren af, zie [Sectoren](#sectoren) |
| `eurovoc` | Codes van EuroVoc-trefwoorden, alleen bij de EU: `3030` staat voor `http://eurovoc.europa.eu/3030` |
| `responsible`, `institutions` | Verantwoordelijke instantie en betrokken instellingen |
| `status` | Fase, datum, bron en eventuele onzekerheid |
| `events`, `documents`, `relations` | Zie hieronder |
| `transposition_deadlines` | Omzettingstermijnen van een richtlijn |
| `sources`, `source_modified` | Gebruikte bronnen en de laatste wijziging volgens de bron |
| `quality`, `quality_notes` | `in orde` of `tegenstrijdig`, met uitleg |
| `first_fetched`, `last_changed` | Eerste keer gezien en laatste wijziging in LexScope. Relaties die er alleen door een nieuwe regel van LexScope bijkomen, en regelingen die van rechtswege vervallen, tellen niet als wijziging |
| `missing_checks` | Hoe vaak op rij het dossier in de bron ontbrak |

**ID's** zijn afgeleid van officiële nummers en vormen het adres van de dossierpagina:

| Vorm | Wanneer |
|---|---|
| `nl-36932` | Wetsvoorstel, op Kamerstuknummer |
| `nl-36800-XV` | Begrotingswet, op Kamerstuknummer met toevoeging. Zonder toevoeging hoort het nummer bij een hele reeks begrotingen |
| `nl-stb-2026-338` | Staatsbladpublicatie zonder bevestigd wetsvoorstel |
| `eu-2021-0106-cod` | EU-voorstel, op procedurenummer |
| `eu-32025R0130` | EU-handeling zonder voorstel in de gegevens, op CELEX-nummer |
| `eu-52025PC0002` | Voorstel dat nog geen procedurenummer heeft; wordt later vervangen |

Hebben meer EU-voorstellen dezelfde procedure, dan vormen ze samen één dossier. Het meest recente voorstel bepaalt dan de status.

Gaat een dossier op in een ander, of krijgt een wetsvoorstel een nieuw nummer, dan staat het oude ID met zijn vervanger in `meta.json`. Het oude adres verwijst dan door.

## Teksten en talen

Een dossier is in het Nederlands. Alleen een titel kan Engels zijn; dan staat dat in `language`. Er zijn drie soorten tekst:

- **Van de bron:** titels, onderwerpen, instellingen, soorten Kamerstukken en de stappen van EU-procedures.
- **Van LexScope:** eigen stappen, onzekerheden, opmerkingen en toelichtingen. Ze staan allemaal in `normalize/texts.py`, soms met een invulplek zoals `{number}`.
- **Fasen,** uit `model.py`.

De Engelse namen en titels van de EU-bron staan niet in het dossier, maar in `ruw/eu-cellar.json` ([ARCHITECTURE.md](ARCHITECTURE.md#opslag)). Pas bij het maken van de website zet `site/english.py` ze op hun plek, samen met de Engelse versie van de teksten van LexScope. Woorden van een Nederlandse bron blijven Nederlands. De dataset en de bestanden in `export/` veranderen daar niet door.

## Begrotingswetten

Begrotings- en slotwetten hebben het type `begrotingswet` ([#5](https://github.com/DaLuSt/LexScope/issues/5)). Ze staan in de exports en hebben een eigen pagina, maar tellen niet mee in de cijfers, Nieuw, de tijdlijn, de sectoraantallen, de feeds en Mijn overzicht. Bij Dossiers verschijnen ze pas als iemand dat type kiest.

Waar het type op rust, van sterk naar zwak:

1. **De Tweede Kamer** noemt de zaak een begroting en er is een voorstel van wet. Een publicatie die precies dat Kamerstuknummer noemt, hoort bij dat dossier.
2. **Het Staatsblad** geeft het onderwerp `Financiën | Begroting`, maar er is geen zaak bij, meestal omdat die ouder is dan de begindatum.
3. **Alleen de titel.** Dan staat dat in `quality_notes`.

Hoort een publicatie bij een zaak die de Tweede Kamer wetgeving noemt, dan is het geen begrotingswet. Onderwerp en titel tellen alleen als er geen zaak bij te vinden is.

Een begrotingswet kan ook een gewone regeling wijzigen. Dat staat dan bij de relaties en op de pagina van die regeling, net als bij andere wetten.

## Sectoren

Een sector staat niet in de dataset, want hij is een interpretatie van LexScope en geen gegeven uit een bron. De website leidt hem bij elke publicatie af uit `subjects` en `eurovoc`, met de tabel in [`sectoren.toml`](src/lexscope/site/sectoren.toml).

- Bij elke sector staat welk onderwerp of trefwoord ertoe leidde. Een titel telt nooit mee.
- Geen sector betekent: niet bekend. Nederlandse voorstellen die niet in het Staatsblad staan, hebben geen onderwerp.
- De tabel is zonder codewijziging aan te passen. Dat gaat via een pull request en vraagt goedkeuring van een mens. Een volgende publicatie past de nieuwe tabel op alle dossiers toe.
- De keuzes staan in het [onderzoek](docs/onderzoek/fase-3-sectorindeling.md).

## Gebeurtenis

| Veld | Betekenis |
|---|---|
| `kind`, `label` | Soort en omschrijving. EU-soorten en hun Nederlandse naam komen uit de bron |
| `date` | Wanneer het officieel gebeurde of gebeurt |
| `date_status` | `vastgesteld`, `verwacht` of `onbekend` |
| `source`, `url`, `note` | Bron, bronlink en toelichting |
| `discovered` | Wanneer LexScope de gebeurtenis voor het eerst zag |

Een toekomstige ingangsdatum die officieel is gepubliceerd, is `vastgesteld`. Een geplande vergadering is `verwacht`.

Een **document** heeft een nummer, titel, soort, datum, taal, bron en link. Bij een AMvB is het advies van de Raad van State ook een document, met de datum waarop het in de Staatscourant verscheen. Dat is vaak na het Staatsblad en is niet de datum van het advies zelf. Daarom is het geen gebeurtenis en telt het niet mee in status, tijdlijn of cijfers. Een **relatie** wijst naar iets buiten het dossier en komt altijd uit een officiële bron:

| Relatie | Betekenis |
|---|---|
| `nederlandse-omzetting` | Door Nederland gemelde omzetting van een richtlijn |
| `genoemd-kamerstuk` | Kamerstuk dat bij een publicatie wordt genoemd. Geen bewijs van een inhoudelijke relatie |
| `vastgesteld-voorstel` | Voorstel dat met deze EU-handeling is vastgesteld |
| `wijzigt` | Regeling die deze publicatie of EU-handeling wijzigt, volgens het Basiswettenbestand of Cellar. Bij de EU kan het ook gaan om het verbeteren van de tekst |
| `trekt-in` | Regeling die deze Nederlandse publicatie intrekt, volgens het Basiswettenbestand |
| `grondslag` | Regeling waarop deze AMvB rust, volgens het Basiswettenbestand |
| `vervalt-van-rechtswege` | Regeling die door deze Nederlandse publicatie vanzelf vervalt, zonder dat zij die intrekt, volgens het Basiswettenbestand |

`wijzigt` en `trekt-in` zeggen niet dat dit al geldt; dat volgt uit de ingangsdatums. Een regeling die de publicatie zelf invoert, staat er niet bij. Een regeling die alleen via een novelle is geraakt, ook niet. Wat een EU-handeling intrekt, wordt niet opgenomen ([onderzoek](docs/onderzoek/fase-4-wijzigingsrelaties.md)). De vorm staat in [docs/contracten.md](docs/contracten.md#43-wijzigingsrelaties-relations).

`grondslag` staat er alleen als de AMvB een eigen regeling invoert en het Basiswettenbestand de grondslag met een nummer noemt. Het gaat om de grondslag op de dag van invoering, en alleen als op die dag geen andere publicatie de regeling wijzigde. De vorm staat in [docs/contracten.md](docs/contracten.md#44-grondslag-relations).

`vervalt-van-rechtswege` staat er alleen als de bron dit over de regeling als geheel meldt. De relatie zegt niets over het dossier zelf: zij telt niet mee voor de status, de nummers, de gebeurtenissen of `last_changed`. De vorm staat in [docs/contracten.md](docs/contracten.md#46-verval-van-rechtswege-relations).

Alleen `vervalt-van-rechtswege` heeft een eigen datum (`date`): de dag waarop de regeling vervalt, als de bron er precies één noemt. Dezelfde dag kan ook als gebeurtenis in het dossier staan, maar alleen de relatie zegt welke regeling dan vervalt. Andere relaties hebben geen datum. Ze komen uit de publicatie, en de datum daarvan staat in het dossier. Eén publicatie kan dezelfde regeling op meer dan één datum wijzigen. Wanneer LexScope een relatie voor het eerst zag, staat in de [historie](#historie); bij een nieuw dossier is dat de dag waarop het dossier voor het eerst is gezien (`first_fetched`).

LexScope legt nooit een relatie op basis van een gelijke titel.

## Voorhangzaak

Een voorhangzaak is geen dossier. Ze telt niet mee in cijfers, exports en zoeken, en verwijst niet naar een dossier. De lijst staat in `voorhang.json`; de vorm staat in [docs/contracten.md](docs/contracten.md#42-voorhangzaken-voorhangjson).

| Veld | Betekenis |
|---|---|
| `id` | Zaaknummer van de Tweede Kamer |
| `subject` | Onderwerp volgens de bron |
| `article` | Wetsartikel en soort, precies zoals de bron het geeft, zoals "(lichte voorhang)" |
| `date` | Datum van de brief van de regering |
| `end_date` | Einddatum volgens de bron (`Termijn`), of `null`. LexScope rekent die nooit uit |
| `url` | De brief bij de Tweede Kamer |

## Uitvoeringsregel van de EU

Een gedelegeerde of uitvoeringshandeling waarvan een datum nog komt. Ook dit is geen dossier: ze telt niet mee in cijfers, exports, feeds en zoeken. De lijst staat in `uitvoeringsregels.json`; de vorm staat in [docs/contracten.md](docs/contracten.md#48-uitvoeringsregels-van-de-eu-uitvoeringsregelsjson).

| Veld | Betekenis |
|---|---|
| `id` | CELEX-nummer |
| `titles` | Officiële titel per taal (`nl`, `en`); minstens één |
| `published` | Datum in het Publicatieblad, of `null`. Bij handelingen van vóór oktober 2023 noemt Cellar die niet op deze plek |
| `dates` | De datums die nog komen: `in_force` (inwerkingtreding) of `application` (toepassing). `partly` betekent dat de datum voor een deel van de handeling geldt |
| `based_on` | De basishandelingen volgens Cellar, met nummer, titel en link |
| `url` | De handeling in EUR-Lex |

## Fasen

| Nederland | Europese Unie | Beide |
|---|---|---|
| ingediend | voorstel | gepubliceerd |
| in behandeling bij de Tweede Kamer | in behandeling bij Parlement en Raad | gedeeltelijk in werking |
| aangenomen door de Tweede Kamer | voorlopig akkoord | in werking |
| besluit Eerste Kamer genomen | vastgesteld | niet meer geldig |
| aangenomen door de Eerste Kamer | | ingetrokken |
| verworpen | | |
| beëindigd, reden onbekend | | |

De fase wordt bij elke run opnieuw afgeleid uit de gebeurtenissen. De belangrijkste keuzes:

- **Van voorstel naar wet (Nederland).** Een dossiernummer in het Staatsblad is geen bewijs dat dat voorstel wet is geworden. Noemt het Basiswettenbestand precies één dossier, dan geldt dat. Anders telt het nummer alleen als het Staatsblad er één noemt en het voorstel volgens de Tweede Kamer niet meer loopt.
- **Besluit Eerste Kamer.** De uitkomst komt uit de brief van de Eerste Kamer. Die geeft de fase "aangenomen door de Eerste Kamer" of "verworpen". Is de brief niet automatisch te lezen, dan gelden de Handelingen, met de datum van de vergadering. Geven die ook geen uitkomst, dan is de fase "besluit Eerste Kamer genomen" en staat dat erbij. De datum van een brief is die bij de Tweede Kamer en kan een dag na de stemming liggen, soms meer. Is een latere brief ook niet aan de titel als besluit te herkennen, dan blijft de fase "aangenomen door de Tweede Kamer", met die onzekerheid erbij.
- **Ingetrokken (Nederland).** Dat volgt uit de brief waarmee de regering of een Kamerlid het voorstel intrekt. De Tweede Kamer moet de brief aan het voorstel zelf hebben gekoppeld, en het onderwerp moet de vaste formulering hebben, zoals "Brief houdende intrekking van het wetsvoorstel". Staat het voorstel in het Staatsblad, is het verworpen of heeft de Eerste Kamer besloten, dan gaat dat voor. De datum is die van de Tweede Kamer en kan later zijn dan die in de brief. Het onderzoek staat in [docs/onderzoek/fase-2-ingetrokken-voorstellen.md](docs/onderzoek/fase-2-ingetrokken-voorstellen.md).
- **Voorlopig akkoord** is geen vaststelling. Goedkeuring door de Raad telt alleen als vaststelling als het Parlement al een standpunt had.
- **Gedeeltelijk in werking** geldt zolang een deel van de ingangsdatums nog komt of onbekend is.
- **Niet meer geldig** volgt pas na de laatste einddatum, want onderdelen kunnen eerder vervallen.

## Historie

`wijzigingen/JJJJ-MM.json` bevat elke waargenomen wijziging: datum van ontdekking, dossier, veld, oude en nieuwe waarde, officiële datum, bron en oorzaak.

| Oorzaak | Betekenis |
|---|---|
| `bron` | De officiële bron gaf iets anders |
| `normalisatie` | Onze eigen regels veranderden (`RULES_VERSION` in [`normalize`](src/lexscope/normalize/__init__.py)). Op zo'n dag krijgt ook een gelijktijdige wijziging in de bron deze oorzaak |
| `kalender` | Een al bekende datum werd bereikt |

De regelversie wordt per bron bijgehouden. Valt een bron uit bij de eerste run met nieuwe regels, dan krijgen haar wijzigingen pas bij herstel de oorzaak `normalisatie`; andere bronnen geven dan gewoon nieuws. Titel, soort, kwaliteit en omzettingstermijnen hebben geen eigen bron. Die krijgen `normalisatie` pas als het voor alle bronnen van het dossier geldt.

Hoe de bestanden zijn verdeeld, staat in de [architectuur](ARCHITECTURE.md#opslag).
