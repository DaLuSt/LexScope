# Oudere dossiers

Vooronderzoek voor issue [#8](https://github.com/DaLuSt/LexScope/issues/8), uitgevoerd op 25 december 2026. Aantallen komen rechtstreeks uit de bronnen en zijn momentopnames. Er is niets ingeladen of gebouwd.

**Bijgewerkt op 26 december 2026:** de zoekindex is op inhoud gesplitst. De zoektekst staat in een eigen bestand, dat Dossiers pas ophaalt als iemand zoekt. De groottes hieronder zijn opnieuw gemeten. Later die dag is ook stap 1 van het voorstel gebouwd: oudere, afgeronde dossiers laden apart ([contract](../contracten.md#59-oudere-afgeronde-dossiers)). De tabellen hieronder zijn van daarvoor.

**Proef op 26 december 2026:** heel 2024 is ingeladen in een losse kopie van de gegevens, niet op de website. [De uitkomst](#proef-met-2024) staat onderaan.

## Conclusie

**Technisch kan het, maar niet door alleen de begindatum te vervroegen.** Er zijn drie dingen die eerst moeten:

1. **Splits de zoekindex en Alle dossiers per periode.** Er passen nog ongeveer 480 dossiers bij voordat Alle dossiers over de grens gaat. Eén extra jaar is waarschijnlijk al te veel.
2. **Haal afgesloten jaren niet elke dag opnieuw op.** Anders duurt de dagelijkse run per extra jaar ruim twee minuten langer.
3. **Selecteer oudere EU-wetten op een andere datum.** Het veld dat LexScope nu gebruikt, is pas gevuld vanaf oktober 2023. Met een eerdere begindatum zouden oudere EU-wetten **zonder foutmelding ontbreken**.

**Advies:** wacht tot de dagelijkse gegevens enkele weken stabiel zijn. Begin dan met 2024 en ga jaar voor jaar terug tot en met 2018. Verder terug zijn EU-voorstellen niet meer betrouwbaar aan hun procedure te koppelen.

## Hoeveel het er zijn

| Jaar | Wetsvoorstellen | Begrotingszaken | Wetten in het Staatsblad | AMvB's | EU-voorstellen | EU-handelingen |
|---|---|---|---|---|---|---|
| 2018 | 132 | 95 | 213 | 151 | 170 | 260 |
| 2019 | 138 | 89 | 207 | 166 | 40 | 259 |
| 2020 | 188 | 141 | 241 | 168 | 115 | 185 |
| 2021 | 145 | 154 | 287 | 193 | 128 | 228 |
| 2022 | 124 | 137 | 274 | 146 | 133 | 231 |
| 2023 | 113 | 122 | 240 | 151 | 145 | 222 |
| 2024 | 96 | 124 | 195 | 146 | 46 | 300 |
| *2025* | *109* | *135* | *235* | *125* | *144* | *186* |

- Voorstellen en zaken tellen op de datum van indiening, het Staatsblad op publicatie en EU-handelingen op de datum van het document. Rijkswetten en rijks-AMvB's zijn meegeteld.
- **Tel de kolommen niet bij elkaar op.** Een voorstel en de wet die eruit volgt, zijn samen één dossier. Ter vergelijking: 2025 telt nu 716 dossiers.
- Van 2024 staan er al 129 dossiers in LexScope en van 2023 al 61, omdat ze na de begindatum nog liepen. Een volledig 2024 betekent naar schatting 500 tot 700 dossiers extra.
- Weinig EU-voorstellen in 2019 en 2024 is geen gat in de gegevens: toen waren er Europese verkiezingen en trad een nieuwe Commissie aan.

## Zijn oudere gegevens volledig genoeg?

**Nederland: ja, tot ver terug.** Per jaar is een steekproef genomen van alles uit maart tot en met mei.

| Steekproef | 2010 | 2014 | 2018 | 2022 | 2025 |
|---|---|---|---|---|---|
| Voorstellen met dossiernummer, stukken en besluiten | 28 van 28 | 36 van 36 | 24 van 24 | 27 van 27 | 25 van 25 |
| Wetten met een Kamerstuknummer | **0 van 60** | 30 van 30 | 47 van 47 | 33 van 35 | 57 van 57 |

In 2010 noemt het Staatsblad het Kamerstuknummer dus nog niet als gegeven. Vanaf welk jaar dat wel zo is, is niet nagegaan; in 2014 is het er.

**Europa: vanaf 2018.** EU-voorstellen zijn gekoppeld aan hun procedure:

| | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 |
|---|---|---|---|---|---|---|---|---|---|
| Voorstellen | 141 | 100 | 170 | 40 | 115 | 128 | 133 | 145 | 46 |
| Met procedurenummer | 7 | 6 | 140 | 40 | 115 | 128 | 133 | 145 | 46 |

Zonder procedure zijn er geen stappen, en is een voorstel niet betrouwbaar aan de vastgestelde wet te koppelen. In 2018 geldt dat nog voor 30 van de 170.

**EU-handelingen missen de datum waarop LexScope nu selecteert.** `official-journal-act_date_publication` is er voor het eerst in oktober 2023. Voor 2018 tot en met september 2023 is dus een andere selectie nodig. Die is er: de dag van het Publicatieblad zelf (`resource_legal_published_in_official-journal`, dan `publication_general_date_publication`).

Verder zijn deze gegevens er wel. Van de 259 handelingen uit 2019:

| Gegeven | Aantal |
|---|---|
| Nederlandse titel | 259 |
| Datum van inwerkingtreding | 259 |
| Dag van het Publicatieblad, via het andere veld | 259 |
| Verwijzing naar het voorstel dat is vastgesteld | 146 |

De andere 113 verwijzen niet naar een voorstel. Of er toch een Commissievoorstel bij hoort, is niet nagegaan.

**Niet onderzocht:** de volledigheid van het Basiswettenbestand voor oudere publicaties, en of brieven en Handelingen van de Eerste Kamer uit die jaren op dezelfde manier te lezen zijn.

## Gevolgen voor de website

Gemeten op de dataset van 25 december, met 1.648 dossiers. Groottes zijn gecomprimeerd, zoals een bezoeker ze ophaalt.

| | Nu | Grens | Ruimte voor extra dossiers |
|---|---|---|---|
| Dossiers, bij het openen | 88 kB | 120 kB | Ongeveer 800 |
| Dossiers, met zoeken | 180 kB | 250 kB | Ongeveer 700 |
| Alle dossiers | 71 kB | 90 kB | Ongeveer 480 |
| Website, uitgepakt | 56 MB | 1 GB bij [GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits) | Geen probleem |

Van de twee talen telt de grootste. Een eerdere versie noemde voor Alle dossiers 550, maar keek alleen naar de Nederlandse pagina. Dit is een schatting die ervan uitgaat dat een ouder dossier gemiddeld even groot is. De grenzen blijven staan; ze bewaken de laadtijd op een telefoon.

## Gevolgen voor de dagelijkse run

De volledige run van 25 december (21:54 UTC) duurde bijna vijf minuten:

| Bron | Duur |
|---|---|
| Basiswettenbestand | 283 s |
| Europese Unie | 133 s |
| Tweede Kamer | 20 s |
| Officiële publicaties | 6 s |

De bronnen worden tegelijk opgehaald, dus de langzaamste bepaalt de duur. Het Basiswettenbestand wordt per publicatie bevraagd, voor 974 publicaties in twee jaar. Een extra jaar kost dus naar schatting 140 seconden per dag, ook als er niets verandert.

## Voorstel

| Stap | Wat | Waarom |
|---|---|---|
| 1 | Zoekindex, zoektekst en Alle dossiers per periode. De pagina laadt standaard de laatste 24 maanden, en oudere jaren als iemand die kiest of daarin zoekt | Laadtijd blijft gelijk |
| 2 | Aparte handmatige workflow die één jaar inlaadt en controleert | Dagelijkse run blijft even lang |
| 3 | Afgesloten dossiers uit oude jaren alleen wekelijks of bij een wijziging ophalen | Zelfde reden, en minder druk op de bronnen |
| 4 | EU-selectie voor oudere jaren, met een controle op het aantal per jaar | Voorkomt een ongemerkt gat |
| 5 | Eerst 2024, daarna jaar voor jaar terug tot en met 2018 | Fouten blijven klein |

| Criterium uit het issue | Stand |
|---|---|
| Startjaar is instelbaar | Bestaat al: `since` in `config.toml`. Vóór oktober 2023 is hij pas bruikbaar na stap 4 |
| Dagelijkse looptijd neemt niet merkbaar toe | Haalbaar met stap 2 en 3 |
| Laadtijd blijft binnen de grens | Haalbaar met stap 1 |

Oude dossiers mogen niet als "nieuw" op het dashboard, in de feeds of in de wijzigingen verschijnen. Dat vraagt bij stap 2 een eigen test. De grote stijging in het aantal dossiers wordt terecht tegengehouden door de controle op afwijkingen; een mens moet die per jaar goedkeuren.

**Stand op 31 december 2026:** stap 1 is klaar. Van stap 3 is het Basiswettenbestand klaar; dat bepaalt de duur van de run. Nagespeeld met de proef hieronder kost heel 2024 daar per dag ongeveer 170 extra aanvragen, in plaats van ruim 660. De EU-bron vraagt nog alles elke dag op, naast het Basiswettenbestand. Meet bij het inladen van 2024 of die dan de langzaamste wordt.

## Proef met 2024

Uitgevoerd op 26 december 2026 met `since = 2024-01-01`, alle vier de bronnen en alle controles.

| | Zonder 2024 | Met 2024 |
|---|---|---|
| Dossiers | 1.648 | 2.293 |
| Duur van de run | Bijna 5 minuten | 6,5 minuut |
| Alle dossiers (grens 90 kB) | 71 kB | **96 kB** |
| Mijn overzicht (grens 140 kB) | 105 kB | **141 kB** |
| Tijdlijn (grens 140 kB) | 103 kB | 140 kB |
| Dossiers, bij het openen (grens 120 kB) | 88 kB | 116 kB |
| Dossiers, met zoeken (grens 250 kB) | 180 kB | 241 kB |

- **Geen adres gaat verloren.** 96 vastgestelde EU-handelingen gaan over in het dossier van hun procedure. Alle 96 oude adressen verwijzen door.
- **"Nieuw" en "vastgesteld" op het dashboard blijven gelijk**, omdat die naar de officiële datum kijken. Er komen wel 14 omzettingstermijnen bij die nu nog voor ons liggen, en 5 dossiers onder "binnenkort".
- **De feeds** krijgen acht recente datums van oudere EU-wetgeving erbij, zoals een omzettingstermijn die in december 2026 afliep. Dat is actueel nieuws over een ouder dossier.
- **De proef vond een fout die er al was:** twee dossiers hadden een verkeerde status, omdat hun wet vóór de begindatum verscheen. Dat is apart hersteld. Het herstel werkt alleen als het Staatsblad het dossiernummer noemt. Controleer daarom bij elke nieuwe begindatum of er geen voorstel ten onrechte als lopend staat.

Zonder splitsing per periode kan 2024 dus niet online: twee soorten pagina's gaan over hun grens, en op de andere is geen ruimte meer over.
