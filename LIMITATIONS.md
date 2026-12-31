# Bekende beperkingen

LexScope is geen officiële publicatie. Raadpleeg voor een besluit altijd de officiële bron.

## Wat ontbreekt

- **Gedelegeerde en uitvoeringsverordeningen van de EU** als dossier ([onderzoek](docs/onderzoek/fase-2-gedelegeerd.md)). Alleen wat nog ingaat, staat in een aparte lijst, en alleen als de EU-bron een komende datum noemt. Bij een richtlijn telt de uiterste datum voor omzetting daarbij niet mee. Eén staat er toch in, als gewone verordening: `32025R1434` heeft in de EU-bron de verkeerde soort. LexScope leidt een soort niet uit de titel af.
- **De voorfase van AMvB's.** Een AMvB verschijnt pas als ze in het Staatsblad staat ([onderzoek](docs/onderzoek/fase-2-amvb-voorfase.md)).
- **Dossiers van vóór 24 december 2024,** behalve als ze toen nog liepen of daarna een document kregen ([#8](https://github.com/DaLuSt/LexScope/issues/8)).
- **Gemeenten, provincies, waterschappen, ministeriële regelingen en rechtspraak.**

## Wat onzeker is

- **De uitkomst in de Eerste Kamer** komt uit een gescande brief. Bij ongeveer een op de vijf brieven is de tekst niet automatisch te lezen. Dan toont LexScope alleen dat er een besluit of een brief is, ook als het voorstel is verworpen. De uitkomst volgt later uit de Handelingen, meestal na zeven tot negen weken, of uit publicatie in het Staatsblad. Een enkele keer staat ze ook in de Handelingen niet in een vaste zin ([onderzoek](docs/onderzoek/fase-2-uitkomst-eerste-kamer.md)).
- **Nederlandse ingangsdatums** komen uit het Basiswettenbestand. Nieuwe publicaties staan daar soms nog niet in; dan toont LexScope dat de datum onbekend is of ontbreekt. Van afgesloten publicaties van meer dan twee jaar oud kan een correctie een week later verschijnen ([SOURCES.md](SOURCES.md)).
- **Gewijzigde regelingen** komen uit het Basiswettenbestand en Cellar, die achter kunnen lopen. Ontbreekt een relatie, dan betekent dat niet dat er geen is. Vervalt een regeling van rechtswege, bijvoorbeeld doordat haar grondslag wegvalt, dan staat dat apart in de gegevens (`vervalt-van-rechtswege`): de publicatie trekt haar niet in. De dag waarop een tijdelijke regeling die het dossier zelf invoert vanzelf vervalt, staat er niet bij. Wat een EU-handeling intrekt, staat er ook niet bij ([onderzoek](docs/onderzoek/fase-4-wijzigingsrelaties.md)).
- **Sectoren** zijn een indeling van LexScope op basis van officiële onderwerpen. Die zijn soms grof, dus een sector kan ontbreken of te ruim zijn. Bij ongeveer de helft van de dossiers is geen sector bekend, vooral bij Nederlandse voorstellen ([onderzoek](docs/onderzoek/fase-3-sectorindeling.md)).
- **De wettelijke grondslag** staat alleen bij AMvB's die in het Basiswettenbestand een eigen regeling hebben, ongeveer 30%. Ontbreekt ze, dan betekent dat niet dat er geen is. Ook kan een wet ontbreken als het Basiswettenbestand die zonder nummer noemt. EU-regels en internationale besluiten staan er niet bij ([onderzoek](docs/onderzoek/fase-4-grondslag-amvb.md)).
- **Voorhang:** de Tweede Kamer zegt niet of een ontwerp een AMvB, een ministeriële regeling of iets anders is, en ook niet welke publicatie eruit volgde. Of de einddatum wordt bijgewerkt na een verlenging, is niet vastgesteld.
- **Ingetrokken wetsvoorstellen** herkent LexScope alleen aan een brief met de vaste formulering ([onderzoek](docs/onderzoek/fase-2-ingetrokken-voorstellen.md)). Een intrekking met andere woorden, of alleen aan de Eerste Kamer gemeld, blijft onopgemerkt.
- **De koppeling van een wet aan haar wetsvoorstel** wacht soms op bevestiging. Tot die tijd staan het voorstel en de publicatie als twee dossiers in LexScope.
- **Een wet van vóór de begindatum** vindt LexScope alleen als het Staatsblad bij die wet het dossiernummer van het voorstel noemt. Dat veld is soms leeg, en in oude jaargangen meestal. Zo'n voorstel kan dan als lopend blijven staan. Bij de wetten uit 2024 kwam dat op 26 december 2026 niet voor.
- **Voorstellen die al 15 jaar stilstaan** staan niet in de lijsten, tellingen en downloads, ook als ze bij de Tweede Kamer nog open zijn. Zoeken vindt ze dus niet. Hun eigen pagina blijft bestaan. Op 31 december 2026 waren het er vier: 29757, 30309, 30417 en 31108.
- **Begrotingswetten** tellen niet mee in de cijfers en staan niet in Nieuw, de tijdlijn en de feeds. Bij Dossiers verschijnen ze pas als je dat type kiest; een zoekvraag meldt wel hoeveel er zijn ([#5](https://github.com/DaLuSt/LexScope/issues/5)).
  - De ingangsdatum ontbreekt bijna altijd, want die staat alleen in de wettekst. De status blijft dan "gepubliceerd", ook als de wet al geldt. De uitzondering is `stb-2025-46`: die wijzigt ook de Wet forensische zorg, en daarvan geeft het Basiswettenbestand de datum.
  - Bij zes publicaties geeft het Staatsblad in zijn gegevens geen of een verkeerd Kamerstuknummer. Vijf daarvan staan los van hun voorstel in LexScope: `stb-2026-134`, `stb-2026-135`, `stb-2026-240`, `stb-2026-323` en `stb-2026-408`. De voorstellen 36800-IIA, 36800-IV, 36915-XII, 36945-A en 37035-XVII lijken daardoor nog niet gepubliceerd. Van de zesde, `stb-2025-3`, volgt LexScope het voorstel niet, omdat het van vóór de begindatum is.
  - Bij `stb-2025-47` en `stb-2025-55` volgt het type alleen uit de titel. Dat staat ook bij het dossier.
  - Wet 36757 staat twee keer in het Staatsblad. `stb-2025-330` herhaalt `stb-2025-287`, met dezelfde datum van ondertekening en een uitgebreidere begrotingsstaat. De bron zegt niet waarom. De status noemt de laatste publicatie.
- **Het advies van de Raad van State bij een AMvB** staat er alleen als het adviesnummer bij beide publicaties klopt. Bij ongeveer drie op de tien AMvB's staat er geen. Dat betekent niet dat er geen advies is: het verschijnt vaak later dan het Staatsblad, en soms ontbreekt het nummer of is het verkeerd.
- **Nederlandse omzetting van richtlijnen** toont alleen wat Nederland bij de EU heeft gemeld. Geen vermelding betekent niet dat er geen omzetting is.
- **Tegenstrijdige EU-gegevens** komen voor. Zulke dossiers zijn gemarkeerd.
- **Fouten in de bron** verbetert LexScope niet. Liggen twee datums in een onlogische volgorde, dan staat dat in het logboek van de run, niet op de website. Eén geval is bekend: bij 36740-IIA geeft het Staatsblad 24 november 2025 als dag van ondertekening, na de publicatie op 4 november. De titel van de wet noemt 24 september.
- **De Engelse website** vertaalt niets uit een bron. Titels, onderwerpen, ministeries en commissies van Nederlandse dossiers staan er in het Nederlands. In het Engels vind je een EU-dossier op zijn Engelse titel. De vaste teksten zijn door AI voorgesteld en door de eigenaar goedgekeurd, maar niet nagelezen door een moedertaalspreker of jurist.
- **Titels:** ontbreekt een Nederlandse EU-titel, dan staat de Engelse er met die vermelding. Heeft een nieuw voorstel nog geen van beide, dan verschijnt het pas als er een is. In het logboek van de run staat om welk voorstel het gaat.

## Techniek

- De gegevens zijn van de laatste geslaagde run, meestal van afgelopen nacht. "Vandaag" is op de website de dag van die run.
- Geplande workflows van GitHub starten soms later of een keer niet.
- Gaat een dossier op in een ander, dan verschijnen recente gebeurtenissen eenmalig opnieuw in de RSS-feed.
- De wekelijkse linkcontrole volgt `robots.txt` en slaat pagina's over die dat vragen. EUR-Lex gaf scripts tijdens het onderzoek een leeg antwoord; die links zijn dan niet automatisch te controleren.
- Op een afdruk uit een oudere browser kan tekst ontbreken die op het scherm is ingeklapt, zoals de datums van samengevatte stappen. Klap die eerst uit.
- De website is gemaakt voor Safari 15, Firefox 89 en Chrome 89 (2021) of nieuwer. De browsertests draaien in de versies van Chromium, Firefox en WebKit (de basis van Safari) die bij Playwright horen. Een test zoekt in de scripts naar bekende functies die de oudste versies missen. Safari zelf, een iPhone en schermlezers zijn niet automatisch getest.
