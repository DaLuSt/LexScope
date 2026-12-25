# Beveiliging

## Een kwetsbaarheid melden

Meld een kwetsbaarheid niet in een openbaar issue. Gebruik op GitHub **Security → Report a vulnerability**. Staat die knop er niet, open dan een issue zonder details en vraag om contact.

## Uitgangspunten

- **Alle tekst van buiten is onbetrouwbaar,** ook die van officiële bronnen. Ze wordt nooit uitgevoerd of als instructie gelezen.
- **Geen geheimen.** De bronnen zijn openbaar en GitHub levert per run een tijdelijk token.
- **Geen persoonsgegevens die niet nodig zijn.** Namen van Kamerleden worden niet als veld opgevraagd; hun rol volstaat. In officiële titels kan wel een naam staan. De website gebruikt geen cookies en meet geen bezoek. De keuzes voor het thema en voor Mijn overzicht staan alleen in de browser van de bezoeker.

## Maatregelen

| Risico | Maatregel |
|---|---|
| Ophalen bij een verkeerde server | Alleen https en een vaste lijst van hosts, ook na een doorverwijzing |
| Te groot of kwaadaardig antwoord | Maximale omvang; XML met een DTD wordt geweigerd |
| Scripts in brontekst (XSS) | Automatische escaping in sjablonen, `textContent` in JavaScript, strenge Content-Security-Policy |
| Een keuze op Mijn overzicht lekt uit | Ze staat alleen in `localStorage` en nooit in een adres of aanvraag; een browsertest bekijkt alle aanvragen. Andere websites op `dalust.github.io` delen die opslag en kunnen de keuze dus lezen |
| Een vreemd bestand als keuze terugzetten | Hoogstens 10.000 bytes. Alleen waarden die op de pagina te kiezen zijn, worden overgenomen; de inhoud wordt nooit getoond |
| Onveilige links | Het schema staat alleen https toe naar vier officiële hosts: `www.tweedekamer.nl`, `zoek.officielebekendmakingen.nl`, `eur-lex.europa.eu` en, voor links naar gewijzigde regelingen, `wetten.overheid.nl`. `wetten.overheid.nl` staat niet op de lijst met hosts om bij op te halen: LexScope linkt er alleen naar |
| Formules in de CSV | Een cel die met `=`, `+`, `-` of `@` begint, krijgt een `'` ervoor |
| Opdrachten in logboeken of issues | Uitvoer is afgeschermd met `stop-commands`; meldingen staan als platte tekst in issues |
| Vervalste storingsissues | Alleen issues van `github-actions[bot]` met het juiste label en merkteken tellen |
| Overgenomen action of pakket | Actions staan vast op een commit-SHA, pakketten op een versie. Dependabot en een controle op nieuwe afhankelijkheden |
| Misbruik van een workflow | Geen rechten als uitgangspunt, per taak alleen wat nodig is. De taak die gegevens van buiten verwerkt, mag niets schrijven |
| Code uit een fork | Draait alleen in `controle.yml`, `codeql.yml` en `bronnen.yml`, zonder geheimen. `pull_request_target` wordt niet gebruikt |

De instellingen die je zelf op GitHub aanzet, staan in [OPERATIONS.md](OPERATIONS.md#eenmalig-instellen).
