# Datakwaliteit

Nieuwe gegevens vervangen de oude pas als alle controles slagen. Anders blijven de laatst goede dossiers staan.

## 1. Per bron

| Controle | Bij een probleem |
|---|---|
| De bron antwoordt en het antwoord heeft de verwachte structuur | Status `storing` |
| Er zijn records | Status `afwijking` |
| Hoogstens 2% van de EU-voorstellen mist het procedurenummer of de status | Status `afwijking` |
| Hoogstens 2% van de bekende records ontbreekt | Status `afwijking` |
| Er zijn hoogstens 15% records bijgekomen | Status `afwijking` |

In al deze gevallen gebruikt LexScope de vorige gegevens van die bron en gaan de andere bronnen door.

## 2. Per dossier

Elk dossier moet voldoen aan het JSON-schema en aan deze regels. Eén fout houdt de nieuwe gegevens tegen:

- Een datum bestaat echt en past bij haar status: een verwachte datum ligt niet in het verleden, een vastgestelde gebeurtenis niet in de toekomst. Uitzondering zijn officieel gepubliceerde ingangs-, toepassings-, eind- en omzettingsdatums.
- "In werking" vereist een bereikte ingangsdatum en een publicatie.
- "Vastgesteld" en "voorlopig akkoord" vereisen een gebeurtenis die dat onderbouwt.
- Nederlandse omzetting hoort alleen bij een richtlijn.
- Een advies uit de Staatscourant hoort alleen bij een AMvB en heeft een Staatscourantnummer.
- ID's, Kamerstuk-, zaak-, Staatsblad- en CELEX-nummers komen maar bij één dossier voor.
- Links wijzen via https naar een van de vier bekende officiële websites: `www.tweedekamer.nl`, `zoek.officielebekendmakingen.nl`, `eur-lex.europa.eu` of `wetten.overheid.nl`. De laatste staat alleen bij relaties met een regeling.

Een ongebruikelijke volgorde, zoals publicatie vóór ondertekening, geeft alleen een opmerking: dat komt in de bron echt voor. Een dossier dat al uit de bron is verdwenen, houdt de publicatie nooit tegen.

## 3. Het geheel

De nieuwe gegevens worden ook tegengehouden als in één keer:

| Verschil met de vorige versie | Grens | Geteld |
|---|---|---|
| Andere fase | 10% | Over alle dossiers |
| Andere titel | 10% | Over alle dossiers |
| Verdwenen onderwerp of trefwoord | 10% | Ook per type. Hieruit volgen de sectoren |
| Gebeurtenis verliest haar naam | 10% | Ook per type regelgeving |
| Vaststaande datum gewijzigd of verdwenen | 5% | Ook per type regelgeving |
| Dossier ontbreekt ineens in de bron | 2% | Ook per type regelgeving |
| Relatie verdwenen, of van een andere soort geworden | 5% | Per bron en soort relatie |
| Relatie erbij, terwijl het dossier geen nieuw nummer kreeg | 5% | Per bron en soort relatie |
| Relatie verliest de naam van de regeling, zodat alleen het nummer overblijft | 10% | Per bron en soort relatie |

Verschillen bij minder dan vijf dossiers tellen niet. Een fase die verandert doordat een bekende datum is bereikt, telt ook niet mee. Anders zou elke 1 januari de publicatie blokkeren.

Bij relaties gaat het om het aandeel van de dossiers die zo'n relatie van die bron hadden. Een verzamelwet telt dus als één dossier. Een nieuwe publicatie of regeling geeft het dossier ook een nieuw nummer, en dan horen er relaties bij te komen. Daarom houdt herstel na een storing de publicatie niet tegen.

Bij een nieuwe `RULES_VERSION` vergelijkt LexScope de relaties met wat de nieuwe regels van de vorige brongegevens maken. Wat dan nog wegvalt, komt van de bron en wordt dus gewoon tegengehouden. Eén uitzondering vraagt een mens: als een nieuwe regel relaties weghaalt op grond van een veld dat eerder niet werd opgehaald, lijkt ook dat op verlies in de bron.

Een regeling die eerst van rechtswege verviel en nu ingetrokken lijkt, geeft een opmerking in de run. De bron noemt dat verschil alleen in een losse opmerking.

**Niet bewaakt:**

- **Nieuwe relaties op een dag met nieuwe regels.** Verandert `RULES_VERSION`, dan kan LexScope zelf veel relaties toevoegen, ook uit iets wat eerder niet werd opgehaald. Die controle geldt dan niet. Viel een bron die dag uit, dan geldt dit voor haar op de dag van herstel. Vergelijk daarom na een nieuwe regelversie de aantallen relaties met de hand.
- **Te veel relaties bij dossiers die tegelijk een nieuw nummer krijgen,** en verschillen onder de grens.
- **De inhoud van een naam.** Een andere naam telt niet, alleen een naam die wegvalt.

## 4. Wat er dan gebeurt

LexScope zoekt eerst de oorzaak. Lukt het met de vorige gegevens van precies één bron wel, dan gelden die gegevens, krijgt die bron de status `afwijking` en gaan de andere bronnen door. Is er niet één bron aan te wijzen, dan wordt er niets opgeslagen.

De grenzen staan in [`config.toml`](config.toml). Hoe je een terechte afwijking doorlaat, staat in [OPERATIONS.md](OPERATIONS.md#een-grote-afwijking-accepteren).

## Voorhangzaken

De lijst met voorhangzaken heeft eigen controles en een eigen toestand. De nieuwe lijst wordt geweigerd als er niets is ontvangen, als meer dan 2% van de bekende zaken ontbreekt of er meer dan 15% bij komt, en als een zaak ongeldig is: een verkeerd nummer of adres, een leeg veld, een onmogelijke datum, een brief in de toekomst of een einddatum vóór de brief. Dan blijft de vorige lijst staan. De dossiers merken daar niets van.

Een zaak zonder precies één brief van de regering heeft geen betrouwbare datum en link. Die wordt weggelaten en in de uitvoer van de run gemeld.

## Uitvoeringsregels van de EU

Ook deze lijst heeft eigen controles en een eigen toestand. Ze wordt geweigerd als er niets is ontvangen of als een regel ongeldig is, en bij dezelfde grenzen als hierboven: 2% minder of 15% meer. De lijst wisselt vanzelf, dus daarbij telt niet mee:

- een regel waarvan de laatste datum voorbij is, of die volgens de bron eerder vervalt;
- een nieuwe regel die is gepubliceerd na de vorige lijst, of in de twee weken daarvoor.

Een regel zonder titel wacht op een volgende run; dat staat in de uitvoer.

## Tegenstrijdige bronnen

Spreekt een bron zichzelf tegen, dan krijgt het dossier de kwaliteit `tegenstrijdig` met uitleg, en kiest LexScope de voorzichtigste status. Weet LexScope iets niet, dan staat dat er in woorden bij.

## Verdwenen dossiers

Een dossier dat niet meer in de bron voorkomt, blijft staan. Na drie keer ontbreken volgt een melding.

## Steekproef

Op 24 en 25 december 2026 zijn per primaire bron tien willekeurige dossiers met de officiële bron vergeleken.

| Bron | Vergeleken | Uitkomst |
|---|---|---|
| Tweede Kamer | 10 | Nummers en datums kloppen. Eén titel verschilt van het oorspronkelijke stuk, omdat het voorstel van indiener wisselde |
| Officiële publicaties | 10 | Titel, nummer en publicatiedatum kloppen, net als de ingangsdatums die in de tekst staan. Bij `stb-2026-275` hangt 1 oktober 2026 af van een andere wet en is die datum niet uit de tekst zelf te bevestigen |
| EU | 10 | Datums en termijnen kloppen met de officiële notice van dezelfde uitgever |

De steekproef bracht een fout aan het licht: links naar de Tweede Kamer die niet bestonden. Die is hersteld.
