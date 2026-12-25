# Fase 2 – Voorfase van AMvB's

Onderzoek voor [#2](https://github.com/DaLuSt/LexScope/issues/2), uitgevoerd op 25 december 2026 met 120 echte HTTP-aanvragen aan de open data van de Tweede Kamer (OData v5) en de SRU-dienst van overheid.nl.
Venster: 24 december 2024 tot en met 24 december 2026. Aantallen zijn momentopnames.

De vraag: is de voorfase van een AMvB te tonen, en met een officieel nummer te koppelen aan de latere publicatie in het Staatsblad?

## Conclusie

1. **Koppel de voorhang niet aan de AMvB.** Het Kamerstuknummer legt die koppeling bij 36 van de 280 AMvB's, en 2 van de 37 koppelingen zijn fout.
2. **Toon de voorhang wel als eigen lijst.** De Tweede Kamer heeft er officiële velden voor: het wetsartikel en de einddatum. Dat kost ongeveer 2 aanvragen per run.
3. **Bouw niets voor voorpublicatie in de Staatscourant.** Er waren er 7 voor een AMvB in 24 maanden, en geen veld selecteert ze.
4. **Bijvangst:** het advies van de Raad van State is bij 201 van de 280 AMvB's exact te koppelen. Het verschijnt meestal na het Staatsblad en is dus geen voorfase.

## Overzicht

De basis is 280 AMvB's en rijks-AMvB's in het Staatsblad, zonder 7 losse bijlagen. "Dekking" is het deel daarvan dat een koppeling krijgt.

| Methode | Dekking | Fouten | Extra aanvragen per run | Wat de bezoeker wint |
|---|---|---|---|---|
| Voorhang, op Kamerstuknummer met volgnummer | 36 (13%) | 2 fout en 1 twijfel op 37, alle gelezen | ongeveer 2 | Bij weinig AMvB's een link naar het ontwerp |
| Voorhang, op KetenID in de pdf van het ontwerp | minstens 40 (14%) | 1 fout op 41, alle gelezen | 2, plus 1 pdf per nieuwe brief | Idem, maar vraagt een andere pdf-lezer |
| Voorhang als eigen lijst, zonder koppeling | niet van toepassing | geen koppeling, dus geen koppelfout | ongeveer 2 | Ziet welke ontwerpen bij de Kamer liggen en tot wanneer |
| Voorpublicatie in de Staatscourant, op KetenID in de titel | 4 (1%) | 0 op 4 | 1 | Vrijwel niets |
| Advies Raad van State, op adviesnummer | 201 (72%) | 2 op 202, alle gelezen | 1 | Link naar het advies en het nader rapport, achteraf |

## Voorhang in de Tweede Kamer

- **De voorhang heeft eigen velden.** `Zaak.Voorhang` noemt het wetsartikel en de soort, bijvoorbeeld "(lichte voorhang)" of "(zware nahang)". `Zaak.Termijn` geeft de einddatum.
- In het venster zijn er 293 zulke zaken: 264 van de soort "Brief regering" en 29 van de soort "Verdrag". `Termijn` is bij alle 293 gevuld. Bij de brieven ligt die 0 tot 90 dagen na de brief, met een mediaan van 30.
- **Geen veld zegt dat het om een AMvB gaat.** Dezelfde velden gelden voor ministeriële regelingen, aanwijzingen en oprichtingen van bedrijven. Op woorden in het onderwerp lijken 119 van de 264 brieven over een AMvB te gaan; dat is een schatting.
- Het KetenID staat bij 0 van de 2.853 voorhangzaken sinds 2008 in de zaakgegevens. Ook in de titels van de bijlagen vanaf juli 2023 kwam het niet voor.

### Koppelen op Kamerstuknummer

Het Staatsblad noemt in `behandeldDossier` Kamerstukken met volgnummer, zoals `36800-XVI;7`. Dat is te vergelijken met dossier en volgnummer van de voorhangzaak.

- 208 AMvB's noemen een Kamerstuk, 205 daarvan met volgnummer. Bij 36 is een genoemd stuk een voorhangbrief, samen 37 koppelingen.
- Alle 37 zijn beoordeeld door beide titels te lezen: 34 goed, 2 fout, 1 twijfel.
  - Fout: `stb-2026-201` noemt 29247-469, een aanwijzing aan de Nederlandse Zorgautoriteit.
  - Fout: `stb-2026-483` noemt 28325-299, het ontwerp van een ander besluit. Het eigen ontwerp is 28325-301.
  - Twijfel: `stb-2026-277` noemt naast het eigen ontwerp ook een ouder ontwerp, 32847-1200.
- **Het nummer mist meer dan het vindt.** Door titels te vergelijken zijn nog eens 41 AMvB's gevonden met een voorhangbrief die het Staatsblad niet noemt. Die vergelijking is alleen gebruikt om te meten en mag geen koppeling worden.
- De toevoeging van het dossier hoort bij het nummer. Zonder die toevoeging leek een brief over een heel ander besluit te passen (36410-15).
- `behandeldDossier` betekent ook hier alleen "genoemd".

### Koppelen op KetenID in het ontwerp

Een ontwerpbesluit is een bijlage bij de brief. Het KetenID (`WGK…`) staat vaak boven de aanhef, en bij 187 van de 280 AMvB's ook in de Staatsbladtitel. Er zijn 79 ontwerpen gelezen: 54 waarvan de AMvB bekend was en 25 recente zonder bekende AMvB. Dat is geen willekeurige steekproef.

- 57 van de 79 hebben een KetenID vóór de vaststellingsformule. Dat geeft 41 koppelingen: 40 goed, 1 fout. Samen met het Kamerstuknummer komen de goede koppelingen op 56 AMvB's (20%).
- **Ministeries nemen soms een verkeerd KetenID over.** Het ontwerp bij 33037-612 draagt het nummer van een zusterbesluit en wijst dus naar `stb-2025-410` in plaats van `stb-2025-411`. Bij 32011-125 wijkt het nummer af van het Staatsblad en ontstaat geen koppeling.
- Een ontwerp noemt in voetnoten ook andere besluiten met hun KetenID. Zoeken in de hele tekst gaf daardoor een extra foute koppeling.
- **De huidige pdf-lezer van LexScope vond het KetenID in 0 van de 57 ontwerpen.** Er is dus een nieuwe afhankelijkheid nodig. Geen veld wijst aan welke bijlage het ontwerp is; hier is dat op de bijlagetitel gekozen.

### Wat een lijst zou tonen

- Van de 119 brieven die op een AMvB lijken, zijn er 9 een nahang of mededeling. Bij 52 andere is geen AMvB in het Staatsblad gevonden: een deel loopt nog. Of er ontwerpen zijn ingetrokken, is niet onderzocht.
- Bij de 75 gevonden paren zat er 65 tot 679 dagen tussen brief en Staatsblad, met een mediaan van 195. Lopende ontwerpen tellen daarin niet mee, dus de werkelijke duur kan langer zijn.
- Op 24 december 2026 was de termijn van 8 brieven nog niet voorbij.

## Voorpublicatie in de Staatscourant

- Er is geen eigen publicatietype voor een ontwerp-AMvB. De grootste soort is "overige overheidsinformatie", met 40.415 publicaties. "Ander besluit van algemene strekking" telt er 2.206, bijna allemaal iets anders.
- Op titelwoorden zijn 8 voorpublicaties gevonden: 7 voor een AMvB en 1 voor een ministeriële regeling. Zes van de 7 zijn van het ministerie van Infrastructuur en Waterstaat.
- Vijf van de 7 hebben een KetenID in de titel, en 4 daarvan staan in het Staatsblad: `stb-2025-415`, `stb-2026-64`, `stb-2026-168` en `stb-2026-339`. Alle vier zijn goed.
- Titels met "ontwerp" of "ontwerpbesluit" leverden 776 publicaties op, vooral vergunningen, ruimtelijke plannen en adviezen van de Raad van State. Daarin zijn geen andere voorpublicaties van AMvB's herkend.
- Het veld `ketenid` is gevuld bij 2 van de 2.206 "andere besluiten". Zoeken met `WGK*` in dat veld gaf 0 resultaten, zonder foutmelding.

## Advies van de Raad van State

- Het type "advies Raad van State" is wel een betrouwbare selectie: 444 publicaties, waarvan 443 met een adviesnummer. Dat past in één aanvraag.
- 279 van de 280 AMvB's noemen een adviesnummer, zoals `W06.25.00358/III`. Bij 201 staat het advies in de Staatscourant, samen 202 koppelingen. Geen nummer hoort bij twee AMvB's.
- Een willekeurige steekproef van 30 koppelingen was helemaal goed. Bij het bouwen zijn alle 202 op titel gelezen: 200 goed, 2 fout. Bij `stb-2025-311` en `stb-2025-388` droeg een advies over iets anders hun nummer. In beide gevallen noemen de twee publicaties geen enkel gezamenlijk Kamerstukdossier, en bij de goede koppelingen komt dat niet voor.
- **Het advies komt meestal te laat voor een voorfase.** 191 van de 202 verschenen na het Staatsblad, 3 op dezelfde dag en 8 eerder. De mediaan is 7 dagen erna.

## Aanbeveling

1. **Bouwen, klein:** een eigen lijst "Ligt voor bij de Tweede Kamer" met zaken waarbij `Voorhang` gevuld is: onderwerp, wetsartikel, einddatum en link.
   - Noem het voorhang, niet AMvB, want de bron maakt dat onderscheid niet.
   - Laat verdragen weg via het veld `Soort`.
   - Zeg erbij dat de uitkomst en de latere publicatie niet worden gevolgd.
2. **Niet bouwen:** koppelen van voorhang aan een AMvB, en voorpublicaties uit de Staatscourant. De AMvB blijft een dossier dat begint bij het Staatsblad.
3. **Later afwegen:** het KetenID uit de pdf van het ontwerp. Dat is de beste officiële sleutel, maar vraagt een nieuwe pdf-lezer en een oplossing voor verkeerd overgenomen nummers.
4. **Eigen issue waard:** het advies van de Raad van State als achtergrond bij een AMvB. Dit is geen onderdeel van de voorfase.

## Niet vastgesteld

- Hoeveel AMvB's een verplichte voorhang hebben. Bij 204 van de 280 is er geen gevonden; dat bewijst niet dat die er niet was.
- Of er meer gemiste paren zijn. De 41 zijn gevonden met een woordvergelijking en daarna gelezen; bij zwakke overeenkomst kan een paar gemist zijn.
- De beoordeling berust op titels, niet op vergelijking van de volledige teksten, en is door één lezer gedaan.
- Of `Termijn` wordt bijgewerkt als de Kamer om verlenging vraagt.
- Voorhang bij de Eerste Kamer, internetconsultatie en de wetgevingskalender. Die zijn hier niet bevraagd.
- Een voorpublicatie zonder herkenbaar woord in de titel zou niet zijn gevonden.
