# Sectorindeling

Voorstel voor issue [#11](https://github.com/DaLuSt/LexScope/issues/11), gemaakt op 25 december 2026 met de dataset van die dag (1.312 dossiers). De eigenaar keurde het op dezelfde dag goed. De tabel staat in [`sectoren.toml`](../../src/lexscope/site/sectoren.toml). Een latere wijziging vraagt opnieuw goedkeuring van een mens.

## Voorstel

Leid een sector alleen af uit een onderwerp dat de officiële bron zelf aan het dossier gaf, via een vaste tabel die iedereen kan nalezen. Nooit uit de titel, en niet met AI.

| Bron | Gebruik |
|---|---|
| Onderwerp in het Staatsblad | Tabel hieronder |
| Onderwerp in EUR-Lex | Tabel hieronder |
| EuroVoc, de trefwoorden van de EU | Alleen voor vier sectoren waar de onderwerpen te grof voor zijn |

- Bij elk dossier staat welk onderwerp tot de sector leidde.
- Een dossier kan bij meer sectoren horen.
- Zonder passend onderwerp staat er "Nog geen sector bekend". Dat betekent niet dat het dossier geen sector raakt.
- De tabel komt in een eigen bestand en is zonder codewijziging aan te passen.

## Wat dit oplevert

298 van de 732 Nederlandse en 388 van de 580 EU-dossiers krijgen minstens één sector.

| Sector | Nederland | EU |
|---|---|---|
| Overheid en publieke dienstverlening | 42 | 3 |
| Mobiliteit en transport | 44 | 39 |
| Automotive en voertuigindustrie | 0 | 14 |
| Zorg en gezondheidszorg | 42 | 23 |
| Financiële dienstverlening | 15 | 3 |
| Energie en nutsvoorzieningen | 19 | 24 |
| Onderwijs en wetenschap | 21 | 18 |
| Landbouw en voedselvoorziening | 17 | 166 |
| Industrie en maakindustrie | 0 | 34 |
| Bouw en infrastructuur | 27 | 1 |
| Handel en retail | 2 | 6 |
| Telecom en digitale infrastructuur | 0 | 11 |
| ICT en software | 8 | 14 |
| Cybersecurity | 0 | 10 |
| Milieu en duurzaamheid | 27 | 69 |
| Arbeid en sociale zekerheid | 64 | 17 |
| Consumenten en burgerrechten | 0 | 67 |
| Internationale handel en logistiek | 0 | 35 |

**Beperkingen**

- **Lopende Nederlandse voorstellen hebben geen onderwerp.** Dat komt pas bij publicatie in het Staatsblad. Het gaat om 262 dossiers.
- **Zes sectoren blijven leeg voor Nederland:** Automotive, Industrie, Telecom, Cybersecurity, Consumenten en burgerrechten, en Internationale handel en logistiek. Het Staatsblad had daar in deze periode geen passend onderwerp voor. Een lege sector mag niet lezen als "er speelt niets".
- **Brede onderwerpen zeggen niets over een sector**, zoals "Interne markt - Beginselen" of "Financiën: Belasting". Die blijven leeg.

## Onderzocht en niet voorgesteld

- **De Kamercommissie die een voorstel behandelt.** Die is bij 244 van de 262 voorstellen zonder onderwerp bekend. Vertaald naar een sector week ze bij 9 van de 59 vergelijkbare dossiers af van het officiële onderwerp. Zo valt de Warenwet onder de commissie voor Volksgezondheid. Het zou wel kunnen als aparte aanduiding, zoals "Behandeld door de commissie voor …".
- **SBI, de bedrijfsindeling van het CBS.** Geen van onze bronnen geeft een SBI-code. We zouden die zelf moeten toekennen.
- **De TaxonomieBeleidsagenda.** De onderwerpen in het Staatsblad lijken daaruit te komen. Dat is niet nagegaan.
- **EuroVoc voor alle sectoren.** Van de 670 EU-documenten hebben er 665 trefwoorden, samen 1.344 verschillende. Zo'n tabel is niet meer door een mens na te lezen.
- **Subsector en type organisatie.** Geen bron geeft die. Het onderwerp van de bron staat wel bij elk dossier.

## Besloten

De eigenaar keurde deze aanpak en de tabellen goed. Sectoren die voor Nederland leeg blijven, zijn zichtbaar met uitleg. Twee keuzes om te onthouden: voedsel valt onder Landbouw, en gegevensbescherming onder Consumenten en burgerrechten.

## Tabel: Nederland

| Onderwerp in het Staatsblad | Dossiers | Sector |
|---|---|---|
| Bestuur: De Nederlandse Antillen en Aruba | 3 | Overheid en publieke dienstverlening |
| Bestuur: Gemeenten | 2 | Overheid en publieke dienstverlening |
| Bestuur: Organisatie en beleid | 12 | Overheid en publieke dienstverlening |
| Bestuur: Parlement | 2 | Overheid en publieke dienstverlening |
| Bestuur: Provincies | 2 | Overheid en publieke dienstverlening |
| Bestuur: Rijksoverheid | 1 | Overheid en publieke dienstverlening |
| Economie: Handel | 2 | Handel en retail |
| Economie: ICT | 8 | ICT en software |
| Economie: Transport | 1 | Mobiliteit en transport |
| Financiën: Financieel toezicht | 15 | Financiële dienstverlening |
| Huisvesting: Bouwen en verbouwen | 5 | Bouw en infrastructuur |
| Landbouw: Dieren | 9 | Landbouw en voedselvoorziening |
| Landbouw: Organisatie en beleid | 5 | Landbouw en voedselvoorziening |
| Landbouw: Planten | 3 | Landbouw en voedselvoorziening |
| Landbouw: Voedselkwaliteit | 2 | Landbouw en voedselvoorziening |
| Natuur en milieu: Afval | 4 | Milieu en duurzaamheid |
| Natuur en milieu: Bodem | 3 | Milieu en duurzaamheid |
| Natuur en milieu: Energie | 19 | Energie en nutsvoorzieningen |
| Natuur en milieu: Lucht | 4 | Milieu en duurzaamheid |
| Natuur en milieu: Natuur- en landschapsbeheer | 4 | Milieu en duurzaamheid |
| Natuur en milieu: Organisatie en beleid | 12 | Milieu en duurzaamheid |
| Natuur en milieu: Stoffen | 1 | Milieu en duurzaamheid |
| Natuur en milieu: Water | 2 | Milieu en duurzaamheid |
| Onderwijs en wetenschap: Basisonderwijs | 3 | Onderwijs en wetenschap |
| Onderwijs en wetenschap: Beroepsonderwijs | 5 | Onderwijs en wetenschap |
| Onderwijs en wetenschap: Hoger onderwijs | 2 | Onderwijs en wetenschap |
| Onderwijs en wetenschap: Organisatie en beleid | 8 | Onderwijs en wetenschap |
| Onderwijs en wetenschap: Overige vormen van onderwijs | 1 | Onderwijs en wetenschap |
| Onderwijs en wetenschap: Voortgezet onderwijs | 5 | Onderwijs en wetenschap |
| Openbare orde en veiligheid: Politie, brandweer en hulpdiensten | 10 | Overheid en publieke dienstverlening |
| Recht: Bestuursrecht | 4 | Overheid en publieke dienstverlening |
| Recht: Staatsrecht | 11 | Overheid en publieke dienstverlening |
| Ruimte en infrastructuur: Netwerken | 2 | Bouw en infrastructuur |
| Ruimte en infrastructuur: Organisatie en beleid | 19 | Bouw en infrastructuur |
| Ruimte en infrastructuur: Ruimtelijke ordening | 2 | Bouw en infrastructuur |
| Ruimte en infrastructuur: Waterkeringen en waterbeheer | 1 | Bouw en infrastructuur |
| Sociale zekerheid: Gezin en kinderen | 10 | Arbeid en sociale zekerheid |
| Sociale zekerheid: Organisatie en beleid | 13 | Arbeid en sociale zekerheid |
| Sociale zekerheid: Ouderen | 1 | Arbeid en sociale zekerheid |
| Sociale zekerheid: Werkloosheid | 1 | Arbeid en sociale zekerheid |
| Sociale zekerheid: Ziekte en arbeidsongeschiktheid | 2 | Arbeid en sociale zekerheid |
| Verkeer: Luchtvaart | 11 | Mobiliteit en transport |
| Verkeer: Organisatie en beleid | 7 | Mobiliteit en transport |
| Verkeer: Spoor | 1 | Mobiliteit en transport |
| Verkeer: Water | 15 | Mobiliteit en transport |
| Verkeer: Weg | 11 | Mobiliteit en transport |
| Werk: Arbeidsomstandigheden | 6 | Arbeid en sociale zekerheid |
| Werk: Arbeidsvoorwaarden | 17 | Arbeid en sociale zekerheid |
| Werk: Organisatie en beleid | 13 | Arbeid en sociale zekerheid |
| Werk: Werkgelegenheid | 6 | Arbeid en sociale zekerheid |
| Zorg en gezondheid: Geneesmiddelen en medische hulpmiddelen | 5 | Zorg en gezondheidszorg |
| Zorg en gezondheid: Gezondheidsrisico's | 7 | Zorg en gezondheidszorg |
| Zorg en gezondheid: Jongeren | 4 | Zorg en gezondheidszorg |
| Zorg en gezondheid: Organisatie en beleid | 28 | Zorg en gezondheidszorg |
| Zorg en gezondheid: Verzekeringen | 2 | Zorg en gezondheidszorg |
| Zorg en gezondheid: Voeding | 1 | Landbouw en voedselvoorziening |

**Zonder sector:** Cultuur en recreatie: Cultuur; Cultuur en recreatie: Media; Cultuur en recreatie: Organisatie en beleid; Economie: Markttoezicht; Economie: Ondernemen; Economie: Organisatie en beleid; Economie: Overige economische sectoren; Financiën: Belasting; Financiën: Inkomensbeleid; Financiën: Organisatie en beleid; Huisvesting: Huren en verhuren; Huisvesting: Organisatie en beleid; Internationaal: Defensie; Internationaal: Europese zaken; Internationaal: Internationale samenwerking; Internationaal: Organisatie en beleid; Migratie en integratie: Immigratie; Migratie en integratie: Integratie; Migratie en integratie: Organisatie en beleid; Openbare orde en veiligheid: Criminaliteit; Openbare orde en veiligheid: Organisatie en beleid; Openbare orde en veiligheid: Staatsveiligheid; Openbare orde en veiligheid: Terrorisme; Recht: Burgerlijk recht; Recht: Organisatie en beleid; Recht: Rechtspraak; Recht: Strafrecht.

## Tabel: EU

| Onderwerp in EUR-Lex | Dossiers | Sector |
|---|---|---|
| Afval | 12 | Milieu en duurzaamheid |
| Afvalstoffen | 3 | Milieu en duurzaamheid |
| Algemene douaneaspecten | 1 | Internationale handel en logistiek |
| Algemene handelsaspecten | 1 | Internationale handel en logistiek |
| Bankentoezicht | 1 | Financiële dienstverlening |
| Bescherming van gegevens | 9 | Consumenten en burgerrechten |
| Bosbouw | 2 | Landbouw en voedselvoorziening |
| Bouwproducten, machines, kabelbanen, persoonlijke beschermingsmiddelen | 1 | Industrie en maakindustrie, Bouw en infrastructuur |
| Brandstoffen | 1 | Energie en nutsvoorzieningen |
| Burgerschap van de Unie | 5 | Consumenten en burgerrechten |
| Chemische stoffen en hetgeen daarmee verband houdt | 16 | Industrie en maakindustrie |
| Communautair kwekersrecht | 1 | Landbouw en voedselvoorziening |
| Consumentenbescherming | 53 | Consumenten en burgerrechten |
| Cosmetica, speelgoed | 6 | Industrie en maakindustrie, Handel en retail |
| Dierenwelzijn | 1 | Landbouw en voedselvoorziening |
| Douane-unie | 3 | Internationale handel en logistiek |
| Douanerechten: communautaire tariefcontingenten | 2 | Internationale handel en logistiek |
| Douanerechten: nationale tariefcontingenten | 4 | Internationale handel en logistiek |
| Douanerechten: schorsingen | 6 | Internationale handel en logistiek |
| Dumping | 1 | Internationale handel en logistiek |
| Eieren en pluimvee | 1 | Landbouw en voedselvoorziening |
| Energie | 16 | Energie en nutsvoorzieningen |
| Fytosanitaire wetgeving | 34 | Landbouw en voedselvoorziening |
| GGO's | 1 | Landbouw en voedselvoorziening |
| Gemeenschappelijk douanetarief | 16 | Internationale handel en logistiek |
| Gemeenschappelijke markt voor kernenergie | 5 | Energie en nutsvoorzieningen |
| Gemeenschappelijke ordening der landbouwmarkten | 3 | Landbouw en voedselvoorziening |
| Geneesmiddelen | 4 | Zorg en gezondheidszorg |
| Handelsbeschermingsinstrumenten | 2 | Internationale handel en logistiek |
| Handelspolitiek | 17 | Internationale handel en logistiek |
| Industrie | 3 | Industrie en maakindustrie |
| Industriebeleid | 7 | Industrie en maakindustrie |
| Informatica | 6 | ICT en software |
| Instandhouding van de biologische rijkdommen van de zee | 1 | Landbouw en voedselvoorziening, Milieu en duurzaamheid |
| Landbouw en visserij | 8 | Landbouw en voedselvoorziening |
| Landbouwstructuren | 1 | Landbouw en voedselvoorziening |
| Levensmiddelen | 69 | Landbouw en voedselvoorziening |
| Levensmiddelen – ingrediënten, sporen, residuen, handelsnormen | 23 | Landbouw en voedselvoorziening |
| Medische hulpmiddelen | 1 | Zorg en gezondheidszorg |
| Meetinstrumenten | 1 | Industrie en maakindustrie |
| Microprudentiële taken | 2 | Financiële dienstverlening |
| Milieu | 64 | Milieu en duurzaamheid |
| Milieu, energie-efficiëntie | 7 | Milieu en duurzaamheid, Energie en nutsvoorzieningen |
| Motorvoertuigen, met inbegrip van landbouw- en bosbouwtrekkers | 1 | Automotive en voertuigindustrie |
| Officiële controles, veterinaire controles | 1 | Landbouw en voedselvoorziening |
| Onderwijs, beroepsopleiding en jeugd | 3 | Onderwijs en wetenschap |
| Onderzoek en onderwijs | 1 | Onderwijs en wetenschap |
| Onderzoek en technologische ontwikkeling | 14 | Onderwijs en wetenschap |
| Overheidsopdrachten van de Europese Unie | 3 | Overheid en publieke dienstverlening |
| Pesticiden, biociden | 28 | Landbouw en voedselvoorziening |
| Preferentiële stelsels | 1 | Internationale handel en logistiek |
| Rechten van de mens | 1 | Consumenten en burgerrechten |
| Sociale bepalingen | 8 | Arbeid en sociale zekerheid |
| Sociale zekerheid van migrerende werknemers | 2 | Arbeid en sociale zekerheid |
| Staal | 1 | Industrie en maakindustrie |
| Staalindustrie | 1 | Industrie en maakindustrie |
| Structuurfondsen voor de landbouw | 4 | Landbouw en voedselvoorziening |
| Teeltmateriaal | 2 | Landbouw en voedselvoorziening |
| Telecommunicatie | 9 | Telecom en digitale infrastructuur |
| Veevoeder | 3 | Landbouw en voedselvoorziening |
| Verordeningen inzake bilaterale vrijwaring | 1 | Internationale handel en logistiek |
| Vervoer | 39 | Mobiliteit en transport |
| Vervuiling | 10 | Milieu en duurzaamheid |
| Veterinaire wetgeving | 8 | Landbouw en voedselvoorziening |
| Visserij en aquacultuur | 2 | Landbouw en voedselvoorziening |
| Visserijbeleid | 63 | Landbouw en voedselvoorziening |
| Volksgezondheid | 23 | Zorg en gezondheidszorg |
| Vrij verkeer van werknemers | 7 | Arbeid en sociale zekerheid |
| Wereldhandelsorganisatie | 1 | Internationale handel en logistiek |
| Werkgelegenheid | 4 | Arbeid en sociale zekerheid |
| Wijn | 1 | Landbouw en voedselvoorziening |
| Zaai- en plantgoed | 2 | Landbouw en voedselvoorziening |

**Zonder sector:** Aanpassing van de wetgeving; Accijns; Accijnzen; Administratieve samenwerking; Associatie-overeenkomst; Begroting; Belasting over de toegevoegde waarde; Belastingen; Bepalingen betreffende de instellingen; Betalingsbalans; Bijlage 4 Bepalingen van het recht van de Unie als bedoeld in artikel 9; Bijstand; Bijstand aan Oekraïne; Civiele bescherming; Cohesiefonds; Coördinatie der structurele instrumenten; Cultuur; Doorzichtigheid in de financiële betrekkingen tussen lidstaten en openbare bedrijven; EU-maatregelen uit solidariteit met Oekraïne; Economisch en monetair beleid; Economische en Monetaire Unie; Economische politiek; Economische, sociale en territoriale samenhang; Euro; Europees Sociaal Fonds (ESF); Extern optreden van de Unie; Externe betrekkingen; Financiële bepalingen; Gemeenschappelijk buitenlands en veiligheidsbeleid; Gemeenschappelijke ondernemingen; Goederen – algemene bepalingen; Groepsvrijstellingsverordeningen; Harmonisatie van wetgeving; Hoofddoelstellingen en taken van de verdragen; Inlichtingen en verificaties; Intellectuele eigendom; Intellectuele, industriële en commerciële eigendom; Interne markt - Beginselen; Investeringen; Justitie en binnenlandse zaken; Justitiële samenwerking in burgerlijke zaken; Justitiële samenwerking in strafzaken; Kleine en middelgrote ondernemingen; Landen en gebieden overzee; Mededinging; Migratie- en asielbeleid; Ontwikkelingssamenwerking; Overig; Overige; Oversight; Politiële samenwerking; Rapportage; Regionaal beleid; Ruimte; Ruimte van vrijheid, veiligheid en recht; Samenwerking; Statistieken; Steunmaatregelen van de lidstaten; Tabak; Technische belemmeringen; Technologie; Trans-Europese netwerken; Uitwisseling van informatie en toegang van het publiek tot documenten; Veiligheid van de werknemers en van de bevolking; Verspreiding van kennis; Vrij verkeer van goederen; Vrij verkeer van kapitaal; Vrij verkeer van personen; Vrijheid van vestiging.

## Tabel: EuroVoc

| Sector | Trefwoorden |
|---|---|
| Cybersecurity | computercriminaliteit, cyberveerkracht, informatiebeveiliging |
| Automotive en voertuigindustrie | bedrijfsvoertuig, elektrisch voertuig, licht voertuig, motorvoertuig |
| ICT en software | informatietechnologie, kunstmatige intelligentie |
| Telecom en digitale infrastructuur | telecommunicatiebeleid, telecommunicatiemateriaal, telecommunicatieregelgeving |
