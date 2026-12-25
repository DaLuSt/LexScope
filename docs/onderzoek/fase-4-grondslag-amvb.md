# Wettelijke grondslag van AMvB's

Onderzoek voor issue [#15](https://github.com/DaLuSt/LexScope/issues/15), uitgevoerd op 25 december 2026. De aantallen gaan over de dataset van die dag (280 AMvB's, waarvan 5 rijks-AMvB's) en zijn momentopnames. De vorm die is gebouwd, staat in [docs/contracten.md](../contracten.md#44-grondslag-relations).

## Conclusie

**Bouwen, maar alleen uit het BWB.** Het BWB noemt de grondslag met een BWB-nummer, in bestanden die LexScope al leest. Vrije tekst is niet nodig.

| | BWB (`grondslagen`) | Vrije tekst (`dcterms:source`) |
|---|---|---|
| Vorm | BWB-nummer en juriconnect-verwijzing (`jci`) | Tekst, zonder nummer of link |
| Beschikbaar | 85 van de 280 AMvB's | 197 van de 280 AMvB's |
| Fout, bij 50 AMvB's | 0 van 107 relaties | 0 van 91 |
| Gemist, bij dezelfde 50 | 2 wetten | 18 wetten |
| Extra aanvragen per run | Geen | Ongeveer 3, voor een lijst met wetten |

**Vergeleken met de besluittekst.** Die vergelijking kon eerst niet, omdat `repository.overheid.nl` een storing had. Ze is later dezelfde dag gedaan, voor dezelfde 50 AMvB's. Er zat geen foute regeling bij; zie [Uitkomst voor de besluittekst](#uitkomst-voor-de-besluittekst). Daarna is de relatie gebouwd.

## Vraag 1: welke velden zijn er

**`dcterms:source`** staat al in `ruw/officiele-publicaties.json` als `legal_basis`. Het is gevuld bij 197 van de 280 AMvB's. Bij geen enkele staat er een BWB-nummer, `jci`-verwijzing of link in. De vorm verschilt:

| Vorm | Voorbeeld |
|---|---|
| Hele zin (85 keer) | "Gelet op artikel 107b van de Kadasterwet;" |
| Alleen de artikelen | "artikel 13, eerste lid, van de Financiële-verhoudingswet" |
| Zonder artikel, met een los nummer | "Wet bescherming tegen discriminatie op de BES ID 26213" |
| Met tekst die er niet bij hoort | "…; De Afdeling advisering van de Raad van State gehoord (advies van …" |
| Met een EU-verordening of een resolutie | "Verordening (EU) 2023/1230 van het Europees Parlement en de Raad …" |

**Het BWB** heeft in het WTI-bestand van een regeling een eigen onderdeel `grondslagen`. LexScope haalt dat bestand al op, maar leest dit onderdeel nog niet:

```xml
<grondslag bwb-id="BWBR0001876" geldig-van="2026-07-01" …>
  <extref label="Schepenwet" doc="jci1.3:c:BWBR0001876&amp;artikel=3" …>Artikelen 3, tweede en derde lid</extref>, … Schepenwet
</grondslag>
```

## Vraag 2: is er een gestructureerde verwijzing

| Plek | Gestructureerd |
|---|---|
| WTI-bestand van een regeling die de AMvB invoert | **Ja**: BWB-nummer, artikel en naam |
| WTI-bestand van een regeling die de AMvB alleen wijzigt | Ja, maar over die regeling, niet over het wijzigingsbesluit |
| XML van het Staatsblad | Nee. De alinea is wel gemarkeerd (`bevat="grondslag"`), maar bevat alleen tekst. Bekeken bij vijf besluiten die eerder waren opgehaald |
| `dcterms:source` | Nee |

- **Bereik.** 85 van de 280 AMvB's voeren zelf een regeling in (samen 86 regelingen). Daar horen ook wijzigingsbesluiten bij: het BWB geeft een deel daarvan een eigen nummer. De andere 195 krijgen op deze manier geen grondslag.
- **Gebruik de grondslag van een gewijzigde regeling niet.** Bij vijf willekeurige wijzigingsbesluiten zonder eigen regeling noemde de gewijzigde regeling telkens de juiste wet, maar bij één ook een andere: het Besluit advisering beschut werk rust ook op de Wet SUWI, terwijl `stb-2026-210` alleen de Participatiewet noemt. Dat zou een foute relatie geven.
- **Gebruik de oudste versie.** Een grondslag heeft een geldigheidsperiode. Bij `stb-2025-439` vervalt er op 1 januari 2026 één. De eerste versie hoort bij de publicatie zelf; latere kunnen uit een andere publicatie komen. Kijk daarvoor naar `zichtbaar-van`: `geldig-van` ligt bij terugwerkende kracht eerder, zoals bij `stb-2026-338`. Bij alle 63 gelezen regelingen is de eerste `zichtbaar-van` de dag waarop de publicatie de regeling invoerde. Bij `stb-2025-255` wijzigde een ministeriële regeling die op dezelfde dag. Dan is niet zeker van welke van de twee de grondslag is, en hoort er geen relatie te komen.

## Vraag 3: hoe vaak klopt het

### Trekking

Van de 85 AMvB's met een eigen regeling hebben er 64 een gevuld `dcterms:source`. Daaruit zijn er 50 getrokken met Python: `random.Random(20261225).sample(sorted(ids), 50)`. De namen van de wetten zijn automatisch vergeleken en daarna gelezen.

De trekking zegt dus niets over de 195 AMvB's zonder eigen regeling. Bij de 21 zonder `dcterms:source` is de juistheid niet gemeten. Van 12 daarvan is het WTI-bestand gelezen: alle 12 hadden een grondslag met BWB-nummer. Eén ervan, `stb-2026-258`, is met de besluittekst vergeleken en klopt.

### Uitkomst voor het BWB

| Oordeel | Aantal | Toelichting |
|---|---|---|
| Naam is gelijk | 102 relaties | |
| Onzeker op naam | 5 relaties | Andere schrijfwijze, zie hieronder |
| Fout | 0 relaties | Geen wet die het veld niet noemt |
| Gemist | 2 wetten | Het BWB noemt de wet wel, maar zonder nummer: `stb-2026-190` en `stb-2026-222` |

- **Onzeker op naam.** "Boek 8 van het Burgerlijk Wetboek" is "Burgerlijk Wetboek Boek 8" (en zo ook Boek 1), "Archiefwet" is "Archiefwet 1995", in de naam van `BWBR0049813` ontbreekt het woord "voor", en van een Rijkswet is de naam ingekort. Gelezen wijzen ze alle vijf naar dezelfde wet, maar dat is een oordeel en geen gelijkheid. Ze tellen daarom niet mee als bevestigd.
- **Alleen Nederlandse regelingen.** Drie besluiten noemen ook EU-verordeningen of resoluties. Die staan niet in dit onderdeel van het BWB.
- **Onzekerheid.** Nul fouten bij 50 besluiten sluit een fout bij ongeveer één op de zeventien niet uit.
- **Artikelnummers.** Die waren bij 119 van de 132 gelezen vermeldingen letterlijk gelijk. De andere 13 zijn niet beoordeeld.

### Uitkomst voor de besluittekst

De alinea "Gelet op …" uit de XML van alle 50 besluiten, vergeleken met de namen die het BWB geeft:

| Oordeel | Aantal | Toelichting |
|---|---|---|
| Naam staat letterlijk in de alinea | 102 relaties | |
| Andere schrijfwijze, na lezen dezelfde regeling | 5 relaties | Dezelfde vijf als hierboven. De toelichting bij `stb-2025-309` noemt voluit "artikel 26, vierde lid, van de Archiefwet 1995" |
| Fout | 0 relaties | |
| Gemist | 2 wetten | Dezelfde twee als hierboven |

- **De nummers.** Een besluit noemt geen BWB-nummers. Daarom is bij elk nummer ook de citeertitel uit het eigen WTI-bestand van die regeling vergeleken met de naam. Bij 89 van de 107 relaties was die titel er, en steeds gelijk. Bij de andere 18 is het nummer niet apart nagekeken.
- **Geen onafhankelijke trekking.** Het zijn dezelfde 50 besluiten, alle met `dcterms:source`. De andere 35 AMvB's met een eigen regeling zijn niet op deze manier vergeleken.

### Uitkomst voor vrije tekst

Vergeleken met de 2.539 wetten die het BWB op 25 december 2026 als geldig geeft. Een treffer telt alleen als de volledige titel er letterlijk staat, na "van de" of "van het" en vóór een leesteken, "en" of het einde.

- Bij dezelfde 50 besluiten: 91 goed, 0 fout, 18 gemist. Bij 36 van de 50 zijn alle wetten gevonden; bij het BWB is dat 48 van de 50.
- Gemist worden vooral rijkswetten en wetten voor de BES (die vallen buiten het gebruikte filter op soort `wet`), de boeken van het Burgerlijk Wetboek en namen of zinnen die net anders zijn geschreven.
- Van de 133 AMvB's met tekst maar zonder eigen regeling geven er 116 minstens één treffer, samen 194. Die zijn alleen op zinsbouw nagekeken, niet tegen een tweede bron.
- De lijst zegt niet of een titel officieel of redactioneel is, en bevat geen ingetrokken of toekomstige wetten, zoals de Archiefwet 2026.
- Bij 62 AMvB's ontbreken zowel het veld als een eigen regeling. Daarvoor zou de XML van elk besluit nodig zijn.

## Vraag 4: kosten en vorm

- **Aanvragen:** geen extra. Het onderdeel staat in de WTI-bestanden die elke run al worden gelezen.
- **Omvang:** 127 relaties bij 62 gelezen AMvB's, gemiddeld 2 en hoogstens 13. Voor alle 85 naar schatting 175 relaties, ongeveer 30 kB in de dossiers en minder in `ruw/bwb.json`.
- **Historie:** eenmalig evenveel nieuwe relaties, met een hogere `RULES_VERSION`.

Het bestaande model volstaat, met één nieuwe soort:

```json
{
  "kind": "grondslag",
  "target": "BWBR0004541",
  "source": "bwb",
  "url": "https://wetten.overheid.nl/BWBR0004541",
  "note": "Kadasterwet"
}
```

- **Richting.** Het dossier is de AMvB, `target` de wet waarop die rust. Net als bij `wijzigt` volgt de andere richting daaruit. Van de 91 gevonden wetten volgt LexScope er 5 zelf.
- **Naast `wijzigt` en `trekt-in`.** Dezelfde regeling kan bij één besluit twee relaties hebben; dat kwam 2 keer voor. De sleutel is soort en nummer, dus dat botst niet. De volgorde wordt: `genoemd-kamerstuk`, `grondslag`, `trekt-in`, `wijzigt`.
- **Naam.** `note` is het `label` dat het BWB bij de grondslag geeft. Bij 82 van de 91 wetten is dat gelijk aan de titel in het BWB; de andere 9 vielen buiten de lijst. Of een naam redactioneel is, staat er niet bij. Is de titel met status al bekend in `titles` (74 van de 91 regelingen worden al bewaard), gebruik dan die.
- **Geen nummer, geen relatie.** Zoek de wet dan niet op naam op.
- **Artikel.** Het BWB geeft ook het artikel. Laat dat eerst weg: niet alle artikelnummers zijn beoordeeld.

## Advies

**Bouwen**, met deze grenzen:

1. Alleen `grondslagen` met een BWB-nummer, uit het WTI-bestand van een regeling die de AMvB zelf invoert, en alleen de oudste versie.
2. Eerst de besluittekst van de 50 AMvB's hieronder vergelijken. Dat is gedaan, zonder foute regeling.
3. Vermeld op de website dat een ontbrekende grondslag niet betekent dat er geen is. Bij zeven van de tien AMvB's zal ze ontbreken.

**Niet bouwen:** vrije tekst. Die geeft meer bereik, maar is alleen gemeten bij besluiten waar het BWB de grondslag al geeft. Voor de andere 195 is er geen tweede bron om hem mee te bevestigen.

## Niet onderzocht

- De besluittekst van AMvB's buiten de 50 hieronder, op enkele na.
- 9 AMvB's met een eigen regeling maar zonder `dcterms:source`; het WTI-bestand daarvan is niet gelezen. Van de 64 met `dcterms:source` zijn er 14 niet getrokken.
- Of het BWB de grondslag altijd meteen invult bij een nieuwe publicatie.
- Wetten en ministeriële regelingen; dit gaat alleen over AMvB's.

## Gevallen

"Gelijk" betekent: alle Nederlandse regelingen in `dcterms:source` staan met dezelfde naam in het BWB, en andersom.

| Publicatie | Regeling | Grondslag volgens het BWB | Vergeleken met `dcterms:source` |
|---|---|---|---|
| stb-2024-444 | BWBR0050659 | Burgerlijk Wetboek Boek 1; Wetboek van Burgerlijke Rechtsvordering | 1 andere schrijfwijze |
| stb-2025-104 | BWBR0050976 | Wegenverkeerswet 1994 | Gelijk |
| stb-2025-131 | BWBR0051040 | Arbeidsomstandighedenwet; Arbeidstijdenwet; en 11 andere | 1 andere schrijfwijze |
| stb-2025-158 | BWBR0051117 | Omgevingswet | Gelijk |
| stb-2025-187 | BWBR0051236 | Wet op het financieel toezicht | Gelijk |
| stb-2025-19 | BWBR0050725 | Wet aanvullende bepalingen verwerking persoonsgegevens in de…; Wet afbreking zwangerschap; en 1 andere | Gelijk |
| stb-2025-216 | BWBR0051455 | Uitvoeringswet verordening terroristische online-inhoud; Wet politiegegevens | Gelijk |
| stb-2025-29 | BWBR0050747 | Wetboek van Strafvordering | Gelijk |
| stb-2025-309 | BWBR0051671 | Archiefwet 1995; Wegenverkeerswet 1994; Wet aansprakelijkheidsverzekering motorrijtuigen | 1 andere schrijfwijze |
| stb-2025-311 | BWBR0051670 | Wet luchtvaart | Gelijk |
| stb-2025-317 | BWBR0051701 | Uitvoeringswet EU-verordeningen grenzen en veiligheid; Vreemdelingenwet 2000; Wet politiegegevens | Gelijk; ook EU-verordeningen |
| stb-2025-340 | BWBR0051735 | Wet op het financieel toezicht | Gelijk |
| stb-2025-347 | BWBR0051745 | Energiewet; Metrologiewet; Omgevingswet | Gelijk |
| stb-2025-357 | BWBR0051759 | Jeugdwet | Gelijk |
| stb-2025-373 | BWBR0051799 | Binnenvaartwet; Omgevingswet | Gelijk |
| stb-2025-403 | BWBR0051964 | Wet bescherming tegen discriminatie op de BES | Gelijk |
| stb-2025-404 | BWBR0051904 | Wet ongevallenverzekering BES; Wet ziekteverzekering BES | Gelijk |
| stb-2025-413 | BWBR0051940 | Wet administratiefrechtelijke handhaving verkeersvoorschriften; Wetboek van Strafvordering | Gelijk |
| stb-2025-415 | BWBR0051970 | Wet op de rechtsbijstand | Gelijk |
| stb-2025-430 | BWBR0051966 | Jeugdwet; Les- en cursusgeldwet; en 8 andere | Gelijk |
| stb-2025-439 | BWBR0052001 | Algemene Kinderbijslagwet; Besluit financieel toetsingskader pensioenfondsen; en 2 andere | Gelijk; eerste versie |
| stb-2025-5 | BWBR0050673 | Wet op het financieel toezicht | Gelijk |
| stb-2025-53 | BWBR0050835 | Wet op het financieel toezicht | Gelijk |
| stb-2025-6 | BWBR0050691 | Wet ambtenaren defensie | Gelijk |
| stb-2025-94 | BWBR0050941 | Wet bemanning zeeschepen | Gelijk |
| stb-2026-110 | BWBR0052628 | Wet toezicht accountantsorganisaties | Gelijk |
| stb-2026-123 | BWBR0052660 | Schepenwet | Gelijk |
| stb-2026-128 | BWBR0052697 | Uitvoeringswet EU-verordeningen grenzen en veiligheid; Vreemdelingenwet 2000; en 6 andere | Gelijk |
| stb-2026-130 | BWBR0052674 | Algemene douanewet | Gelijk |
| stb-2026-160 | BWBR0052747 | Omgevingswet; Wet gewasbeschermingsmiddelen en biociden | Gelijk |
| stb-2026-164 | BWBR0052756 | Drinkwaterwet; Invoeringswet Omgevingswet; en 2 andere | Gelijk |
| stb-2026-167 | BWBR0052752 | Omgevingswet | Gelijk |
| stb-2026-168 | BWBR0052763 | Wet milieubeheer; Wet vervoer gevaarlijke stoffen | Gelijk |
| stb-2026-190 | BWBR0052874 | – | Gemist: geen BWB-nummer |
| stb-2026-198 | BWBR0052864, BWBR0052866 | Wet op de expertisecentra; Wet op het primair onderwijs; Wet voortgezet onderwijs 2020 | Gelijk |
| stb-2026-21 | BWBR0052278 | Rijkswet tot wijziging artikelen 14 en 38 van het Statuut vo… | Andere schrijfwijze |
| stb-2026-211 | BWBR0052910 | Omgevingswet | Gelijk |
| stb-2026-222 | BWBR0052870 | – | Gemist: geen BWB-nummer; ook internationale bronnen |
| stb-2026-223 | BWBR0052889 | Wet financiële markten BES; Wet op het financieel toezicht; Wet toezicht trustkantoren 2018 | Gelijk |
| stb-2026-232 | BWBR0053040 | Uitvoeringswet datagovernanceverordening | Gelijk |
| stb-2026-251 | BWBR0053058 | Wet op het financieel toezicht | Gelijk |
| stb-2026-261 | BWBR0053112 | Arbeidsomstandighedenwet; Warenwet | Gelijk; ook een EU-verordening |
| stb-2026-333 | BWBR0053237 | Handelsregisterwet 2007; Implementatiewet registratie uiteindelijk belanghebbenden va…; en 1 andere | Gelijk |
| stb-2026-335 | BWBR0053246 | Luchtvaartwet; Wet luchtvaart | Gelijk |
| stb-2026-338 | BWBR0053253 | Kadasterwet | Gelijk |
| stb-2026-340 | BWBR0053249 | Financiële-verhoudingswet | Gelijk |
| stb-2026-398 | BWBR0053469 | Kaderwet SZW-subsidies; Wet structuur uitvoeringsorganisatie werk en inkomen | Gelijk |
| stb-2026-80 | BWBR0052544 | Wet op de orgaandonatie; Wet veiligheid en kwaliteit lichaamsmateriaal | Gelijk |
| stb-2026-93 | BWBR0052571 | Wet op de internationale bijstandsverlening bij de heffing van belastingen | Gelijk |
| stb-2026-95 | BWBR0052573 | Wet bestuursrechtelijke aanpak online kinderpornografisch materiaal | Andere schrijfwijze |
