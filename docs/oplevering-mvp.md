# Opleverrapport MVP

Stand van 25 december 2026. De website staat op https://dalust.github.io/LexScope/ en bevat 1.312 dossiers: 732 Nederlandse en 580 Europese.

## Conclusie

De MVP werkt met echte gegevens uit vier officiële bronnen en staat online. Aan alle acceptatiecriteria is voldaan, met de kanttekeningen hieronder.

De dagelijkse run is op 25 december voor het eerst vanzelf gestart en geslaagd. Dat gebeurde om 10:48 UTC, ruim zeven uur na het ingestelde tijdstip van 03:23. Dit is één geslaagde nacht; of het elke dag goed gaat, moet nog blijken.

## Wat er is gebouwd

- Koppelingen met de Tweede Kamer, de officiële publicaties, het Basiswettenbestand en het EU-Publicatiebureau.
- Dossiers met tijdlijn, documenten, bronlinks en een status die volgt uit gebeurtenissen.
- Dashboard, Nieuw, Tijdlijn, Dossiers met zoeken en filters, een pagina per dossier, Bronnen en Over LexScope.
- RSS, CSV en JSON.
- Een dagelijkse run die bij een fout de laatste goede gegevens laat staan, en een wekelijkse controle.
- Storingsissues die vanzelf openen en sluiten.

Na de MVP kwamen erbij: de uitkomst van besluiten van de Eerste Kamer, adviezen van de Raad van State bij AMvB's, de pagina's Omzetting en Voorhang, de regelingen die een publicatie wijzigt, de grondslag van AMvB's, een pagina per regeling die meer dossiers raken, een download van de gekozen selectie, en een eigen foutpagina.

## Acceptatiecriteria

| Criterium | Uitkomst |
|---|---|
| Drie primaire bronnen geïntegreerd | Ja, plus het Basiswettenbestand |
| Laatste 24 maanden verwerkt | Ja, vanaf 24 december 2024. [Wat ontbreekt](../LIMITATIONS.md#wat-ontbreekt) staat apart |
| Website online met echte gegevens | Ja |
| Zoeken, filters, dossierpagina's en tijdlijn | Ja, getest in Chromium op mobiel en desktop |
| RSS, JSON en CSV | Ja, ook op de gepubliceerde site opgehaald |
| Publicatie werkt automatisch | Ja, binnen een run zonder tussenstap |
| Dagelijkse synchronisatie zonder tussenkomst | Ja, één keer gezien, ruim zeven uur later dan gepland |
| Bronstoring beschadigt de website niet | Ja, nagebootst en in het echt gezien |
| Herstel na een storing | Ja, zie hieronder |
| Tien dossiers per primaire bron vergeleken | Ja, zie [DATA_QUALITY.md](../DATA_QUALITY.md#steekproef) |
| Alle geautomatiseerde controles slagen | Ja, bij elke gemergede pull request |
| Geen kritieke toegankelijkheidsproblemen | Geen gevonden met axe. Niet getest met een echte schermlezer |
| Geen bekende kritieke beveiligingsproblemen | Geen bekend. Twee instellingen staan nog open |

## Echte storingen op 25 december

- **Geen bruikbaar antwoord.** Bij twee runs waren het Basiswettenbestand en de EU-bron vanaf GitHub niet bruikbaar. LexScope publiceerde niets en opende issues. Na aanpassing van de koppelingen lukten de runs; de issues sloten vanzelf. Of de aanpassing of de bronnen zelf het verschil maakten, is niet vastgesteld.
- **Onvolledig antwoord.** De eerste gepubliceerde versie miste 25 dossiers, omdat de EU-bron bij 161 van de 268 voorstellen velden wegliet. Dit werd niet tegengehouden: er was nog geen vorige versie om mee te vergelijken. Een kwartier later stonden alle dossiers er weer. LexScope weigert zo'n antwoord nu ook bij een eerste run.
- **EU-bron verwerkte de aanvraag niet (HTTP 202).** In de run van 09:04 UTC kwamen er geen EU-gegevens. De vorige bleven op de site staan en er kwam een storingsissue. LexScope vraagt sindsdien rustiger, en de twee runs daarna lukten. Dat het tempo de oorzaak was, is een vermoeden.

## Tests

| Uitgevoerd | Uitkomst |
|---|---|
| Tests zonder netwerk | 419 geslaagd |
| Browsertests, met toegankelijkheid, licht en donker | 123 geslaagd. In één eerdere ronde faalden er drie. Dat was in ongeveer vijftien nieuwe rondes niet te herhalen; de oorzaak is onbekend |
| Contracttests tegen de echte bronnen | Geslaagd, ook vanaf GitHub |
| Wekelijkse controle, voor het eerst met de hand gestart | Geslaagd. De linkcontrole vond geen dode links: 470 van 470 vastgesteld bij de officiële bekendmakingen en 242 van 262 bij de Tweede Kamer. De 580 links naar EUR-Lex zijn niet te controleren, want die site geeft een programma geen bruikbaar antwoord |
| Onafhankelijke controle door een QA-agent | Twee rondes. De belangrijke bevindingen zijn hersteld |
| Laadtijd van de echte site op traag 4G | Inhoud zichtbaar binnen 2,3 seconden, eenmalig gemeten |

**Niet getest:** Firefox, Safari, echte telefoons, een echte schermlezer en gebruik door bezoekers.

## Wat jij nog kunt instellen

Op 25 december stond dit nog open. De volledige lijst staat in [OPERATIONS.md](../OPERATIONS.md#eenmalig-instellen).

- Secret scanning en push protection aanzetten (Settings → Security).
- Branch `data` beschermen tegen force-push en verwijderen (Settings → Rules). Laat `github-actions[bot]` wel pushen.

## Beperkingen en vervolg

De bekende beperkingen staan in [LIMITATIONS.md](../LIMITATIONS.md). De uitbreidingen staan met prioriteit en afhankelijkheden in [ROADMAP.md](../ROADMAP.md). Hoge prioriteit heeft:

- [#11 Configureerbare sectorindeling](https://github.com/DaLuSt/LexScope/issues/11)
