# Wijzigingsrelaties tussen regelingen

Onderzoek voor issue [#14](https://github.com/DaLuSt/LexScope/issues/14), uitgevoerd op 25 december 2026. De aantallen gaan over de dataset van 24 december (732 Nederlandse en 580 Europese dossiers) en zijn momentopnames. Bij dit onderzoek is niets gebouwd.

## Conclusie

**Ja, dit kan betrouwbaar en bijna zonder extra aanvragen.** Begin met "wijzigt" en "trekt in" voor Nederland en alleen "wijzigt" voor de EU.

| | Nederland (BWB) | EU (Cellar) |
|---|---|---|
| Relaties "wijzigt" | 1.358 | 381 |
| Relaties "trekt in" | 83 | 63, waarvan een deel misleidend is |
| Dossiers met een relatie | 418 van de 470 met een Staatsbladnummer | 284 van de 377 met een vastgestelde handeling (alleen "wijzigt") |
| Per dossier | Helft hoogstens 2, meeste 55 | Meeste 9 |
| Extra aanvragen per run | Geen | Geen voor de relaties; ongeveer 24 voor titels |
| Koppeling | Staatsbladnummer naar BWB-nummer | CELEX-nummer naar CELEX-nummer |
| Fout in willekeurige steekproef | 0 van 10 | 0 van 10 |

Twintig relaties zonder fout is een kleine steekproef: een foutkans van ongeveer één op de zeven is daarmee nog niet uitgesloten. Voor de EU is er een sterkere controle, zie hieronder.

## Nederland

LexScope leest per regeling al het WTI-bestand van het BWB. Dat noemt bij elke wijziging de publicatie waaruit die voortkomt. De relatie zit dus al in `ruw/bwb.json`; alleen de titel van de gewijzigde regeling wordt nog niet bewaard.

- Er zijn 1.658 combinaties van publicatie en regeling. Bij 195 is de regeling door die publicatie zelf ingevoerd (`nieuwe-regeling`); dat is geen wijzigingsrelatie. Blijven over: 1.463, waarvan 1.441 bij een dossier.
- Gebruik de WTI-bestanden, niet de zoekvraag op Staatsbladnummer. Die zoekvraag geeft ook 1.255 combinaties waarvoor het WTI-bestand geen wijziging door die publicatie noemt.
- Bij 216 combinaties is een ingangsdatum nog onbekend, en bij 332 ligt er een in de toekomst. "Wijzigt" zegt dus niet dat de wijziging al geldt.
- **Titel.** Het WTI-bestand geeft een citeertitel met de status `officieel` of `redactioneel`. Van vier bekeken regelingen was die drie keer officieel. Hoe dat voor alle 904 regelingen ligt, is niet geteld. Een redactionele titel moet als zodanig te herkennen zijn.
- **Randgeval.** Een novelle kan een wet mee invoeren én wijzigen, zoals `stb-2026-155` bij de Wet versterking regie volkshuisvesting. De regel hierboven liet die relatie weg. Sinds regelversie 9 staat ze er wel, zie [Correctie](#correctie-op-25-december-2026).

## Europese Unie

Cellar kent per handeling onder meer deze relaties. Alle 377 handelingen zijn bevraagd.

| Relatie in Cellar | Aantal | Oordeel |
|---|---|---|
| `resource_legal_amends_resource_legal` | 381 | Bruikbaar |
| `resource_legal_repeals_resource_legal` | 63 | Nog niet gebruiken |
| `resource_legal_implicitly_repeals_resource_legal` | 130 | Niet gebruiken: bij 129 van de 130 staat het nummer niet in de titel, en de tekst is niet nagelezen |
| Vervangt, verlengt, vult aan, schort op, wijkt af | 11 samen | Te weinig om iets mee te doen |

- **Wijzigt.** Bij 380 van de 381 staat het nummer van de gewijzigde handeling in de officiële titel. De laatste (`32026R2648` wijzigt `32022R0123`) staat in artikel 184 van de tekst.
- **Ook rectificaties.** 14 van deze relaties komen van een handeling die (ook) een fout herstelt, soms in maar één taalversie. "Wijzigt" moet dus worden uitgelegd als "wijzigt of verbetert de tekst van".
- **Trekt in.** Bij 20 van de 63 staat het nummer niet in de titel. Van 15 daarvan is de tekst gelezen: 4 worden echt ingetrokken. De andere 11 zijn oude wijzigingen die alleen in een bijlage bij de ingetrokken handeling staan, zoals `32017R2094` bij `32025R1355`. Bovendien kan de intrekking pas later ingaan: Richtlijn 94/80/EG vervalt op 26 juni 2028.
- **Volledigheid.** Van de 274 handelingen met "wijziging van" in de titel hadden er 272 een relatie. `32025R1227` wijzigt douanerechten en noemt geen andere handeling. Bij `32026R2817` van 16 december ontbreekt de relatie met Verordening (EU) 2019/1753 in de bron.
- **Titel.** Alle 284 handelingen waarnaar wordt verwezen hebben een officiële Nederlandse titel, gemiddeld 261 tekens lang.
- **Herhalen blijft nodig.** Twee keer dezelfde vraag gaf verschillende antwoorden bij zes recente handelingen. Dat is het bekende verschil tussen de servers.
- De relaties van voorstellen zijn niet onderzocht. Van de 293 voorstellen hebben er 163 "wijziging van" in de titel.

## Steekproef

Per bron zijn tien relaties willekeurig getrokken (Nederland uit "wijzigt" en "trekt in", de EU uit "wijzigt" en "trekt in").

- **Nederland:** gelezen in de tekst van het Staatsblad. Alle tien kloppen.
- **EU:** gelezen in de officiële titel, niet in de artikelen. Alle tien kloppen.

| Publicatie | Regeling | In de tekst |
|---|---|---|
| stb-2025-151 | BWBR0006251 Wet op de beroepen in de individuele gezondheidszorg | Artikel IV |
| stb-2025-197 | BWBR0009709 Penitentiaire beginselenwet | Artikel I |
| stb-2025-373 | BWBR0041330 Besluit activiteiten leefomgeving | Artikel I |
| stb-2025-389 | BWBR0014195 Uitvoeringswet EU-richtlijn 1999/70/EG (redactionele titel) | Artikel IX |
| stb-2025-422 | BWBR0002471 Wet op de loonbelasting 1964 | Artikel II |
| stb-2025-431 | BWBR0002471 Wet op de loonbelasting 1964 | Artikel III |
| stb-2026-94 | BWBR0019388 Wet bijzondere maatregelen grootstedelijke problematiek | Artikel XXVI |
| stb-2026-258 | BWBR0013707 Besluit beheer autowrakken | Artikel 16 |
| stb-2026-376 | BWBR0011354 Invoeringswet Wet inkomstenbelasting 2001 | Artikel II |
| stb-2026-437 | BWBR0007178 Uitvoeringsbesluit belastingen op milieugrondslag | Artikel VI |
| 32025L2205 | 32006L0126 (trekt in) | Titel |
| 32025R0158 | 32005R0396 | Titel |
| 32025R1731 | 32006R1907 | Titel |
| 32025R1914 | 32021R1056 | Titel |
| 32025R2005 | 32021R0523 | Titel |
| 32026R0840 | 32005R0396 | Titel |
| 32026R1828 | 32023R0915 | Titel |
| 32026R2376 | 32022R1616 | Titel |
| 32026R2668 | 32011R1173 | Titel |
| 32026R2828 | 32014R0269 | Titel |

De Nederlandse trekking bevatte geen "trekt in". Daarom is er één apart getrokken: `stb-2025-347` trekt `BWBR0030517` (Besluit differentiatie tarieven transport elektriciteit) in, volgens artikel 6.27. Dat klopt, maar één geval is weinig.

## Voorstel voor de gegevens

Het bestaande model volstaat. De titel van de andere regeling past in `note`.

```json
{
  "kind": "wijzigt",
  "target": "BWBR0002471",
  "source": "bwb",
  "url": "https://wetten.overheid.nl/BWBR0002471",
  "note": "Wet op de loonbelasting 1964"
}
```

- **Soorten:** `wijzigt` en `trekt-in`. Voor de EU is `target` een CELEX-nummer en `source` `eu-cellar`.
- **Geen datum in de relatie.** Eén publicatie kan een regeling op meerdere data wijzigen (212 keer). De ingangsdatums staan al als gebeurtenis in het dossier.
- **Naar een ander dossier.** 20 Nederlandse en 13 Europese relaties wijzen naar iets dat LexScope zelf volgt. "Gewijzigd door" volgt daaruit en hoeft niet te worden opgeslagen.
- **Ruwe gegevens.** `ruw/bwb.json` krijgt per regeling de citeertitel en de status ervan, uit het bestand dat al wordt gelezen. `ruw/eu-cellar.json` krijgt per handeling de CELEX-nummers en één lijst met titels.

## Kosten

- **Nederland:** geen extra aanvragen of looptijd van betekenis.
- **EU:** de relatie kan mee in de bestaande vraag naar het aangenomen voorstel. Alleen de titels zijn nieuw: 284 handelingen, dus 3 blokken van 100 en 8 herhalingen. Titels veranderen niet, dus daarna zijn alleen nieuwe handelingen nodig. De antwoorden kwamen meestal binnen een seconde, soms na 7,5 seconden.
- **Omvang:** ongeveer 0,3 MB voor Nederland en 0,2 MB voor de EU, boven op 7,5 MB aan dossiers.
- **Historie:** de eerste run voegt eenmalig ongeveer 1.800 relaties toe. Met een hogere `RULES_VERSION` staan die als `normalisatie` in de historie.

## Advies

1. Bouw eerst Nederland: `wijzigt` en `trekt-in`, uit gegevens die er al zijn.
2. Voeg daarna `wijzigt` voor de EU toe. Laat "trekt in" weg tot oude wijzigingen er betrouwbaar uit te halen zijn.
3. Noem op de website dat een wijziging nog niet hoeft te gelden, en dat een ontbrekende relatie niet betekent dat er geen is.
4. Toon bij veel relaties niet alles tegelijk; één dossier heeft er 55.

## Niet onderzocht

- Of `https://wetten.overheid.nl/{BWB-nummer}` voor alle 724 gewijzigde regelingen werkt. Bij de bouw zijn er vier gecontroleerd, waaronder een ingetrokken regeling; die werkten alle vier.
- Hoeveel wijzigingen in het BWB ontbreken. 52 dossiers met een Staatsbladnummer hebben geen relatie. Bij 19 daarvan voert de publicatie alleen een nieuwe regeling in; de andere 33 zijn niet nagegaan.
- Ministeriële regelingen en gemeentelijke regels; die vallen buiten LexScope.

## Correctie op 25 december 2026

Een onafhankelijke controle vond na de bouw twee soorten foute relaties. De trekking hierboven had ze niet geraakt: daar zat maar één "trekt in" bij, en geen novelle.

- **Van rechtswege vervallen.** Bij 36 van de 98 regelingen met `intrekking-regeling` staat in de opmerkingen dat de regeling "van rechtswege vervallen" is, meestal "door het vervallen van de grondslag". De publicatie trekt haar dan niet in. De opmerking staat alleen bij de artikelen en niet bij de regeling als geheel. Voorbeeld: `BWBR0008713` bij `stb-2025-94`.
- **Novelle.** Het BWB noemt een novelle bij een wijziging met `type="juncto"`, naast de publicatie die de regeling echt wijzigt. Voorbeeld: `stb-2025-198` wijzigt voorstel 36372, en niet de Penitentiaire beginselenwet. Dat laatste doet `stb-2025-197`. Een novelle kan een wet daarnaast ook zelf wijzigen; dan staat er `oorspronkelijk`, en blijft de relatie.

**Ook de datums waren fout, en daardoor de status.** Bij `juncto` hoort de datum van de andere wet. Zo stond `stb-2025-412` tot 2040 op "gedeeltelijk in werking", terwijl dat besluit volgens zijn slotartikel in zijn geheel op 1 januari 2026 inging. Regelversie 10 telt deze datums niet meer. Twaalf dossiers gaan daardoor van "gedeeltelijk in werking" naar "in werking". Van alle twaalf is dat nagelezen in het Staatsblad: in het slotartikel, of in het besluit dat de datum vaststelt.

Beide relaties vallen sinds regelversie 9 weg. Op de dataset van 25 december verdwenen zo 26 van de 86 relaties `trekt-in` en 27 van de 1.368 relaties `wijzigt`; er kwam er één bij.

Van elf van die 27 is de tekst in het Staatsblad gelezen. In tien staat geen wijziging van die regeling zelf. De elfde, `stb-2025-349` bij de Telecommunicatiewet, wijzigt haar alleen als een andere wet eerder ingaat. Die relatie ontbreekt nu. Van de 26 relaties `trekt-in` zijn er drie in het bronbestand nagelezen; de andere volgen uit dezelfde opmerking.

## Verval van rechtswege (issue #66)

Sinds regelversie 11 is verval van rechtswege een eigen soort relatie, `vervalt-van-rechtswege`. Zij komt uit dezelfde opmerking als hierboven en kost geen extra aanvragen.

Van de 36 combinaties in de dataset van 25 december worden er 26 een relatie, bij 15 dossiers. Negen horen bij `stb-2025-348`, een klein koninklijk besluit zonder dossier. Bij `stb-2026-222` gaat het om de tijdelijke regeling die het besluit zelf invoert. Alle andere relaties, statussen, datums en nummers bleven gelijk.

**Wat de bron meldt.** In de twaalf gelezen bronbestanden staat de opmerking bij alle onderdelen die op die dag vervallen, steeds als "Regeling (of Besluit) van rechtswege vervallen door het vervallen van de grondslag". De publicatie en de dag zijn dezelfde als bij de regeling als geheel.

**De dag.** Het bronveld is bij alle 36 ingevuld en noemt per regeling precies één dag. Van de 26 relaties ligt de dag bij zes na 25 december 2026.

**Steekproef.** Eerst zijn tien publicaties willekeurig getrokken, elk met één regeling. `stb-2025-348` bleek geen dossier te hebben; daarom zijn er twee bijgekozen (de laatste twee in de tabel). Gelezen zijn de tekst in het Staatsblad, het bronbestand en het besluit dat de datum vaststelt. Alle twaalf kloppen, ook de dag.

| Publicatie | Regeling | Waarom de grondslag wegvalt | Dag |
|---|---|---|---|
| stb-2025-161 | BWBR0030525 | Artikelen 79 en 83 van het Besluit personenvervoer 2000 vervallen (artikel II, onderdeel D) | 2028-01-01 |
| stb-2025-347 | BWBR0036498 | Trekt het Besluit experimenten decentrale duurzame elektriciteitsopwekking in | 2026-01-01 |
| stb-2025-348 | BWBR0047222 | Trekt de Elektriciteitswet 1998 en de Gaswet in (artikel 2) | 2026-01-01 |
| stb-2025-62 | BWBR0050390 | Artikel 15, derde lid, van de Tijdelijke wet Groningen vervalt (artikel I, onderdeel I) | 2025-07-17 |
| stb-2025-9 | BWBR0004035 | Trekt de Wet zeevarenden in (artikel 87) | 2025-07-01 |
| stb-2025-94 | BWBR0008713 | Trekt het Schepelingenbesluit in (artikel 6.3.1) | 2025-07-01 |
| stb-2026-10 | BWBR0044454 | Trekt de Warmtewet in (artikel 13.31). Daardoor vervalt de Warmteregeling, en daardoor deze regeling | 2027-01-01 |
| stb-2026-187 | BWBR0041524 | Trekt de Wet beveiliging netwerk- en informatiesystemen in (artikel 106) | 2026-08-15 |
| stb-2026-205 | BWBR0042352 | Vervangt artikel 628a van Boek 7 BW; het tiende lid keert niet terug | 2028-01-01 |
| stb-2026-80 | BWBR0027937 | Trekt het Eisenbesluit lichaamsmateriaal 2006 in (artikel 8.2) | 2026-07-01 |
| stb-2026-249 | BWBR0040683 | Hoofdstuk 12, paragraaf 1, van het Algemeen militair ambtenarenreglement vervalt, met de artikelen 154f tot en met 154h | 2026-08-26 |
| stb-2026-94 | BWBR0035167 | Bijlage 2 van de Wet milieubeheer vervalt (artikel XXXIII, onderdeel D) | 2026-06-04 |

Geen van deze publicaties noemt de regeling zelf. Twaalf gevallen zonder fout sluiten een foutkans van ruim één op de vijf nog niet uit. Of de bron elk verval meldt, is niet onderzocht.
