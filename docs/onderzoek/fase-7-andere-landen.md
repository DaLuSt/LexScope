# Andere landen

Onderzoek voor issue [#21](https://github.com/DaLuSt/LexScope/issues/21), uitgevoerd op 25 december 2026. Per bron zijn een of enkele kleine aanvragen gedaan. Aantallen zijn momentopnames. Er is niets gebouwd.

## Conclusie

**Uitbreiden kan, en Ierland is het beste eerste land.** Eén open bron geeft daar het voorstel, de stappen en de uiteindelijke wet bij elkaar, met een vast nummer en een duidelijke licentie. Oostenrijk is een goede tweede: de officiële publicatie noemt zelf het parlementaire nummer en de EU-regeling die ze uitvoert.

Begin niet voordat de EU- en NL-gegevens een tijd stabiel zijn. Elk land voegt een bron toe die kan uitvallen, en iemand moet de wetgevingsprocedure van dat land kennen.

## Beoordeling

| | Ierland | Oostenrijk | Duitsland | Verenigd Koninkrijk |
|---|---|---|---|---|
| Voorstellen | [Oireachtas API](https://api.oireachtas.ie/) | [Open data van het parlement](https://www.parlament.gv.at/recherchieren/open-data), niet getest | [DIP](https://dip.bundestag.de/) van Bundestag en Bundesrat | [Bills API](https://bills-api.parliament.uk/) |
| Wetten | Zelfde bron, met link naar het Irish Statute Book | [RIS](https://www.ris.bka.gv.at/UI/Ogd.aspx) (Bundesgesetzblatt) | [Rechtsinformationsportal](https://docs.rechtsinformationen.bund.de/), proefversie | [legislation.gov.uk](https://www.legislation.gov.uk/) |
| Getest zonder sleutel | Ja, werkt | RIS: ja, werkt | DIP: nee, sleutel verplicht. Portaal: werkt | Beide: ja, werken |
| Licentie | [Oireachtas PSI Licence](https://www.oireachtas.ie/en/open-data/license/), met CC BY 4.0 | RIS: CC BY 4.0. Parlement: niet nagegaan | DIP: hergebruik mag met bronvermelding en melding van wijzigingen ([voorwaarden](https://dip.bundestag.de/documents/nutzungsbedingungen_dip.pdf)). Portaal: **nog geen licentie**, verwacht uiterlijk 2028 | legislation.gov.uk: Open Government Licence. Parlement: Open Parliament Licence, maar die pagina weigerde de aanvraag en is dus niet gelezen |
| Nummer van een voorstel | Jaar en nummer, zoals 2026/116 | Nummer van de Regierungsvorlage, met de zittingsperiode | Niet gezien, want zonder sleutel geen antwoord | Intern nummer, zoals 4124 |
| Nummer van een wet | Jaar en nummer, met ELI | BGBl-nummer, met ELI | BGBl-nummer, met ELI | Jaar en nummer |
| Voorstel naar wet | **In hetzelfde record** (`act`) | **In de publicatie**: nummer van de Regierungsvorlage (bij 5 van de 6 bekeken wetten) en datums van beide kamers | Niet nagegaan | Niet gevonden in de bekeken antwoorden |
| Link met de EU | Niet gezien | CELEX-nummer in de publicatie, bij alle 6 bekeken wetten | Niet nagegaan | Niet van toepassing sinds de brexit |
| Taal | Engels en Iers | Duits | Duits | Engels |
| Omvang | 287 lopende voorstellen; 44 wetten in 2026 | Niet geteld | Niet geteld | Niet geteld per jaar |
| Geschikt | **Ja** | **Ja**, na een test van de parlementsbron | Later, als het portaal een licentie heeft | Ja, maar de koppeling moet eerst worden uitgezocht |

- **Aanvraaglimiet:** legislation.gov.uk staat 1.500 aanvragen per vijf minuten toe ([beleid](https://www.legislation.gov.uk/fair-use-policy)). Voor de andere bronnen is geen grens gevonden. Dat betekent niet dat die er niet is.
- **Sleutel van DIP:** er is een openbare, tijdelijke sleutel. Een vaste sleutel vraag je per e-mail aan, met de naam van een contactpersoon.
- **Kort bekeken:** Luxemburg heeft een open SPARQL-bron (`data.legilux.public.lu`) die werkt en ook ontwerpen bevat; de licentie is niet nagegaan. In Frankrijk biedt de Assemblée nationale open data aan onder de Licence Ouverte; de gegevens zelf zijn niet getest. De website van het Belgisch Staatsblad gaf geen antwoord op één aanvraag.

## Wat er in het model moet veranderen

| Onderdeel | Nu | Nodig |
|---|---|---|
| `origin` | Alleen `nl` en `eu` | Een lijst van landen in de configuratie, met naam, kleur en bronnen |
| Fasen | Eén vaste lijst met Nederlandse en Europese fasen | Fasen per land, plus een kleine gemeenschappelijke indeling (ingediend, in behandeling, vastgesteld, gepubliceerd, in werking, gestopt) voor filters en cijfers |
| `kind` | Nederlandse en Europese soorten | Soorten per land, met een gemeenschappelijke groep zoals wet of lagere regeling |
| `identifiers` | Vaste namen, zoals `kamerstuk` en `celex` | Eigen nummers per land. ELI als extra nummer waar de bron het geeft |
| ID's | `nl-…` en `eu-…` | Zelfde vorm: `ie-2026-116`. Bestaande adressen veranderen niet |
| `language` | `nl` of `en` | Ook `de` en `ga` |
| Omzetting | Alleen de Nederlandse omzetting | Omzetting per land. De EU-bron vermeldt gemelde maatregelen per lidstaat; dat is hier niet onderzocht |
| Sectoren | Tabel op Nederlandse onderwerpen en EuroVoc | Tabel per land, of geen sector. Een mens moet die goedkeuren |
| Dashboard | Vergelijkt Nederland en Europa | Keuze van landen. Aantallen zijn niet zonder meer vergelijkbaar, want procedures en soorten verschillen |

**Omvang van het werk:** 15 Python-bestanden gebruiken nu `origin`. Ook sjablonen en scripts gaan op verschillende plekken uit van twee herkomsten. Het verstandigst is dat eerst los te maken, zonder dat er iets zichtbaar verandert, en pas daarna een land toe te voegen.

**Grootte van de pagina's:** extra landen lopen tegen dezelfde grens aan als [oudere dossiers](fase-2-oudere-dossiers.md). Eerst moeten de zoekindex en Alle dossiers per periode worden gesplitst.

## Voorgestelde volgorde

1. `origin`, fasen en soorten instelbaar maken, zonder zichtbare verandering.
2. Zoekindex per periode splitsen, samen met [#8](https://github.com/DaLuSt/LexScope/issues/8).
3. Ierland toevoegen ([#88](https://github.com/DaLuSt/LexScope/issues/88)), met een beoordeling van de fasen door iemand die de procedure kent.
4. Daarna pas beslissen over Oostenrijk.

## Niet onderzocht

Volledigheid en betrouwbaarheid over langere tijd, lagere regelgeving, de bronnen van deelstaten en regio's, en of GitHub Actions deze bronnen kan bereiken.
