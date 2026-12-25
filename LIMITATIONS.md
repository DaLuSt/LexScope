# Bekende beperkingen

LexScope is geen officiële publicatie. Raadpleeg voor een besluit altijd de officiële bron.

## Wat ontbreekt

- **Begrotingswetten.** Bewust niet opgenomen ([#5](https://github.com/DaLuSt/LexScope/issues/5)).
- **Gedelegeerde en uitvoeringsverordeningen van de EU** ([#4](https://github.com/DaLuSt/LexScope/issues/4), [onderzoek](docs/onderzoek/fase-2-gedelegeerd.md)). Eén staat er toch in, als gewone verordening: `32025R1434` heeft in de EU-bron de verkeerde soort. LexScope leidt een soort niet uit de titel af.
- **De voorfase van AMvB's.** Een AMvB verschijnt pas als ze in het Staatsblad staat ([onderzoek](docs/onderzoek/fase-2-amvb-voorfase.md)).
- **Dossiers van vóór 24 december 2024,** behalve als ze toen nog liepen of daarna een document kregen ([#8](https://github.com/DaLuSt/LexScope/issues/8)).
- **Gemeenten, provincies, waterschappen, ministeriële regelingen en rechtspraak.**

## Wat onzeker is

- **De uitkomst in de Eerste Kamer** komt uit een gescande brief. Bij ongeveer een op de vijf brieven is de tekst niet automatisch te lezen. Dan toont LexScope alleen dat er een besluit of een brief is, ook als het voorstel is verworpen. De uitkomst volgt later uit de Handelingen, meestal na zeven tot negen weken, of uit publicatie in het Staatsblad. Een enkele keer staat ze ook in de Handelingen niet in een vaste zin ([onderzoek](docs/onderzoek/fase-2-uitkomst-eerste-kamer.md)).
- **Nederlandse ingangsdatums** komen uit het Basiswettenbestand. Nieuwe publicaties staan daar soms nog niet in; dan toont LexScope dat de datum onbekend is of ontbreekt.
- **Gewijzigde regelingen** komen uit het Basiswettenbestand en Cellar, die achter kunnen lopen. Ontbreekt een relatie, dan betekent dat niet dat er geen is. Vervalt een regeling van rechtswege, bijvoorbeeld doordat haar grondslag wegvalt, dan staat dat apart in de gegevens (`vervalt-van-rechtswege`): de publicatie trekt haar niet in. De dag waarop een tijdelijke regeling die het dossier zelf invoert vanzelf vervalt, staat er niet bij. Wat een EU-handeling intrekt, staat er ook niet bij ([onderzoek](docs/onderzoek/fase-4-wijzigingsrelaties.md)).
- **Sectoren** zijn een indeling van LexScope op basis van officiële onderwerpen. Die zijn soms grof, dus een sector kan ontbreken of te ruim zijn. Bij ongeveer de helft van de dossiers is geen sector bekend, vooral bij Nederlandse voorstellen ([onderzoek](docs/onderzoek/fase-3-sectorindeling.md)).
- **De wettelijke grondslag** staat alleen bij AMvB's die in het Basiswettenbestand een eigen regeling hebben, ongeveer 30%. Ontbreekt ze, dan betekent dat niet dat er geen is. Ook kan een wet ontbreken als het Basiswettenbestand die zonder nummer noemt. EU-regels en internationale besluiten staan er niet bij ([onderzoek](docs/onderzoek/fase-4-grondslag-amvb.md)).
- **Voorhang:** de Tweede Kamer zegt niet of een ontwerp een AMvB, een ministeriële regeling of iets anders is, en ook niet welke publicatie eruit volgde. Of de einddatum wordt bijgewerkt na een verlenging, is niet vastgesteld.
- **De koppeling van een wet aan haar wetsvoorstel** wacht soms op bevestiging. Tot die tijd staan het voorstel en de publicatie als twee dossiers in LexScope.
- **Het advies van de Raad van State bij een AMvB** staat er alleen als het adviesnummer bij beide publicaties klopt. Bij ongeveer drie op de tien AMvB's staat er geen. Dat betekent niet dat er geen advies is: het verschijnt vaak later dan het Staatsblad, en soms ontbreekt het nummer of is het verkeerd.
- **Nederlandse omzetting van richtlijnen** toont alleen wat Nederland bij de EU heeft gemeld. Geen vermelding betekent niet dat er geen omzetting is.
- **Tegenstrijdige EU-gegevens** komen voor. Zulke dossiers zijn gemarkeerd.
- **Titels:** ontbreekt een Nederlandse EU-titel, dan staat de Engelse er met die vermelding.

## Techniek

- De gegevens zijn van de laatste geslaagde run, meestal van afgelopen nacht. "Vandaag" is op de website de dag van die run.
- Geplande workflows van GitHub starten soms later of een keer niet.
- Gaat een dossier op in een ander, dan verschijnen recente gebeurtenissen eenmalig opnieuw in de RSS-feed.
- De wekelijkse linkcontrole volgt `robots.txt` en slaat pagina's over die dat vragen. EUR-Lex gaf scripts tijdens het onderzoek een leeg antwoord; die links zijn dan niet automatisch te controleren.
- De browsertests gebruiken Chromium. Andere browsers en schermlezers zijn niet automatisch getest.
