# Relaties in beeld

Keuze voor issue [#16](https://github.com/DaLuSt/LexScope/issues/16), gemaakt op 25 december 2026. De aantallen komen uit de dataset van die dag (1.312 dossiers) en zijn momentopnames.

## Vraag

**Welke publicaties raken deze regeling, en wanneer gaat elke wijziging in?** Een dossier toont nu alleen welke regelingen het zelf wijzigt. Dat er meer publicaties aan dezelfde regeling werken, is nergens te zien. Van de 937 geraakte regelingen hebben er maar 19 een eigen dossier waar dat zou kunnen staan.

| | Aantal |
|---|---|
| Regelingen die twee of meer dossiers wijzigen of intrekken | 326, waarvan 269 Nederlandse |
| Door vijf of meer dossiers | 69 |
| Meeste dossiers bij één regeling | 26 (Algemene wet bestuursrecht) |
| Regelingen met een datum die nog komt | 166 van de 326 |
| Andere dossiers op twee stappen van één dossier | Helft hoogstens 5, meeste 89 |

## Keuze

**Een pagina per regeling met een lijst op datum, zonder tekening.** Een dossier linkt naar de regeling, de regeling naar de andere dossiers. Dat zijn de twee stappen; de bezoeker ziet er steeds één.

- **De datum is het nieuwe gegeven.** Voor Nederland noemt de bron per regeling wanneer een wijziging ingaat. Die kan anders zijn dan de datum van de publicatie. De EU geeft alleen datums voor de hele publicatie; de pagina zegt dat.
- **Alleen bij twee of meer dossiers.** Bij één dossier zou de pagina niets toevoegen.
- **Dezelfde regeling raken is geen relatie tussen dossiers.** Dat staat boven elke lijst.
- **Zekerheid in woorden.** Bij elke publicatie staan de soort relatie, de bron en of de datum bekend is. De bron geeft geen mate van zekerheid, dus LexScope ook niet.

## Waarom geen tekening

- **Eén regeling is een ster:** alle lijnen lopen naar het midden en zeggen niets wat de lijst niet zegt.
- **Eén dossier met twee stappen wordt onleesbaar:** het grootste raakt 55 regelingen, samen goed voor 216 lijnen naar 89 andere dossiers. Namen zijn gemiddeld 97 tekens en passen op een telefoon niet bij een knooppunt.
- **Datums op een tijdas** herhalen `tijdlijn.html` en hebben geen plek voor een onbekende datum.

Een bibliotheek zou JavaScript, omvang en onderhoud toevoegen voor een beeld dat niet meer vertelt. Een eigen SVG kost minder, maar heeft hetzelfde bezwaar en vraagt ook nog een lijst ernaast. Gewone HTML werkt zonder JavaScript, met het toetsenbord en op 320 pixels.

Een tekening wordt pas zinvol als de bron relaties tussen regelingen onderling geeft, zoals een keten van wet, AMvB en ministeriële regeling.
