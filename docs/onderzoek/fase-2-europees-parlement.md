# Open data van het Europees Parlement

Onderzoek voor issue [#7](https://github.com/DaLuSt/LexScope/issues/7), uitgevoerd op 25 december 2026 met echte aanvragen aan `https://data.europarl.europa.eu/api/v2`. Aantallen zijn momentopnames.

## Conclusie

**Niet koppelen voor stappen die al geweest zijn; die staan al in Cellar.** Wel kansrijk is één onderdeel: de agenda van plenaire vergaderingen. Die noemt geplande debatten en stemmingen met een officieel procedurenummer, en zulke verwachte datums heeft LexScope nu niet voor de EU. Eerst moet duidelijk zijn hoe lang van tevoren die agenda verschijnt.

## Vergelijking met Cellar

Twaalf gewone wetgevingsprocedures uit de dataset, gelijkmatig gekozen op procedurenummer (2018 tot en met 2026). Elke procedure is opgevraagd met `procedures/{jaar}-{nummer}`; alle twaalf werden gevonden.

| | Aantal |
|---|---|
| Stappen in de open data van het Parlement | 175 |
| Op een datum die ook in Cellar staat | 171 |
| Op een datum die niet in Cellar staat | 4 |
| Stappen in de toekomst | 0 |

- De vier andere stappen zijn twee ingediende commissieadviezen en twee publicaties in het Publicatieblad. De publicatiedatum haalt LexScope al uit de handeling zelf.
- Cellar kent bovendien stappen van de Raad, zoals werkgroepen en Coreper. Bij `2025/0847/COD` meldt Cellar het voorlopig akkoord van 21 december; de open data van het Parlement stopt bij 9 december.
- Alleen de datums zijn vergeleken. Of elke stap ook inhoudelijk gelijk is, is niet per stuk nagegaan.

## Geplande vergaderingen

- `meetings?year=2026` geeft 54 vergaderdagen. `meetings?year=2027` gaf op 25 december nog niets.
- `meetings/MTG-PL-2026-12-15/foreseen-activities` geeft 40 agendapunten, waarvan 19 stemmingen en 11 debatten. Daarvan noemen er 28 een procedurenummer. Twaalf van die procedures staan in LexScope.
- De koppeling loopt via het procedurenummer, dus niet via een titel.

**Niet vastgesteld:** hoeveel dagen vooraf een agenda verschijnt en hoe vaak die nog verandert. Verschijnt hij pas kort van tevoren, dan heeft een bezoeker er weinig aan.

## Gebruik

- `robots.txt` staat toegang toe en vraagt twee seconden tussen aanvragen.
- De ontwikkelaarspagina laadt haar tekst met JavaScript en was hier niet te lezen. Volgens een zoekresultaat over die pagina geldt CC BY 4.0 en een grens van 500 aanvragen per vijf minuten. Controleer dit op de pagina zelf vóór een koppeling.
- Antwoorden bevatten verwijzingen naar personen, zoals rapporteurs. Die heeft LexScope niet nodig.
- Een onbekend nummer geeft code 404; een lege lijst geeft code 204 zonder inhoud.

## Advies

1. Neem de procedurestappen van het Parlement niet over. Dat kost een aanvraag per procedure en levert vrijwel niets op.
2. Meet in januari 2027 hoe lang van tevoren de agenda verschijnt. De eerstvolgende vergaderingen zijn daarvoor geschikt.
3. Blijkt dat minstens een week te zijn, voeg dan alleen geplande stemmingen en debatten toe als verwachte gebeurtenis, met een link naar de agenda. Dat vraagt enkele aanvragen per dag.
