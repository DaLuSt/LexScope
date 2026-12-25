# Beheer

LexScope draait zonder server. Alles gebeurt in GitHub Actions; de website staat op GitHub Pages.

## Eenmalig instellen

| Waar op GitHub | Instelling | Waarom |
|---|---|---|
| Settings → Pages | Source: **GitHub Actions** | Zonder deze instelling mislukt de publicatie |
| Settings → Branches of Rules | `main`: pull request verplicht, met de controles `tests` en `browser` | Beschermt de code |
| Settings → Rules | Branch `data`: verbied force-push en verwijderen. Laat `github-actions[bot]` wel pushen | Daar staat de historie |
| Settings → Security | Dependabot alerts en security updates, secret scanning en push protection: aan | Beveiliging |
| Settings → Security | Private vulnerability reporting: aan | Zo kan iemand een lek besloten melden |
| Settings → Security → Code scanning | "Default setup": **uit** | Botst met `codeql.yml` |

Maak de controle `bronnen` niet verplicht: een storing bij een bron zou dan ook andere wijzigingen tegenhouden. Er zijn geen secrets nodig.

Start daarna onder Actions de workflow **Dagelijks** één keer met de hand. De allereerste run heeft alle vier de bronnen nodig; valt er een uit, start hem dan later opnieuw.

## Wat er vanzelf gebeurt

| Workflow | Wanneer (UTC) | Wat |
|---|---|---|
| Dagelijks | Elke dag vanaf 03:23 UTC. GitHub kan een geplande run uren later starten; op 25 december 2026 was dat om 10:48 | Bronnen ophalen, controleren, opslaan op `data`, website publiceren, storingsissues bijwerken |
| Wekelijks | Zondag, 06:41 | Contracttests tegen de bronnen, opgeslagen dataset en bronlinks nakijken |
| CodeQL | Elk pull request, `main` en woensdag | Beveiligingsanalyse |
| Controle | Elk pull request en `main` | Tests, browsertests en nieuwe afhankelijkheden |

GitHub kan geplande runs later starten. In een openbare repository zet GitHub ze na 60 dagen zonder activiteit uit; je krijgt daar bericht van en kunt ze onder Actions weer aanzetten. De pagina "Bronnen" waarschuwt als de laatste run langer dan 48 uur geleden is.

## Wat je zelf in de gaten houdt

- **Issues met het label `storing`.** Er is hoogstens één open issue per bron en soort probleem. Ze sluiten vanzelf bij herstel.
- **Pull requests van Dependabot.** Merge ze als de controles groen zijn.
- **De waarschuwing "Pagina te groot"** bij een run van Dagelijks. Zie hieronder.

## Een grote afwijking accepteren

Een issue "Afwijkende gegevens van bron" of "Nieuwe gegevens zijn niet opgeslagen" betekent dat een controle heeft ingegrepen.

1. Lees de reden in het issue en vergelijk die met de officiële bron.
2. Klopt de afwijking, start dan **Dagelijks** met de hand en kies bij `accepteer` de bron. Vink ook `accepteer_dossiers` aan als de melding over aantallen dossiers gaat; na het accepteren van een bron is dat vaak nodig.
3. Klopt ze niet, doe dan niets. De vorige gegevens blijven staan tot de bron is hersteld.

Voor de lijst met voorhangzaken werkt het hetzelfde, met de keuze `voorhang`.

Accepteren geldt voor één run. Een leeg of onvolledig antwoord en een ongeldig dossier zijn niet te accepteren. Bij een onvolledig antwoord helpt afwachten; voor een ongeldig dossier is een aanpassing van de code nodig.

### Eenmalig: begrotingswetten (#5)

Vanaf regelversie 12 vraagt LexScope de Tweede Kamer ook om begrotingen. De eerste keer zijn dat ongeveer 272 zaken extra op 427, meer dan de grens van 15%. Die grens blijft staan, dus een mens moet dit één keer goedkeuren:

1. Start na het samenvoegen **Dagelijks** met de hand, met `accepteer` op `geen`. LexScope houdt het antwoord van de Tweede Kamer dan tegen en opent een storingsissue met het verschil, zoals "272 records meer dan de vorige 427".
2. Vergelijk dat verschil met het [aantal begrotingen bij de bron](https://gegevensmagazijn.tweedekamer.nl/OData/v5/Zaak?$count=true&$top=0&$filter=Soort%20eq%20%27Begroting%27%20and%20Verwijderd%20eq%20false%20and%20%28Datum%20ge%202024-12-24T00:00:00Z%20or%20Afgedaan%20eq%20false%20or%20Document/any%28d:d/Datum%20ge%202024-12-24T00:00:00Z%29%29) (`@odata.count`). Zijn ze gelijk, dan is het aantal gewone voorstellen hetzelfde gebleven. Een klein verschil kan door nieuwe voorstellen komen; zoek dat eerst uit. Accepteer niet als je het niet kunt verklaren.
3. Start **Dagelijks** opnieuw, met `accepteer` op `tweede-kamer`. Vink `accepteer_dossiers` niet aan; dat is niet nodig.
4. Controleer het resultaat: ongeveer 336 dossiers erbij en dezelfde kerncijfers op het dashboard, op nieuwe ontwikkelingen van die dag na. Het issue sluit vanzelf.

De goedkeuring geldt alleen voor de run waarin je die geeft. Heeft de Tweede Kamer juist dan een storing, dan is ze verbruikt en begin je opnieuw bij stap 3.

Tot de goedkeuring weigert elke run het antwoord van de Tweede Kamer. Ook gewone wetsvoorstellen krijgen dan geen nieuwe stappen, en begrotingswetten uit het Staatsblad wachten. Wacht er dus niet te lang mee.

## Pagina te groot

De website is dan gewoon gepubliceerd, maar een pagina haalt meer op dan de grens in [`config.toml`](config.toml).

1. Zoek eerst uit wat er groeide. De stap "Omvang van de pagina's meten" toont elke pagina. Vergelijk die met een oudere run. Dossiers en Tijdlijn bestaan bijna helemaal uit `zoekindex.json`.
2. Komt het door de code of door een veld dat niet nodig is, los dat dan op.
3. Zijn het alleen meer dossiers, kijk dan of de pagina op een trage verbinding nog snel genoeg is. Zo niet, maak dan een issue om de zoekindex te verkleinen of te splitsen.
4. Verhoog de grens alleen als de pagina snel genoeg blijft, met de nieuwe meting en de reden in het pull request. Verhoog haar nooit alleen om de waarschuwing kwijt te raken.

Zelf meten kan met `python -m lexscope.site.size --site build/site`.

## De website opnieuw publiceren

Na een verbetering aan de website hoef je niet op de nachtelijke run te wachten. Start **Dagelijks** met de hand en vink `alleen_publiceren` aan. De site wordt dan opnieuw gemaakt uit de opgeslagen gegevens. Er wordt geen bron bevraagd en er verandert niets op branch `data`. Dit werkt ook als een bron uitvalt.

## Publicatie

Elke versie van de website hoort bij één commit op `data`. De website wordt pas gepubliceerd als die commit is opgeslagen. Een wijziging aan de code komt online bij de volgende dagelijkse run, of direct als je die met de hand start.

Zelf een eerdere versie bouwen:

```bash
git fetch origin data
mkdir dataset && git archive <commit op data> | tar -x -C dataset
python -m lexscope.site.build --data dataset --out build/site
```
