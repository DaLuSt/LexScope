# Gedelegeerde en uitvoeringshandelingen van de EU

Onderzoek voor issue [#4](https://github.com/DaLuSt/LexScope/issues/4), uitgevoerd op 25 december 2026. De aantallen komen uit Cellar en zijn momentopnames. De gevolgen zijn gemeten met een proefversie buiten deze repository, op de dataset van die dag (1.312 dossiers). Er is niets gebouwd.

**Stand op 31 december 2026:** de eigenaar koos voor een aparte lijst met alleen de regels die nog ingaan. Die is gebouwd; zie [Besluit van 31 december 2026](#besluit-van-31-december-2026).

## Conclusie

**Neem ze niet op als dossiers.** Dan gaan drie pagina's over hun grens en verdubbelen "Nieuw" en "Recent vastgesteld" op het dashboard. Wil je ze tonen, maak dan een aparte lijst, los van de dossiers, zoals bij de voorhangzaken. De gegevens zijn daar goed genoeg voor. Niet bouwen is ook verdedigbaar: het gaat vooral om technische besluiten, zoals vergunningen voor diervoeder en antidumpingheffingen, en LexScope voegt er weinig aan toe. Geef dit dus een lage prioriteit.

## Aantallen

Sinds 24 december 2024 zijn er **2.020** in het Publicatieblad verschenen. Het issue noemde ongeveer 3.000.

| Soort | Code in Cellar | Aantal |
|---|---|---|
| Uitvoeringsverordening | `REG_IMPL` | 1.661 |
| Gedelegeerde verordening | `REG_DEL` | 339 |
| Gedelegeerde richtlijn | `DIR_DEL` | 15 |
| Uitvoeringsrichtlijn | `DIR_IMPL` | 5 |
| *Ter vergelijking: nu in LexScope* | `REG`, `DIR` | 377 |

- **De soort is betrouwbaar.** `work_has_resource-type` heeft bij elke handeling precies één waarde. Bij alle 2.020 past die bij het begin van de Nederlandse titel. In de hele groep van 2.397 is één fout gevonden: `32025R1434` heet uitvoeringsverordening, maar heeft de code `REG`. Die staat nu dus als gewone verordening in LexScope.
- **De ELI is minder geschikt.** Bij 3 uitvoeringsverordeningen staat daarin `reg` en bij 2 ontbreekt de soort.
- **Rectificaties** zijn goed te scheiden. Alle 1.824 hebben de extra code `CORRIGENDUM` én een CELEX-nummer met `R(..)`. Bij de andere handelingen komt geen van beide voor.

## Basishandeling

**Bij alle 2.020 noemt Cellar de basishandeling met een CELEX-nummer**, in `resource_legal_based_on_resource_legal`. Meestal is het er één; bij 76 zijn het er twee tot vier. Samen gaat het om 300 verschillende regelingen.

- **Steekproef:** van 16 relaties is de tekst van de handeling gelezen. Alle 16 staan in de aanhef ("Gezien Verordening …"). Acht daarvan zijn gekozen omdat het nummer niet in de titel staat. Een kleine foutkans is hiermee niet uitgesloten.
- **Weinig eigen dossiers:** maar 11 van de 300 basishandelingen hebben een dossier, samen goed voor 25 handelingen. De rest is ouder dan de begindatum. Tel je de pagina's per regeling mee, dan zijn het 386 handelingen (19%).

## Gevolgen als alles een dossier wordt

De proefversie gebruikt echte titels en de gewone verwerking, inclusief de relaties met de basishandeling en met gewijzigde handelingen.

| | Nu | Met alle handelingen | Grens |
|---|---|---|---|
| Dossiers | 1.312 | 3.332 | |
| Vragen aan Cellar per run | 304 | 968 | |
| Minimale duur daarvan | 76 s | 242 s | |
| Dataset, uitgepakt | 15,8 MB | 26,0 MB | |
| Dataset in Git, één versie | 1,6 MB | 2,4 MB | |
| Bouwtijd van de website | 2,3 s | 4,5 s | |
| Pagina's | 1.672 | 3.942 | |
| Website, uitgepakt | 22,5 MB | 47,8 MB | |
| `zoekindex.json` | 152 kB | 338 kB | |
| `tijdlijn.json` | 18 kB | 40 kB | |
| `export/dossiers.json` | 485 kB | 983 kB | |
| `export/dossiers.csv` | 147 kB | 344 kB | |
| **Pagina Dossiers** | 163 kB | **350 kB** | 250 kB |
| **Pagina Tijdlijn** | 180 kB | **388 kB** | 280 kB |
| **Alle dossiers** | 56 kB | **121 kB** | 90 kB |

Bestanden en pagina's zijn gecomprimeerd, zoals een bezoeker ze ophaalt. De vragen zijn geteld met de echte koppeling en bewaarde antwoorden. De minimale duur volgt uit de pauze van 0,25 seconde per vraag. De eerste run stelt 1.008 vragen.

| Onderdeel | Gevolg zonder extra maatregelen |
|---|---|
| Dashboard | "Nieuw" 84 → 176, "Recent vastgesteld" 80 → 188, "Binnenkort van kracht" 120 → 164, "Met omzettingstermijn" 35 → 41. "Actief" en "In het parlement" blijven gelijk |
| Lijsten op het dashboard | 8 van de 10 recente en 6 van de 10 komende gebeurtenissen gaan over deze handelingen |
| Nieuw | 84 → 176 nieuwe dossiers; 10,5 → 15,3 kB |
| RSS | 696 → 1.017 berichten; 60 → 94 kB |
| Tijdlijn | 3.641 → 8.383 gebeurtenissen |
| Controle op afwijkingen | De eerste run wordt geweigerd: 2.020 records erbij, de grens is 15% van 670. Een mens moet die accepteren. Daarna worden de grenzen over het geheel ruimer: 333 in plaats van 131 dossiers mogen tegelijk van fase veranderen. Een fout bij gewone wetten valt dan minder snel op |

Een schakelaar die standaard uit staat, lost dit niet op. De browser haalt de zoekindex dan nog steeds helemaal op.

## Keuzes

| Keuze | Oordeel |
|---|---|
| **A. Volledige dossiers** | Niet doen. Drie grenzen worden overschreden en op veel plekken is een uitzondering nodig. Er staat ook weinig op zo'n pagina: 1.445 van de 2.020 hebben hoogstens drie gebeurtenissen (vastgesteld, gepubliceerd, in werking) |
| **B. Aparte lijst** | **Beste keuze als je dit wilt.** Een vaste pagina per jaar met titel, soort, datums, basishandeling en een link naar EUR-Lex, bereikbaar via een link bij Dossiers. Gemeten: 45 kB per jaar, met titels tot 180 tekens. Dat vraagt een eigen grens in `config.toml`, zoals bij Voorhang; de grens voor overige pagina's is 20 kB. Dossiers, zoekindex, cijfers, RSS en export veranderen niet |
| **C. Alleen bij de basishandeling** | Niet als enige. Alleen 386 van de 2.020 handelingen krijgen een plek, en een lezer ziet niet dat de rest ontbreekt. Kan later naast B |

**Zo zou B werken:** een eigen bestand met een eigen toestand en eigen controles, net als `voorhang.json`. Een fout daarin raakt de dossiers dan niet, en de lijst telt niet mee in de grenzen. Eén ronde kost 10 vragen: 1 voor de lijst, 1 voor de basishandelingen, 4 voor titels en 4 voor ingangsdatums. Met de gebruikelijke acht herhalingen zijn dat er 80 per run, bijna allemaal te vermijden voor titels die al bekend zijn.

Herhalen blijft nodig. Van drie keer dezelfde vraag gaf er één het volledige antwoord; de andere twee misten er 41 en 44 van de 6.045 rijen. In één ronde ontbraken ook bij 18 recente handelingen de kenmerken.

**Afwijking van het issue:** dat vraagt om een eigen type in de filters. Bij B is het een aparte pagina, zodat bezoekers die dit niet zoeken er niets van merken.

## Besluit van 31 december 2026

De lijst toont alleen handelingen waarvan een datum nog komt, omdat LexScope over komende wetgeving gaat. Gemeten op die dag:

- **Aantal:** Cellar noemt 147 handelingen met een komende ingangs- of toepassingsdatum. Drie daarvan vervallen al eerder (32024R1363, 32025R0214 en 32025R1951), dus de lijst telt er 144. Het zijn allemaal verordeningen; de laatste datum valt in 2032.
- **Verloop:** veel datums vallen op 1 januari. Op 2 januari 2027 blijven er zonder nieuwe handelingen 103 over.
- **Volledig:** alle 144 hebben een Nederlandse en een Engelse titel en een basishandeling. Bij zes ontbreekt de publicatiedatum.
- **Deels:** 78 van de 179 datums gelden voor een deel van de handeling. De website zegt dat erbij.
- **Datums:** bij veertien handelingen vergeleken met de tekst in het Publicatieblad. Bij dertien klopten ze. Bij 32023R2117 staan drie datums niet in de oorspronkelijke tekst; die is later gewijzigd door 32025R0663 en 32026R2703. Of de datums daaruit komen, is niet nagegaan.
- **Vragen:** 60 tot 80 per run, in 16 tot 20 seconden.

Van de ruim 2.000 handelingen in twee jaar staan er dus maar weinig in de lijst: de meeste gaan binnen enkele weken in.

## Niet gemeten

- Hoelang een echte run duurt met 968 vragen, en of Cellar dat elke dag goed verwerkt.
- De laadtijd in een browser of op een telefoon. Alleen de omvang is gemeten.
- Hoe vaak Cellar de soort of de basishandeling later nog aanpast.
- Besluiten van de EU en handelingen van vóór 24 december 2024.
- Of bezoekers hier behoefte aan hebben.

## Vraag en aantallen per maand

Er zijn 51 aanvragen gedaan, waarvan 16 voor teksten, één voor één en met een pauze van 4 seconden. Deze vraag geeft alle handelingen, ook rectificaties. Ze is drie keer gesteld en de antwoorden zijn samengevoegd. Gewone handelingen hebben een CELEX-nummer van de vorm `^3[0-9]{4}[RL][0-9]{4}$`.

```sparql
SELECT DISTINCT ?celex ?type ?pub ?day WHERE {
  ?w cdm:official-journal-act_date_publication ?pub ;
     cdm:resource_legal_id_celex ?celex ;
     cdm:work_has_resource-type ?type .
  OPTIONAL { ?w cdm:work_date_document ?day }
  FILTER(?pub >= "2024-12-24"^^xsd:date)
  FILTER(regex(?celex, '^3[0-9]{4}[RL]'))
}
```

| Maand | `REG_IMPL` | `REG_DEL` | `DIR_DEL` | `DIR_IMPL` | Samen |
|---|---|---|---|---|---|
| 2024-12 (vanaf de 24e) | 6 | 3 | 0 | 0 | 9 |
| 2025-01 | 74 | 10 | 1 | 1 | 86 |
| 2025-02 | 73 | 21 | 1 | 0 | 95 |
| 2025-03 | 54 | 21 | 0 | 0 | 75 |
| 2025-04 | 48 | 4 | 1 | 0 | 53 |
| 2025-05 | 66 | 9 | 0 | 0 | 75 |
| 2025-06 | 68 | 17 | 1 | 1 | 87 |
| 2025-07 | 116 | 21 | 0 | 0 | 137 |
| 2025-08 | 28 | 10 | 0 | 0 | 38 |
| 2025-09 | 65 | 7 | 0 | 0 | 72 |
| 2025-10 | 73 | 21 | 1 | 0 | 95 |
| 2025-11 | 83 | 14 | 3 | 0 | 100 |
| 2025-12 | 80 | 19 | 1 | 1 | 101 |
| 2026-01 | 66 | 11 | 0 | 0 | 77 |
| 2026-02 | 73 | 14 | 1 | 0 | 88 |
| 2026-03 | 82 | 12 | 0 | 0 | 94 |
| 2026-04 | 59 | 20 | 1 | 0 | 80 |
| 2026-05 | 52 | 3 | 0 | 0 | 55 |
| 2026-06 | 68 | 16 | 1 | 0 | 85 |
| 2026-07 | 98 | 16 | 0 | 0 | 114 |
| 2026-08 | 25 | 19 | 0 | 0 | 44 |
| 2026-09 | 81 | 13 | 0 | 0 | 94 |
| 2026-10 | 76 | 14 | 1 | 1 | 92 |
| 2026-11 | 59 | 18 | 1 | 0 | 78 |
| 2026-12 (tot en met de 25e) | 88 | 6 | 1 | 1 | 96 |
| **Totaal** | 1.661 | 339 | 15 | 5 | 2.020 |
