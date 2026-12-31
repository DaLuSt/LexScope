# Architectuur

LexScope haalt één keer per dag wetgevingsgegevens op bij vier officiële bronnen, zet ze om naar dossiers, controleert ze en maakt er een statische website van. Er is geen server en geen database: alles draait in GitHub Actions en staat op GitHub Pages.

De keuzes zijn onderbouwd in het [bronnenonderzoek](docs/onderzoek/fase-1-bronnenonderzoek.md) en het [goedgekeurde architectuurvoorstel](docs/onderzoek/fase-2-architectuurvoorstel.md). De afspraken tussen de onderdelen staan in [docs/contracten.md](docs/contracten.md).

## Overzicht

```
Tweede Kamer ─┐
Staatsblad ───┤ connectors → normalize → history → validate ─┬─ goed ──→ dataset (JSON)
BWB ──────────┤  + ingest                                    └─ fout ──→ geen nieuwe dossiers
EU (Cellar) ──┘                                                              │
                                                 dataset (nieuw of vorige) ──┴→ site.build → HTML
```

## Onderdelen

| Onderdeel | Taak |
|---|---|
| `http.py` | Ophalen via https, alleen bij bekende hosts, met herhaling en een maximale omvang |
| `connectors/` | Eén module per bron; `sru.py` is gedeeld en `eerste_kamer.py` leest brieven bij de voorstellen van de Tweede Kamer. Een onverwachte structuur geeft een `SourceError` |
| `ingest.py` | De bronnen ophalen. Een fout bij één bron raakt de andere niet. De EU loopt naast de rest; het Staatsblad en de voorhang volgen op de Tweede Kamer, en het BWB op het Staatsblad |
| `model.py` | Het gegevensmodel: dossier, gebeurtenis, document, relatie, status en fasen |
| `normalize/` | Bronvelden omzetten naar dossiers. De status volgt uit gebeurtenissen |
| `normalize/texts.py` | Alle teksten die LexScope zelf in een dossier zet, met invulplekken. De namen van de fasen staan in `model.py` |
| `store/history.py` | Samenvoegen met de vorige versie en wijzigingen vastleggen |
| `store/files.py` | De dataset lezen en schrijven |
| `validate/` | JSON-schema (`schema.py`), wetgevingslogica (`rules.py`) en afwijkingen (`anomalies.py`) |
| `update.py` | De keten van ophalen tot opslaan, als opdracht |
| `site/` | Website, zoekindex en zoektekst maken (`build.py`, `figures.py`, `search.py`, `templates/`, `static/`) |
| `site/texts.py`, `site/keys.py` | De vaste teksten buiten de sjablonen, en een lijst van alle vaste teksten met hun plek |
| `site/english.py`, `site/engels.toml` | De goedgekeurde Engelse teksten, en de dossiers zoals de Engelse pagina's ze tonen |
| `site/exports.py` | RSS, JSON en CSV. `write_feeds` maakt de Engelse feeds |
| `site/sectors.py`, `site/sectoren.toml` | Sectoren afleiden uit officiële onderwerpen, met een vaste tabel |
| `site/size.py` | Meten hoeveel een bezoeker per pagina ophaalt, met een waarschuwing boven de grens in `config.toml` |
| `monitor/reachability.py` | Snelle controle of de bronnen met de verwachte structuur antwoorden |
| `monitor/dataset.py`, `monitor/links.py` | Wekelijkse controle van de opgeslagen dataset en van links naar de bronnen |
| `monitor/signals.py` | Signalen: wat een controle vond, en wat hersteld is |
| `monitor/incidents.py` | Storingsissues in GitHub, op basis van de signalen |

De keten draait op Python 3.13 met drie afhankelijkheden: Jinja2, jsonschema en urllib3. Die laatste hergebruikt verbindingen, want een run doet ruim tweeduizend aanvragen. De website gebruikt gewone JavaScript zonder framework of bundler.

## Bijwerken: van bron tot dataset

`python -m lexscope.update --data MAP` doet dit, in deze volgorde:

1. **Lezen** van de vorige dataset. Dossiers die al gevolgd worden, blijven meekomen als ze buiten de periode vallen.
2. **Ophalen** van alle bronnen, altijd volledig.
3. **Per bron beoordelen.** Een storing, een leeg antwoord of een te groot verschil met de vorige keer betekent: de vorige ruwe gegevens van die bron blijven gelden.
4. **Normaliseren** van alle bronnen samen, dus ook van de vorige gegevens van een bron die uitviel.
5. **Samenvoegen** met de vorige dossiers. Verdwenen dossiers blijven staan, met een teller.
6. **Valideren** van elk dossier en vergelijken met de vorige versie: fasen en titels over het geheel, verdwenen dossiers, vaststaande datums en Nederlandse omzettingen ook per type. Een fase die verandert doordat een bekende datum is bereikt, telt niet mee.
7. **Oorzaak zoeken** als er iets blokkeert. Lukt het met de vorige gegevens van precies één bron wel, dan gelden die en krijgt die bron de status `afwijking`.
8. **Opslaan**, alleen als niets blokkeert. Anders wordt alleen `bronnen.json` bijgewerkt.

De **voorhangzaken** van de Tweede Kamer staan hier los van. Het zijn geen dossiers, dus ze gaan niet door deze stappen: ze worden omgezet, gecontroleerd en meteen opgeslagen in `voorhang.json`. Een probleem met die lijst houdt de dossiers niet tegen, en een blokkade van de dossiers houdt de lijst niet tegen. Bij een probleem blijft de vorige lijst staan, met haar eigen datum.

De **uitvoeringsregels van de EU** werken op dezelfde manier, met `uitvoeringsregels.json`. Ze worden opgehaald na de EU-dossiers, omdat beide dezelfde dienst vragen. Is die niet bereikbaar, dan wordt de lijst overgeslagen en volgt er maar één melding.

De grenzen voor afwijkingen staan in [`config.toml`](config.toml). Een mens kan een nagekeken afwijking eenmalig accepteren met `--accept`.

## Opslag

`main` bevat alleen code. De dataset is een map met JSON-bestanden, op een aparte branch `data`:

| Pad | Inhoud |
|---|---|
| `dossiers/{nl,eu}/JJJJ.json` | Dossiers, per herkomst en jaar van de eerste bekende datum |
| `wijzigingen/JJJJ-MM.json` | Waargenomen wijzigingen per maand, met oude en nieuwe waarde en oorzaak |
| `ruw/{bron}.json` | Laatst goede ruwe gegevens per bron |
| `voorhang.json` | Voorhangzaken van de Tweede Kamer, met hun eigen toestand |
| `uitvoeringsregels.json` | Uitvoeringsregels van de EU die nog ingaan, met hun eigen toestand |
| `bronnen.json` | Toestand van elke bron, ook na een geblokkeerde run |
| `meta.json` | Moment van publicatie, begindatum, regelversie, aantal dossiers en vervangen dossier-ID's |

Elk bestand wordt eerst tijdelijk geschreven en dan hernoemd. Dat de bestanden sámen kloppen, wordt geborgd door één commit per run.

Drie datums blijven gescheiden: wanneer iets gebeurde (`date`), wanneer de bron het record wijzigde (`source_modified`) en wanneer LexScope het zag (`discovered`). `RULES_VERSION` maakt zichtbaar of een wijziging uit de bron komt of uit onze eigen regels. De versie staat ook per bron in `bronnen.json`, want een bron kan uitvallen op de dag dat de regels veranderen.

Velden met namen van personen worden niet opgevraagd en dus ook niet in `ruw/` bewaard. Een naam kan wel voorkomen in de officiële titel van een Kamerstuk, zoals "Brief van het lid …". Van een brief van de Eerste Kamer wordt alleen de uitkomst bewaard (`Uitkomst` bij het document; `null` als die niet te lezen is), niet de brief met handtekening. Zo hoeft geen brief twee keer te worden opgehaald. Een mislukte brief houdt de bron niet tegen en komt de volgende run weer aan de beurt.

Is geen brief te lezen, dan staat bij het wetsvoorstel in `ruw/` ook `Handelingen`: per stuk van de Eerste Kamer het nummer, de datum, het adres en de uitkomst (`null` als er geen vaste zin is). De tekst zelf, met namen van leden, wordt niet bewaard.

In `ruw/officiele-publicaties.json` staat `earlier` bij een publicatie van vóór de begindatum. Die is alleen opgehaald omdat ze het dossiernummer van een gevolgd voorstel noemt ([SOURCES.md](SOURCES.md)).

`ruw/bwb.json` bevat per gewijzigde regeling ook de citeertitel en haar status (`titles`). Die komen uit hetzelfde bestand als de ingangsdatums en kosten geen extra aanvragen. Ontbreekt een titel, dan toont de relatie het BWB-nummer. Van een regeling die een publicatie invoert, staat er ook de eerste versie van de wettelijke grondslag (`grounds`): de dag waarop die verscheen, de publicaties die de regeling op die dag wijzigden, en per BWB-nummer de naam.

`ruw/eu-cellar.json` bevat per handeling de CELEX-nummers die ze wijzigt (`amends`) en één lijst met de Nederlandse titels daarvan (`amended`). Alleen titels die nog ontbreken, worden opgehaald. Lukt dat niet, dan gaat de bron gewoon door.

In hetzelfde bestand staan ook de Engelse titels van die handelingen (`amended_en`) en de Engelse namen bij codes (`labels_en`), zoals `event/PUB_OJ` en `eurovoc/4658`. De trefwoorden zijn alleen die uit `site/sectoren.toml`. Dit is een aanvulling voor een Engelse website: alleen `site/english.py` leest haar. De dossiers en de Nederlandse website gebruiken haar niet. Ze wordt na het Nederlands opgehaald, alleen voor wat nog ontbreekt, met hoogstens één nieuwe poging per vraag en zonder lange pauzes. Mislukt dat of komt er maar een deel, dan blijft bewaard wat er al was, en vraagt de volgende run de rest. Wie deze velden leest, moet er dus op rekenen dat een naam of het hele veld ontbreekt.

De adviezen van de Raad van State staan in `ruw/` bij de Staatsbladpublicatie waar ze bij horen (`advice_documents`). Lukt het ophalen niet, dan blijven de vorige staan en gaat het Staatsblad gewoon door. Ontbreekt het veld, dan is er nog nooit gezocht.

## Als er iets misgaat

| Situatie | Dossiers | Bronstatus | Website |
|---|---|---|---|
| Eén bron valt uit | Vorige gegevens van die bron, andere bronnen gaan door | `storing` | Bijgewerkt, met melding op het dashboard |
| Bron levert leeg of sterk afwijkend antwoord | Als hierboven | `afwijking` | Als hierboven |
| Fout, ongeldig dossier of te veel gewijzigde dossiers door één bron | Vorige gegevens van die bron, andere bronnen gaan door | `afwijking` | Bijgewerkt, met melding op het dashboard |
| Hetzelfde, maar niet aan één bron toe te schrijven | Niets opgeslagen | Wel bijgewerkt | Laatst goede versie, met de nieuwe bronstatus |
| Voorhangzaken vallen uit of wijken sterk af | Bijgewerkt | Niet in `bronnen.json`, wel in `voorhang.json` | Bijgewerkt; de vorige lijst blijft staan |
| Allereerste run mist een bron | Niets opgeslagen | Wel bijgewerkt | Geen |
| Programmafout buiten de verwerking | Niets opgeslagen | Niet bijgewerkt | Ongewijzigd |

Een ongeldig dossier dat al in de bron ontbreekt, blokkeert niet; anders zou één verouderd dossier alle andere tegenhouden. Hetzelfde geldt voor een officieel nummer dat zo'n dossier deelt met een ander.

## Website

`python -m lexscope.site.build --data MAP --out MAP` leest alleen de dataset en gebruikt geen netwerk. "Vandaag" is de dag waarop de dataset is opgeslagen, zodat cijfers en gegevens bij elkaar horen.

| Pagina | Inhoud | Zonder JavaScript |
|---|---|---|
| `index.html` | Kerncijfers, recente ontwikkelingen, binnenkort van kracht, fasen, vergelijking NL en EU | Volledig |
| `nieuw.html` | Ontwikkelingen van 7 dagen en nieuwe dossiers van 30 dagen | Volledig |
| `tijdlijn.html` | Mijlpalen per jaar, maand en dag, met lijst | Verwijst naar andere pagina's |
| `dossiers.html` | Zoeken en filteren; de keuze staat in de URL | Verwijst naar `alle-dossiers.html` |
| `alle-dossiers.html`, `alle-dossiers-{jaar}.html` | Eén lijst met alle dossiers; de oudere, afgeronde per jaar op een eigen pagina | Volledig |
| `dossier/{id}.html` | Eén dossier, of een verwijzing als het in een ander dossier is opgegaan | Volledig |
| `regeling/{nummer}.html` | De dossiers die één regeling wijzigen, intrekken of als grondslag noemen, op ingangsdatum. Alleen bij twee of meer dossiers | Volledig |
| `omzetting.html` | Vastgestelde EU-richtlijnen met uiterste datum en de Nederlandse meldingen | Volledig |
| `mijn.html` | Recente ontwikkelingen, komende datums en actieve dossiers bij een eigen keuze, die in de browser blijft | Uitleg |
| `sectoren.html` | Hoe LexScope een sector bepaalt, en per sector de aantallen, onderwerpen en feed | Volledig |
| `voorhang.html` | Voorhangzaken van de Tweede Kamer, los van de dossiers | Volledig |
| `uitvoeringsregels.html` | Uitvoeringsregels van de EU die nog ingaan, los van de dossiers | Volledig |
| `over.html` | Afbakening, werkwijze, bronnen, licenties en privacy | Volledig |
| `bronnen.html` | Toestand per bron | Volledig, behalve de melding dat de controle zelf stilligt |
| `404.html` | Foutpagina voor elk onbekend adres, met links naar zoeken en het dashboard | Volledig |

De browser haalt alleen `zoekindex.json` en `tijdlijn.json` van dezelfde website op. Oudere, afgeronde dossiers staan in eigen bestanden, die pas komen als iemand erom vraagt. Daar komt op Dossiers `zoektekst.json` bij als iemand zoekt, en `export/dossiers.csv` als iemand een selectie downloadt. Links zijn relatief, zodat de site onder elk basispad werkt. Alleen RSS en exports krijgen volledige adressen, en `404.html` krijgt links met het basispad. Het adres staat op één plek: `site/address.py`.

Elke pagina is er twee keer: in het Nederlands, en in het Engels onder `en/` met dezelfde bestandsnaam. Alleen `404.html` en `export/` staan er één keer. Elke vaste tekst op de pagina's gaat bij het bouwen langs één functie, `translate`. In het Nederlands geeft die de tekst zelf terug, in het Engels de goedgekeurde vertaling. De scripts krijgen hun teksten uit `static/teksten-*.js`, één per pagina en één gedeeld. Die maakt de build. Gegevens uit de bronnen en de vaste zinnen in de dossiers gaan er niet langs; daarvoor zorgt `english.localize`. De exports zijn alleen Nederlands.

## Workflows

| Workflow | Wanneer | Taak |
|---|---|---|
| `controle.yml` | Elk pull request en elke push naar `main` | Codestijl, tests, browsertests en controle van nieuwe afhankelijkheden |
| `bronnen.yml` | Handmatig, en bij wijzigingen aan de koppelingen | Bereikbaarheid en contracttests tegen de echte bronnen |
| `dagelijks.yml` | Elke nacht en handmatig | Bijwerken, opslaan op `data`, website bouwen en publiceren |
| `wekelijks.yml` | Zondag en handmatig | Contracttests, opgeslagen dataset en bronlinks nakijken |
| `codeql.yml` | Pull request, push naar `main` en wekelijks | Beveiligingsanalyse |

### Dagelijkse keten

Bijwerken, bouwen en publiceren gebeuren in één workflow, omdat een push met `GITHUB_TOKEN` geen andere workflow start. Elke taak krijgt alleen de rechten die ze nodig heeft:

```
verwerken ──────→ opslaan ─────────→ publiceren ───────→ storingen
contents: read    contents: write    pages, id-token     issues: write
bijwerken+bouwen  commit op `data`   GitHub Pages        draait ook na een fout
```

- De taak die gegevens van buiten verwerkt, heeft geen schrijfrechten. De taak die schrijft, voert geen Python of pakketten uit.
- De website wordt pas gepubliceerd als de dataset op `data` staat. Elke versie van de site is zo te herleiden tot een commit.
- Een nieuwe commit volgt altijd op de versie die is verwerkt. Is `data` intussen veranderd, dan mislukt de push en blijft alles zoals het was.
- Een geblokkeerde run doorloopt dezelfde keten: `bronnen.json` en de twee lijsten naast de dossiers komen op `data` en de site wordt opnieuw gemaakt uit de laatst goede dossiers.
- Per probleem is er hoogstens één open issue met label `storing`. Het wordt bijgewerkt zolang het duurt en gesloten bij herstel. Ook een mislukte workflow krijgt zo'n issue.
- Er draait één publicatie tegelijk; een lopende run wordt niet afgebroken.

## Beveiliging

- Ophalen kan alleen via https bij hosts op een vaste lijst, ook na een doorverwijzing. XML met een DTD wordt geweigerd.
- Links in dossiers moeten volgens het schema naar drie bekende officiële hosts wijzen.
- Sjablonen escapen alle tekst automatisch; JavaScript zet brontekst alleen neer als tekst.
- Cellen in de CSV-export kunnen geen formule worden.
- Een Content-Security-Policy staat alleen eigen scripts, stijlen en gegevens toe. Er zijn geen cookies, geen bezoekmeting en geen externe bestanden.
- Actions staan vast op een commit. Workflows hebben alleen leesrechten, behalve de taken die opslaan, publiceren of storingsissues bijwerken; die draaien alleen vanaf `main` en nooit voor code uit een fork. CodeQL mag daarnaast alleen zijn eigen meldingen schrijven.
- `checkout` bewaart geen token, behalve in de taak die naar `data` schrijft.
- Gegevens van buiten komen niet in een shellopdracht. Uitvoer waar brontekst in kan staan, leest GitHub niet als workflowopdracht (`.github/afgeschermd.sh`).
- Foutmeldingen van bronnen staan in issues als platte tekst. Alleen issues van de eigen workflow worden bijgewerkt of gesloten.
- CodeQL onderzoekt de code en Dependabot stelt updates voor. Bij elk pull request bekijkt een controle of nieuwe afhankelijkheden een bekend lek hebben. Die ziet alleen wat GitHub herkent, in elk geval Actions; of ze de Python-pakketten in `pyproject.toml` ziet, is niet vastgesteld.

Er zijn geen geheimen nodig: alle bronnen zijn openbaar en GitHub levert per run een tijdelijk token.

## Tests

- **Eenheid en keten:** `pytest`, zonder netwerk, met vastgelegde echte bronantwoorden in `tests/fixtures`.
- **Browser:** `pytest -m browser`, met Playwright en axe-core. Op GitHub draait die reeks in Chromium, Firefox en WebKit. `tests/test_browser_support.py` bewaakt welke browserversies minimaal werken. Een test op omvang bewaakt hoeveel een pagina ophaalt; de grenzen staan als `BUDGET` in `tests/browser/test_pages.py`. Die test gebruikt proefgegevens en ziet de groei van de echte dataset niet.
- **Contract:** `pytest -m live`, tegen de echte bronnen. Staat los van `controle.yml`, zodat een storing bij een bron geen ander werk tegenhoudt.
