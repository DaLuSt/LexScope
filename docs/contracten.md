# Contracten tussen Backend en Frontend

Dit document legt vast wat Backend en Frontend van elkaar mogen verwachten, zodat ze los van elkaar kunnen werken. De [architectuur](../ARCHITECTURE.md) beschrijft het geheel.

- **Bestaand** is nagekeken in de code. **Nieuw** moet nog gemaakt worden, precies zoals hier staat.
- Wil je van een contract afwijken, meld dat dan eerst. Pas het niet eenzijdig aan.

## 1. Eigendom van bestanden

| Bestanden | Eigenaar |
|---|---|
| `src/lexscope/site/templates/**`, `site/static/**`, `site/build.py`, `site/figures.py`, `site/search.py`, `site/texts.py`, `site/keys.py` | Frontend |
| `tests/test_site.py`, `tests/test_texts.py`, `tests/browser/**` | Frontend |
| `src/lexscope/{update,config,ingest,http,xmltools}.py`, `store/`, `monitor/`, `validate/`, `connectors/`, `normalize/` | Backend |
| `src/lexscope/site/exports.py`, `site/english.py`, `tests/test_exports.py`, `tests/test_english.py` | Backend |
| Overige `tests/test_*.py`, `tests/live/**`, `tests/fixtures/**` | Backend |
| `.github/**`, `pyproject.toml`, `config.toml`, `README.md` | Backend |
| `ARCHITECTURE.md` | Backend, alleen om *(gepland)* weg te halen zodra iets bestaat |
| `src/lexscope/model.py`, `tests/conftest.py`, `site/__init__.py` | Niemand; wijzigen na overleg |
| `ROADMAP.md`, `docs/**` | Coördinator |

- Heeft Frontend iets nodig in een bestand van Backend, bijvoorbeeld een zin in de README, dan staat dat in het eindverslag en verwerkt Backend of de coördinator het.
- `pyproject.toml` neemt alle bestanden direct in `static/` en `templates/` mee. Maak daar dus geen submappen.
- Een nieuwe afhankelijkheid voor de keten of de website komt er alleen met een goede reden in de pull request.

**Bevroren voor de ander.** Deze namen en betekenissen blijven gelijk, omdat de andere kant ze gebruikt:

- `files.read(root) -> Dataset` met `records`, `raw`, `sources`, `meta`, `voorhang` en `eu_rules`; `files.Dataset`.
- `build(dataset, out, languages=LANGUAGES) -> None`, `short_title(record) -> str` en `figures.started`, `figures.published`, `figures.next_start`.
- De constanten in `lexscope.normalize`, en `run(root, raw, *, days, failing, accept)` in `tests/test_update.py`.

## 2. Volgorde

| Stap | Wie | Inhoud | Hangt af van |
|---|---|---|---|
| F1 | Frontend | PR 6 afmaken | – |
| B1 | Backend | PR 7: veranderingen aan `update`, workflows, wekelijkse controles | – |
| B2 | Backend | PR 8: `exports.py` met tests | – |
| F2 | Frontend | PR 9: pagina `bronnen.html` | – |
| B3 | Backend | PR 9: storingsissues, CodeQL, Dependabot | B1 |
| K | Frontend of coördinator | Koppeling van de exports, zie 3.6 | F1 en B2 samengevoegd |

F1 en F2 zijn aparte commits, net als B1, B2 en B3, zodat ze los in een pull request passen. Elke commit slaagt zelfstandig voor `ruff` en `pytest`. Eén uitzondering: op de startcommit faalt `test_interne_links_bestaan` al, omdat die test links met een `?` niet kent. F1 lost dat op.

## 3. Exports (nieuw, `site/exports.py`)

### 3.1 Aanroep

```python
from lexscope.site.address import SITE_URL  # "https://dalust.github.io/LexScope/"

def write(
    out: Path,
    dataset: Dataset,
    *,
    moment: datetime,                       # met tijdzone Europe/Amsterdam
    short_title: Callable[[dict], str],
    sectors: dict[str, list[Assignment]],   # per dossier-ID, zie 4.5
    base_url: str = SITE_URL,               # eindigt op "/"
) -> None:
```

- `out` bestaat al en is leeg wat exports betreft. `write` maakt zelf `out/export/` en `out/rss/`.
- "Vandaag" is `moment.date()`. De functie leest geen klok, netwerk of omgeving; dezelfde invoer geeft byte voor byte dezelfde uitvoer.
- `exports.py` importeert niets uit `build.py`, want dat zou een kring geven. Importeren uit `figures.py` mag.
- `dataset` wordt niet gewijzigd. Volledige adressen worden altijd `base_url + pad`.

| Bestand | Inhoud | Omvang met de proefdataset |
|---|---|---|
| `rss.xml` | Alle ontwikkelingen van de afgelopen 30 dagen | circa 0,5 MB, 719 items |
| `rss/{sleutel}.xml` | Dezelfde ontwikkelingen, per sector | 18 bestanden, samen 0,6 MB; de grootste 118 kB |
| `export/dossiers.json` | Alle dossiers, volledig ([behalve dossiers die 15 jaar stilstaan](#510-dossiers-die-al-15-jaar-stilstaan)) | circa 6 MB |
| `export/dossiers.csv` | Alle dossiers, één regel per dossier ([behalve dossiers die 15 jaar stilstaan](#510-dossiers-die-al-15-jaar-stilstaan)) | klein |

Alles is UTF-8. Deze paden veranderen niet meer na publicatie.

**Begrotingswetten** staan wel in `export/dossiers.json` en `export/dossiers.csv`, herkenbaar aan `kind` en `type` `begrotingswet`. Ze staan niet in `rss.xml` en de feeds per sector. Zie [4.7](#47-begrotingswetten).

### 3.2 RSS

RSS 2.0, gemaakt met `xml.etree.ElementTree`.

**Kanaal:** `title` "LexScope: ontwikkelingen in wetgeving", `link` = `base_url`, `description`, `language` `nl`, `lastBuildDate` = `moment`, `ttl` 1440, `copyright` (tekst uit 3.5) en `atom:link` met `rel="self"` naar `base_url + "rss.xml"`.

**Selectie:** gebeurtenissen met `date_status == "vastgesteld"` en een `date` van 30 dagen terug tot en met vandaag. Dat is dezelfde periode als "Recente ontwikkelingen" op het dashboard. Toekomstige en verwachte datums horen er niet in; een ingangsdatum verschijnt op de dag zelf. Er is geen maximum aantal items.

**Item:** één per combinatie van dossier, `kind` en `date`. Hebben meerdere gebeurtenissen die combinatie, dan worden hun labels samengevoegd met " · ".

| Element | Waarde |
|---|---|
| `title` | `{labels}: {short_title(record)}` |
| `link` | `{base_url}dossier/{id}.html` |
| `guid` | `tag:dalust.github.io,2026:LexScope/{id}/{kind}/{date}`, met `isPermaLink="false"` |
| `pubDate` | De officiële datum, 00:00 uur Nederlandse tijd, in RFC 822-vorm |
| `description` | Labels, soort, herkomst, huidige fase en een link naar de officiële bron, als HTML |

Volgorde: datum aflopend, daarna dossier-ID en `kind` aflopend.

- **Stabiel:** `guid` hangt niet af van titel, label, `base_url` of volgorde. De vaste tekst `tag:…LexScope/` verandert nooit, ook niet als de site verhuist.
- **Bekende beperking:** gaat een dossier op in een ander dossier, dan verschijnen zijn recente gebeurtenissen eenmalig opnieuw onder het nieuwe ID.
- **Veilig:** tekens die XML 1.0 verbiedt, gaan eruit. `description` is HTML, dus elke waarde gaat eerst door `html.escape`; daarna escapet ElementTree het geheel.

**Feed per sector** (`rss/{sleutel}.xml`, zoals `rss/zorg.xml`). De sleutel is die uit `sectoren.toml`.

- **Zelfde berichten:** elk bericht is gelijk aan dat in `rss.xml`, met dezelfde `guid`, periode en volgorde. Een dossier met meer sectoren staat in meer feeds. Feedlezers die de `guid` over feeds heen vergelijken, tonen het dan één keer.
- **Welke feeds bestaan:** elke sector met minstens één dossier dat geen begrotingswet is, heeft een feed, ook als er in de periode geen berichten zijn. Anders verdwijnt in een rustige maand een adres waarop iemand geabonneerd is. In Python: een sector heeft een feed als `sum(sector["counts"].values()) > 0` in `overview()["sectors"]` (zie [4.5](#45-sectoren)). Link alleen naar die feeds.
- **Kanaal:** `title` is "LexScope: ontwikkelingen in wetgeving ({naam})" en `atom:link` wijst naar de feed zelf. `description` noemt de sector, en zegt dat het een indeling van LexScope is en dat de feed niet volledig is. De rest is gelijk aan `rss.xml`.
- **Niet volledig:** een dossier zonder sector staat alleen in `rss.xml`. In de gegevens van 25 december 2026 gold dat voor alle 246 lopende Nederlandse voorstellen. Zeg dit ook bij de link.
- **Vast adres:** een sleutel in `sectoren.toml` hernoemen of weghalen breekt de feed. Dat vraagt eerst een oplossing voor abonnees. Een andere naam bij dezelfde sleutel kan wel.

**Engelse feeds** (`en/rss.xml` en `en/rss/{sleutel}.xml`). Alleen de feeds zijn er in het Engels; JSON en CSV niet.

```python
def write_feeds(
    out: Path,                              # de map `en`, die al bestaat
    records: list[dict],                    # Engelse dossiers, zie 5.6
    *,
    moment: datetime,
    short_title: Callable[[dict], str],
    sectors: dict[str, list[Assignment]],   # bepaald op de Nederlandse dossiers
    translate: Translate,
) -> None:
```

- **Zelfde berichten:** selectie, volgorde, periode en sleutels zijn gelijk aan die van de Nederlandse feeds.
- **`guid`:** `tag:dalust.github.io,2026:LexScope/en/{id}/{kind}/{date}`. Ook deze vorm verandert nooit. Hij verschilt van de Nederlandse, zodat iemand met beide feeds beide berichten ziet.
- **Kanaal:** `language` is `en`, en alle adressen beginnen met `SITE_URL + "en/"`.
- **Niet alles is Engels:** de titel van een Nederlands dossier blijft Nederlands. RSS kan de taal niet per bericht aangeven.
- De soort staat voluit, zoals `Order in council`. In de Nederlandse feeds staat de waarde uit de gegevens, zoals `amvb`; die blijft zo.

### 3.3 JSON

Compact, `ensure_ascii=False`:

```json
{
  "name": "LexScope",
  "homepage": "https://dalust.github.io/LexScope/",
  "generated": "2026-12-24T19:40:07+00:00",
  "since": "2024-12-24",
  "count": 1312,
  "disclaimer": "…",
  "sectors_note": "De sectoren zijn een indeling van LexScope …",
  "licences": [{"applies_to": "nl", "name": "CC0 1.0", "url": "…", "attribution": "…"}],
  "dossiers": []
}
```

- `generated` en `since` komen uit `dataset.meta`. `licences` heeft een regel voor `nl` en een voor `eu`.
- Elk dossier bevat alle velden van het opgeslagen dossier volgens `validate/schema.py`, plus `page` met het volledige adres op LexScope. Daarbij komt `sectors`: per sector `key`, `name` en `reasons` (zie [4.5](#45-sectoren)).
- Volgorde: op ID.

### 3.4 CSV

UTF-8 met BOM, scheidingsteken `;`, regeleinde CRLF, gemaakt met de module `csv`. Zo opent het bestand goed in Excel met Nederlandse instellingen. Volgorde: op ID. Kolommen, in deze volgorde:

| Kolom | Waarde |
|---|---|
| `id`, `herkomst`, `type`, `titel`, `taal` | `id`, `origin`, `kind`, `title`, `language` |
| `korte_titel` | `short_title(record)` |
| `fase`, `fase_sinds`, `fase_toelichting` | `status.phase`, `status.date`, `status.uncertainty` |
| `kwaliteit` | `quality` |
| `begonnen`, `gepubliceerd`, `volgende_ingangsdatum` | `figures.started`, `figures.published`, `figures.next_start` |
| `omzettingstermijnen` | `transposition_deadlines` |
| `kamerstuk`, `zaak`, `staatsblad`, `bwb`, `procedure`, `com`, `celex` | `identifiers[…]` |
| `verantwoordelijk` | `responsible` |
| `laatste_wijziging` | `last_changed` |
| `bron`, `lexscope` | `url`, volledig adres van de dossierpagina |
| `licentie` | `CC0 1.0` bij `nl`, `CC BY 4.0, © Europese Unie` bij `eu` |
| `sector_volgens_lexscope` | Namen van de sectoren, zie [4.5](#45-sectoren). Achteraan, zodat bestaande kolommen op hun plek blijven |
| `sector_volgt_uit` | De officiële onderwerpen en trefwoorden waaruit die sectoren volgen, elk één keer |

- Meerdere waarden in één cel worden gescheiden door ` | `. Onbekend is een lege cel. Datums zijn `JJJJ-MM-DD`.
- **Formules:** voeg in elke cel eerst witruimte samen tot één spatie. Begint de cel dan met `=`, `+`, `-`, `@` of de brede varianten `＝`, `＋`, `－`, `＠`, zet er dan een `'` voor. Dit geldt voor elke kolom, ook als de bron nu geen zulke waarden heeft.

**Selectie downloaden.** Op `dossiers.html` maakt `static/exporteer.js` een CSV van precies de getoonde dossiers, `lexscope-selectie-{peildatum}.csv`. Het script haalt daarvoor pas na een klik `export/dossiers.csv` op.

- De regels zijn ongewijzigd overgenomen, in de getoonde volgorde. Kolommen, BOM, regeleinden en de regel voor formules volgen dus vanzelf uit `exports.py`. Achteraan komt één kolom: `peildatum`, de dag van `moment`.
- Regels worden gescheiden met oog voor aanhalingstekens. De eerste kolom blijft `id`.
- `dossiers.html` noemt het kenmerk van `dossiers.csv` en, in het adres, dat van `zoekindex.json` en `zoektekst.json` (zie [5](#5-adressen-en-links)). Dat laatste telt alleen bij een selectie met een zoekvraag. Doen [oudere dossiers](#59-oudere-afgeronde-dossiers) mee, dan tellen hun bestanden net zo. Komt er één niet overeen met wat de browser kreeg, of ontbreekt een dossier uit de selectie, dan horen de pagina, haar gegevens en het bestand niet bij dezelfde publicatie. Er komt dan geen bestand, maar een melding met een knop om de pagina opnieuw te laden.

### 3.5 Licentie en bronvermelding

> Nederlandse gegevens: CC0 1.0. EU-inhoud: © Europese Unie, CC BY 4.0. Samengevoegd en bewerkt door LexScope. Geen officiële publicatie.

Deze tekst staat in RSS (`copyright`) en komt inhoudelijk terug in JSON (`licences`, `disclaimer`) en CSV (`licentie`). Licentieadressen: `https://creativecommons.org/publicdomain/zero/1.0/` en `https://creativecommons.org/licenses/by/4.0/`.

### 3.6 Koppeling in de website (stap K)

Frontend linkt pas naar de exports als `exports.py` op dezelfde branch staat. Tot die tijd staat er geen link en geen aankondiging. De koppeling is één commit met alleen:

1. `build.py`: `from lexscope.site import exports, figures, search`, en in `build()`, voordat de pagina's worden geschreven (zie 3.4):
   `exports.write(out, dataset, moment=moment, short_title=short_title)`
2. `basis.html`, in `<head>`:
   `<link rel="alternate" type="application/rss+xml" title="LexScope: ontwikkelingen in wetgeving" href="{{ root }}rss.xml">`
3. `nieuw.html`: een zichtbare link naar `rss.xml`.
4. `over.html`, onder "Bronnen": een kop "Gegevens hergebruiken" met links naar RSS, CSV en JSON, en de vermelding dat de CSV `;` als scheidingsteken heeft. De licentietekst staat er direct bij.
5. `tests/test_site.py`: de drie bestanden bestaan na `build()`.

### 3.7 Agenda

`agenda.ics` en `en/agenda.ics`: iCalendar (RFC 5545), gemaakt door `site/agenda.py`. De feeds en de agenda gebruiken dezelfde `Edition`.

- **Welke datums:** de soorten `in-werking`, `toepassing` en `omzettingstermijn` vanaf vandaag, zonder begrotingswetten. Vandaag telt mee, anders verdwijnt een afspraak op de dag zelf.
- **`dossier/{id}.ics`** heeft elke komende datum van één dossier, ook een vergadering. Het bestand bestaat alleen zolang er zo'n datum is, en de dossierpagina linkt er alleen dan naar. Het is dus geen vast adres.
- **Eén afspraak** per dossier, soort en dag. Ze duurt de hele dag en toont niemand als bezet. Zijn alle stappen van die dag verwacht, dan begint de naam met "Verwacht:" en is `STATUS` `TENTATIVE`.
- **`UID`:** de vaste tekst van de `guid` in RSS, dan `{id}/{kind}/{volgnummer}`. Het volgnummer telt alle datums van die soort bij het dossier, ook de voorbije. Zo houdt een afspraak haar `UID` als de datum verschuift. Komt er een eerdere datum bij, dan schuiven de nummers op. Een abonnement haalt altijd alles op en klopt dan weer.
- **Veilig:** tekst uit een bron kan geen regel of eigenschap toevoegen (`_text`).
- **De twee adressen en de vorm van `UID` veranderen nooit.** Mensen abonneren zich erop.

## 4. Toestand van de bronnen (`bronnen.json`)

Een object met de sleutels `tweede-kamer`, `officiele-publicaties`, `bwb` en `eu-cellar`, in die volgorde. In Python is dit `dataset.sources`.

| Veld | Betekenis |
|---|---|
| `name`, `url`, `content` | Naam, website en inhoud van de bron |
| `status` | `in orde`, `storing`, `afwijking` of **nieuw** `overgeslagen` |
| `last_attempt` | Moment van de laatste run, ook als die mislukte |
| `last_success` | Laatste keer dat de bron bruikbaar antwoordde, of `null` |
| `last_structure_check` | Laatste keer dat het antwoord de verwachte structuur had, of `null` |
| `last_error` | `null` of `{"time", "kind", "message"}`. Blijft na herstel staan als laatste storing |
| `failures` | Aantal runs op rij zonder nieuwe bruikbare gegevens |
| `records` | Aantal records bij `last_success` |
| `data_from` | **Nieuw.** Moment waarop de nu gebruikte gegevens zijn opgehaald, of `null` |
| `rules_version` | Regelversie waarmee die gegevens zijn opgehaald. Kan lager zijn dan die in `meta.json`, en ontbreekt in een oudere dataset. Alleen voor de verwerking, niet om te tonen |

Tijdstippen zijn ISO 8601 in UTC, op de seconde.

**Nieuw voor Backend**

- `data_from` is het moment van de run waarvan de gegevens echt zijn opgeslagen. Bij een geblokkeerde run of een bron zonder nieuwe gegevens houdt het zijn vorige waarde. Ontbreekt het in een oudere dataset, neem dan de vorige `last_success`. Dit is nodig omdat `last_success` ook bij een geblokkeerde run vooruitgaat.
- `afwijking` geldt ook als de verwerking alleen lukt met de vorige gegevens van precies één bron. `last_success`, `last_structure_check`, `records` en `data_from` blijven dan zoals ze waren.
- `overgeslagen` geldt als het BWB niet is opgehaald omdat het Staatsblad uitviel. `Outcome` krijgt daarvoor `skipped: bool = False`. De andere velden werken als bij een storing.

**Afleiden door Frontend**

- *Laatste run niet opgeslagen:* het grootste `last_attempt` is later dan `meta["generated"]`. Bij een geslaagde run zijn ze gelijk.
- Gebruik `source.get("data_from") or source["last_success"]`, zodat de pagina ook met een oudere dataset werkt.

### 4.1 Statuspagina (nieuw, `bronnen.html`)

Menunaam "Bronnen", tussen "Omzetting" en "Over LexScope". De pagina toont:

- wanneer de laatste run was en van wanneer de getoonde dossiers zijn;
- bij een niet opgeslagen run: een melding dat de vorige versie zichtbaar blijft. Deze melding staat ook op `index.html`;
- per bron: naam met link, inhoud, status in woorden, laatste poging, laatste succes, datum van de gebruikte gegevens, laatste structuurcontrole en aantal records;
- de laatste fout met datum. Bij status `in orde` heet die "Laatste storing", zodat die niet actueel lijkt.

`last_error.message` is tekst van buiten: alleen tonen via autoescaping.

Een statische pagina merkt niet dat de dagelijkse run zelf stilligt. Daarom toont `static/bronnen.js` een verborgen melding als de laatste run langer dan 48 uur geleden is. Zonder JavaScript blijft de datum zichtbaar.

### 4.2 Voorhangzaken (`voorhang.json`)

Zaken van de Tweede Kamer met een gevuld veld `Voorhang`: voorhang en nahang, zonder verdragen. Lezen kan met `dataset.voorhang`, dat `files.read(root)` vult, of los met `files.read_voorhang(root) -> dict`.

```json
{
  "status": "in orde",
  "last_attempt": "2026-12-25T04:00:00+00:00",
  "data_from": "2026-12-25T04:00:00+00:00",
  "last_error": null,
  "items": [
    {
      "id": "2025Z12170",
      "subject": "Ontwerpbesluit tot wijziging van het Besluit kinderopvangtoeslag in verband met …",
      "article": "Artikel 3.4 van de Wet kinderopvang (lichte voorhang)",
      "date": "2025-06-13",
      "end_date": "2025-07-11",
      "url": "https://www.tweedekamer.nl/kamerstukken/detail?id=2025D27800&did=2025D27800"
    }
  ]
}
```

| Veld | Betekenis |
|---|---|
| `status` | `in orde`, `storing` of `afwijking` |
| `last_attempt` | Moment van de laatste run |
| `data_from` | Moment waarop `items` is opgehaald, of `null` als dat nog nooit lukte |
| `last_error` | `null` of `{"time", "kind", "message"}`. Blijft na herstel staan, net als bij een bron |
| `items` | De zaken, nieuwste brief eerst. De velden staan in [DATA_MODEL.md](../DATA_MODEL.md#voorhangzaak) |

- **Nog nooit opgehaald:** `dataset.voorhang` is `{}` (een oudere dataset), of `data_from` is `null`. Toon dan geen lege lijst, want die zou zeggen dat er niets voorligt.
- **Eigen datum:** toon bij de lijst altijd `data_from`, niet `meta["generated"]`. Bij een storing blijft de vorige lijst staan, en bij geblokkeerde dossiers is de lijst juist nieuwer.
- **Lopend of voorbij:** de lijst bevat alle zaken sinds de begindatum. Of een termijn nog loopt, volgt uit `end_date` en de dag van `data_from`. Op 25 december 2026 liepen er 8 van de 250.
- `end_date` is `null` als de bron er geen geeft. Zeg dan dat de einddatum onbekend is; reken er geen uit.
- Noem een zaak voorhang en geen AMvB, en leg geen verband met een dossier. De bron doet dat ook niet.
- De lijst telt niet mee in cijfers, exports en de zoekindex, en staat niet in `bronnen.json`.
- `last_error.message` is tekst van buiten: alleen tonen via autoescaping.

### 4.3 Wijzigingsrelaties (`relations`)

De relaties `wijzigt` en `trekt-in` zeggen welke bestaande regeling een publicatie raakt:

```json
{
  "kind": "wijzigt",
  "target": "BWBR0002471",
  "source": "bwb",
  "url": "https://wetten.overheid.nl/BWBR0002471",
  "note": "Wet op de loonbelasting 1964"
}
```

| Veld | Nederland | EU |
|---|---|---|
| `kind` | `wijzigt` of `trekt-in` | alleen `wijzigt` |
| `target` | BWB-nummer | CELEX-nummer |
| `source` | `bwb` | `eu-cellar` |
| `url` | `https://wetten.overheid.nl/{BWB-nummer}` | De handeling op EUR-Lex |
| `note` | Citeertitel | Officiële Nederlandse titel, gemiddeld 261 tekens |

- **`note` is nooit leeg.** Geeft de bron geen bruikbare titel, dan is `note` gelijk aan `target`. Toon het nummer dan één keer.
- **Redactionele titel.** Heeft een Nederlandse regeling geen officiële citeertitel, dan geeft het BWB er zelf een. Zo'n titel eindigt altijd op ` (redactionele titel)`. Laat dat staan.
- **"Wijzigt" zegt niet dat de wijziging al geldt.** Dat hangt af van de ingangsdatums in de gebeurtenissen, en die kunnen per regeling verschillen. Schrijf dus niet "gewijzigd". Hetzelfde geldt voor `trekt-in`.
- **Bij de EU kan het ook een rectificatie zijn,** soms van maar één taalversie. "Wijzigt" betekent daar "wijzigt of verbetert de tekst van".
- **Ontbreekt een relatie, dan is niet zeker dat er geen is.** Van de EU ontbreekt "trekt in" altijd: de bron noemt daar ook oude wijzigingen ([onderzoek](onderzoek/fase-4-wijzigingsrelaties.md)).
- **Eigen regeling.** Een regeling die door dezelfde publicatie is ingevoerd, staat er niet bij.
- **Alleen wat de publicatie zelf doet.** Geen relatie, geen nummer in `identifiers["bwb"]` en geen datum van inwerkingtreding volgt uit:
  - een publicatie die de bron alleen als `juncto` noemt. Een novelle wijzigt een voorstel, en niet de wet die dat voorstel wijzigt (`juncto` in `ruw/bwb.json`);
  - een regeling die volgens de bron "van rechtswege vervallen" is (`lapsed`). De publicatie trekt haar niet in; zij krijgt een eigen soort relatie, zie [4.6](#46-verval-van-rechtswege-relations);
  - een soort wijziging die de code niet kent. Alleen de datum telt dan wel.
- **`identifiers["bwb"]`** bevat dus wat de publicatie invoert, wijzigt of intrekt. Wat daarvan geen relatie heeft, heeft de publicatie zelf ingevoerd. De website gebruikt dat om bij een regeling het dossier te vinden.
- **Volgorde:** alle relaties van een dossier staan op `kind` en dan op `target`. Er is geen maximum; op 24 december 2026 had één dossier er 55.
- **Geen datum in de relatie.** Alleen verval van rechtswege heeft er een. Zie [DATA_MODEL.md](../DATA_MODEL.md#gebeurtenis).
- **Andere richting.** Wijst `target` naar een dossier in LexScope, dan volgt "gewijzigd door" daaruit. Dat wordt niet opgeslagen.

### 4.4 Grondslag (`relations`)

De relatie `grondslag` noemt een regeling waarop een AMvB rust ("Gelet op …"):

```json
{
  "kind": "grondslag",
  "target": "BWBR0004541",
  "source": "bwb",
  "url": "https://wetten.overheid.nl/BWBR0004541",
  "note": "Kadasterwet"
}
```

- **Alleen bij `amvb` en `rijks-amvb`,** en alleen als die een eigen regeling in het BWB heeft. Dat is bij 85 van de 280 AMvB's zo.
- **Ontbreekt de relatie, dan zegt dat niets.** Schrijf nooit dat een AMvB geen grondslag heeft. Ook een lijst kan onvolledig zijn: het BWB noemt een wet soms zonder nummer, en EU-regels staan er niet in ([onderzoek](onderzoek/fase-4-grondslag-amvb.md)).
- **`note`** is de naam die het BWB bij de grondslag geeft, en is gelijk aan `target` als die ontbreekt. Het BWB zegt hier niet of een naam redactioneel is, dus ` (redactionele titel)` komt niet voor.
- **Meestal een wet, niet altijd.** `target` kan ook een besluit zijn. Noem het dus "regeling" of alleen de naam.
- **Stand bij de invoering.** Het gaat om de eerste versie. Latere wijzigingen van de grondslag staan er niet bij. Wijzigde een andere publicatie de regeling op diezelfde dag, dan vervalt de relatie.
- **Naast 4.3:** dezelfde regeling kan bij één dossier zowel `grondslag` als `wijzigt` zijn. De volgorde is dezelfde: op `kind`, dan op `target`.
- `target` staat niet in `identifiers["bwb"]`, tenzij de publicatie die regeling ook wijzigt of intrekt.

### 4.5 Sectoren

`site/sectors.py` leidt sectoren af bij het bouwen. Ze staan niet in de dataset.

- `load()` leest de tabel. `Table.assign(record)` geeft een lijst `Assignment` met `key`, `name` en `reasons`, in de volgorde van de tabel.
- Een `Reason` heeft een `kind` (`onderwerp` of `trefwoord`) en een `name`, letterlijk zoals de bron die geeft. In het Staatsblad staat ` | ` tussen hoofdonderwerp en onderwerp.
- **Alleen wat letterlijk in de tabel staat, telt.** Een nieuw onderwerp krijgt pas een sector als een mens het aan de tabel toevoegt. Tot dan staat het bij `unmatched`.
- **Een sector is een interpretatie.** Toon er altijd bij waaruit hij volgt.
- **Een lege lijst betekent "geen sector bekend"**, en nooit dat het dossier geen sector raakt. Van de Nederlandse dossiers heeft meer dan de helft er geen, vooral lopende voorstellen.
- `overview(records, table)` geeft per sector `counts` en `reasons` per herkomst, en daarnaast `totals`, `without` (dossiers zonder sector) en `unmatched` (onderwerpen zonder sector).
- `zoekindex.json` heeft per dossier `sector` met de sleutels, en laat het veld weg als er geen sector bekend is.

### 4.6 Verval van rechtswege (`relations`)

De relatie `vervalt-van-rechtswege` noemt een regeling die door de publicatie vanzelf vervalt, meestal omdat haar grondslag wegvalt:

```json
{
  "kind": "vervalt-van-rechtswege",
  "target": "BWBR0033862",
  "source": "bwb",
  "url": "https://wetten.overheid.nl/BWBR0033862",
  "note": "Warmteregeling",
  "date": "2027-01-01"
}
```

- **De publicatie trekt de regeling niet in.** Schrijf dus niet "trekt in", "ingetrokken door" of "wijzigt". De reden staat niet in de dataset: noem de weggevallen grondslag hoogstens als wat meestal zo is.
- **`date` is de dag waarop de regeling vervalt,** volgens de bron. Die kan in de toekomst liggen en nog verschuiven. Het veld ontbreekt als de bron geen dag noemt, of meer dan één; de dag is dan onbekend. Andere soorten relaties hebben dit veld nooit.
- **`note`** werkt als in 4.3: nooit leeg, en een redactionele titel is herkenbaar.
- **Ontbreekt de relatie, dan zegt dat niets.** De lijst kan onvolledig zijn, want de bron kan achterlopen. Vervalt iets door een publicatie zonder dossier, zoals een besluit dat alleen een datum vaststelt, dan staat het nergens.
- **Eigen regeling.** Een tijdelijke regeling die de publicatie zelf invoert en die later vanzelf vervalt, staat er niet bij.
- **Alleen de regeling als geheel.** Losse artikelen die van rechtswege vervallen, geven geen relatie.
- **Geen wijziging.** Deze soort hoort niet in `AMENDMENTS` en geeft geen pagina per regeling. `target` staat niet in `identifiers["bwb"]`, tenzij de publicatie die regeling ook zelf wijzigt. Er volgt geen gebeurtenis uit, en de relatie telt niet mee voor de status of `last_changed`. In de historie staat zij wel.

### 4.7 Begrotingswetten

Het type `begrotingswet` heeft de weergave "Begrotingswet" en een ID als `nl-36800-XV`, `nl-36757` of `nl-stb-2025-47`.

- **Ze tellen niet mee** in de cijfers, Nieuw, de tijdlijn, de feeds, de sectoraantallen en Mijn overzicht. `figures.counted(records)` geeft alle dossiers zonder begrotingswetten. De functies in `figures.py`, `search.timeline` en de feeds doen dat zelf. `build.py` gebruikt `counted` voor `total` en de sectoraantallen.
- **`zoekindex.json` bevat ze wel** (of `zoekindex-ouder.json`), met `type` `begrotingswet` en een lege `lijst`. Dossiers toont ze alleen als dat type is gekozen, en de keuze "Alle typen" zegt dat ze ontbreken. Toon je ergens anders rijen uit de index, laat ze dan zelf weg. `mijn.html` doet dat, en biedt het type ook niet aan. Een bewaarde keuze met `begrotingswet` is daar dus een onbekende waarde.
- **Op een regelingpagina staan ze wel.** Wijzigt een begrotingswet een gewone regeling, dan is dat een echte wijziging. Zo staat `nl-stb-2025-46` op `regeling/BWBR0040634.html` (Wet forensische zorg). Zo'n pagina kan ook alleen door een begrotingswet bestaan.
- **De soort van de zaak gaat voor.** Hoort een publicatie volgens de gewone regels bij een zaak die de Tweede Kamer wetgeving noemt, dan is het geen begrotingswet, ook niet met het onderwerp `Financiën | Begroting`.
- **Zoeken meldt ze wel.** Is er een zoekterm en geen type gekozen, dan zegt `#begrotingen` op Dossiers hoeveel begrotingswetten er bij de zoekterm en de andere filters horen. De knop kiest het type, zet dat in de URL en verplaatst de focus naar de eerste treffer. Zonder treffers staat er niets. De melding verandert alleen als haar tekst verandert, zodat een schermlezer haar niet herhaalt.
- **Sectoren.** Een begrotingswet kan een sector hebben, op dezelfde manier als andere dossiers. De aantallen uit `overview()` op de website gaan over `counted`, en de lijst van een sector zonder gekozen type dus ook. In `export/`, op `alle-dossiers.html` en met het type `begrotingswet` staan ze er wel bij. Tel je per sector uit een export, laat dan type `begrotingswet` weg om op het aantal van `sectoren.html` te komen.
- **`alle-dossiers.html` toont ze ook** en noemt hun aantal apart. Zonder JavaScript is dit de enige lijst.
- **De ingangsdatum is meestal onbekend, maar de wet geldt vaak al.** Schrijf niet "nog niet in werking". `figures.effect` is dan leeg, en `figures.steps` heeft geen stap "Hierna".

### 4.8 Uitvoeringsregels van de EU (`uitvoeringsregels.json`)

Gedelegeerde en uitvoeringshandelingen waarvan een datum nog komt. `files.read(root)` vult `dataset.eu_rules`. De toestand heeft dezelfde velden als bij [voorhangzaken](#42-voorhangzaken-voorhangjson); `status` kan ook `overgeslagen` zijn, als de EU-wetgeving niet is opgehaald. De velden van een regel staan in [DATA_MODEL.md](../DATA_MODEL.md#uitvoeringsregel-van-de-eu).

```json
{
  "id": "32025R2143",
  "titles": {"en": "Commission Implementing Regulation (EU) 2025/2143 …", "nl": "Uitvoeringsverordening (EU) 2025/2143 …"},
  "published": "2025-10-24",
  "dates": [{"date": "2029-01-01", "kind": "application", "partly": false}],
  "based_on": [{"id": "3…", "titles": {"en": "…", "nl": "…"}, "url": "https://eur-lex.europa.eu/…"}],
  "url": "https://eur-lex.europa.eu/legal-content/NL/TXT/?uri=CELEX:32025R2143"
}
```

- **Nog nooit opgehaald:** `dataset.eu_rules` is `{}`, of `data_from` is `null`. Toon dan geen lege lijst.
- **Volgorde:** `items` staat op eerste datum. Bij een oudere lijst kan die datum voorbij zijn; de website vergelijkt met de dag van `data_from`.
- **Titel:** ontbreekt de taal van de pagina, toon dan de andere, met `lang`. Een basishandeling kan ook helemaal zonder titel zijn; toon dan het nummer.
- **Link:** heeft LexScope een dossier over de basishandeling, dan gaat de link daarheen.
- De lijst telt niet mee in cijfers, exports, feeds en de zoekindex, en staat niet in `bronnen.json`.

## 5. Adressen en links

De site staat onder `https://dalust.github.io/LexScope/`. Het basispad `/LexScope/` komt nergens in templates of JavaScript voor: interne links zijn relatief via `root`, dat `../` is op dossierpagina's en anders leeg. Elk adres hieronder bestaat ook onder `en/`, behalve `export/` en `404.html`; zie [5.7](#57-engelse-paginas). Eén uitzondering: GitHub Pages toont `404.html` op elk onbekend adres, dus daar is `root` het basispad. Dat volgt uit `SITE_URL` in `site/address.py`, de enige plek met het adres.

| Adres | Status | Parameters |
|---|---|---|
| `index.html`, `nieuw.html`, `alle-dossiers.html`, `over.html` | bestaand | – |
| `alle-dossiers-{jaar}.html` | bestaand als er uit dat jaar oudere dossiers zijn; zie [5.9](#59-oudere-afgeronde-dossiers). Geen vast adres: een dossier kan weer gaan lopen | – |
| `dossiers.html` | bestaand | `q`, `herkomst`, `type`, `sector` (een sleutel uit `sectoren.toml`, of `onbekend`: geen sector bekend), `fase`, `jaar`, `inwerking` (ook `nee`: gaat niet door of beëindigd), `lijst`, `ouder` (alleen `ja`) |
| `tijdlijn.html` | bestaand | `herkomst`, `type`, `fase`, `periode`, `ouder` (alleen `ja`) |
| `dossier/{id}.html` | bestaand | – |
| `sitemap.xml` | bestaand, voor zoekmachines. Noemt elke pagina in beide talen, met het adres uit `build.address`; dat staat ook als `canonical` op de pagina. Alleen een dossier heeft een datum: `last_changed` | – |
| `regeling/{nummer}.html` | bestaand; ankers `komt`, `onbekend`, `voorbij` en `rust-hierop`. Niet in het menu; dossierpagina's linken ernaar. Geen vast adres | – |
| `zoekindex.json`, `zoektekst.json`, `tijdlijn.json`, en elk met `-ouder` | bestaand, intern; zie [5.8](#58-zoekindex-en-zoektekst) en [5.9](#59-oudere-afgeronde-dossiers) | – |
| `bronnen.html` | nieuw (F2) | – |
| `omzetting.html` | bestaand; ankers `komt`, `voorbij` en `onbekend` | – |
| `mijn.html` | bestaand; geen parameters, want de keuze komt nooit in een adres. Niet in het menu; `index.html`, `dossiers.html` en `over.html` linken ernaar | – |
| `sectoren.html` | bestaand; per sector een anker met de sleutel, en `zonder-sector`. Niet in het menu; `over.html`, `dossiers.html` en elke dossierpagina linken ernaar | – |
| `voorhang.html` | bestaand; ankers `loopt`, `onbekend` en `voorbij`. Niet in het menu; `index.html` en `over.html` linken ernaar zodra er een lijst is | – |
| `uitvoeringsregels.html` | bestaand; een anker per jaar, zoals `jaar-2027`. Niet in het menu; `index.html` en `over.html` linken ernaar zodra er een lijst is | – |
| `404.html` | bestaand; niet in het menu, niet in zoekmachines | – |
| `agenda.ics`, en `dossier/{id}.ics` bij een komende datum | bestaand; zie [3.7](#37-agenda) | – |
| `rss.xml`, `export/dossiers.json`, `export/dossiers.csv` | nieuw (B2, zichtbaar na K) | – |

- `dossier/{id}.html` is een vast adres: RSS, exports en links van anderen rekenen erop. Een ID in `meta["replaced"]` krijgt een verwijspagina, **behalve** als dat ID weer als dossier bestaat.
- Een link mag alleen in de site staan als het doel in dezelfde build bestaat. `test_interne_links_bestaan` bewaakt dat, ook voor dossierpagina's en links met een `?`.
- [Verval van rechtswege](#46-verval-van-rechtswege-relations) staat alleen op de dossierpagina, in een eigen blok met anker `vervalt`. Een dag vanaf vandaag heet "Vervalt op", een eerdere "Vervallen op", en een ontbrekende dag staat er in woorden.

**Kenmerk in het adres.** Een pagina vraagt `zoekindex.json`, `zoektekst.json`, `tijdlijn.json`, die van de oudere dossiers, scripts en stylesheet op met `?v=` en de eerste twaalf tekens van een SHA-256. Zo gebruikt een nieuwe pagina nooit een oude kopie uit de browser.

- `build()` maakt het kenmerk van een gegevensbestand uit zijn inhoud. De bestanden in `static/` delen er één, dat ook in elke `import` komt. Een nieuw script laadt dus geen oude module uit de browser.
- In de scripts van de website staan geen regels met alleen commentaar; de build laat die weg. Ook inspringing, lege regels en witruimte zonder betekenis in `stijl.css` gaan niet naar de bezoeker. Alles staat wel in `static/` in de repository.
- De adressen zonder kenmerk blijven werken. `rss.xml`, `export/` en `dossier/{id}.html` krijgen er geen.
- **Grens:** GitHub Pages bewaart bestanden zelf ook, en leek op 25 december 2026 niet naar het deel achter `?` te kijken. Een nieuw adres kan dus kort de oude inhoud geven. Bij de ene publicatie die op één plek is gemeten, werd die kopie meteen ververst. De controle bij [Selectie downloaden](#34-csv) blijft daarom nodig.

### 5.1 Omzetting (`omzetting.html`)

- De lijst bevat elk dossier van type `richtlijn` met een CELEX-nummer van een vastgestelde richtlijn (`3JJJJL…`). Voorstellen staan er niet in.
- Groepen: eerstvolgende uiterste datum vandaag of later, alle uiterste datums voorbij, en geen uiterste datum in de bron.
- Elke relatie `nederlandse-omzetting` staat er apart, met haar `target`, omschrijving en bronlink. Dubbele meldingen worden niet samengevoegd.
- Een melding linkt alleen naar een dossier als haar omschrijving jaar, nummer en datum van het Staatsblad noemt, en die alle drie kloppen met een publicatie in de dataset.
- "Geen melding" is geen oordeel. De pagina zegt dat in woorden en noemt nooit dat Nederland te laat is.

### 5.2 Regeling (`regeling/{nummer}.html`)

- Een regeling krijgt een pagina zodra twee of meer dossiers haar wijzigen, intrekken of als grondslag noemen (contract 4.3 en 4.4). Zakt dat aantal, dan verdwijnt de pagina.
- Dezelfde regeling raken is geen relatie tussen dossiers. De pagina zegt dat en slaat er niets over op.
- **Nederland:** de datum komt uit de gebeurtenissen `in-werking` van het BWB waarvan `note` het nummer noemt. **EU:** de datums `in-werking` en `toepassing` van de hele publicatie, met die uitleg erbij.
- Groepen: de eerste datum die nog komt, anders een onbekende datum, anders de laatste datum die voorbij is. Alle andere datums staan bij hetzelfde dossier.
- `[page_size]` heeft geen eigen grens voor deze map, dus `other` geldt.

### 5.3 Sectoren (`sectoren.html`)

- De pagina zegt dat een sector een indeling van LexScope is, en toont per sector de aantallen, de onderwerpen en trefwoorden waaruit hij volgt, en de feed. Alles komt uit `overview()` ([4.5](#45-sectoren)); er staat geen vast aantal in de tekst.
- Elk aantal linkt naar `dossiers.html` met `sector` en `herkomst`, en die lijst heeft precies zoveel dossiers. Zitten er [oudere](#59-oudere-afgeronde-dossiers) bij, dan heeft de link ook `ouder=ja`.
- **Een lege lijst betekent niet dat er niets speelt.** Heeft een sector voor een herkomst geen dossiers, dan staat er waarom. Dat gebeurt hier en bij het filter op `dossiers.html`. Dat filter zegt ook altijd dat de lijst niet volledig is.
- De tekst noemt geen periode: LexScope volgt ook dossiers van vóór `meta["since"]` die toen nog liepen.
- `onbekend` is een waarde van het filter en mag dus geen sleutel in `sectoren.toml` zijn.
- Alleen sectoren met een feed krijgen een feedlink ([3.2](#32-rss)). Dat zo'n feed niet volledig is, staat één keer op de pagina.

### 5.4 Mijn overzicht (`mijn.html`)

- De bezoeker kiest sectoren, herkomst en type. De pagina toont daarbij de datums van de afgelopen 30 dagen, de komende datums en de dossiers van kerncijfer `actief`, onder de kop “Actieve dossiers”. Die kop zegt niet “voorstellen”: ook een vastgestelde EU-handeling zonder bevestigde publicatie telt mee. Alles komt uit `zoekindex.json` en `tijdlijn.json`; er is geen score en geen oordeel. Alleen het totaal bij de keuze telt ook de [oudere dossiers](#59-oudere-afgeronde-dossiers) mee.
- Binnen een groep hoeft één waarde te passen. Tussen groepen moet alles passen, en een groep zonder keuze telt niet mee.
- **De keuze blijft in de browser**, in `localStorage` onder `lexscope-overzicht`. Ze staat nooit in een adres, een verwijzer of een aanvraag. De vakjes staan daarom niet in een `form` en hebben geen `name`. De pagina haalt altijd dezelfde bestanden op, ook zonder keuze. Andere websites op `dalust.github.io` delen de opslag; dat staat bij Privacy op `over.html`.
- **Tabbladen volgen elkaar.** Een tabblad neemt over wat een ander bewaart of wist (`storage`), en ook wat veranderde terwijl de browser de pagina bewaarde (`pageshow`). De pagina meldt dat. Overnemen schrijft niets, dus tabbladen blijven niet op elkaar reageren.
- **Vorm**, ook van het gedownloade bestand: `{"sector": ["energie"], "herkomst": ["nl"], "type": ["wet"]}`. Een lege groep ontbreekt.
- **Een bestand en de opslag zijn onbetrouwbaar.** Alleen waarden die op de pagina te kiezen zijn, tellen. De pagina noemt hoeveel er zijn weggelaten, maar toont ze niet. Een bestand boven 10.000 bytes of zonder bekende waarde verandert niets.
- Werkt de opslag niet, dan zegt de pagina dat en werkt ze zonder bewaren. Blijft een oude keuze staan omdat bewaren of wissen mislukt, dan staat er dat die bij een volgend bezoek terugkomt.
- Bij een sector staat dat het overzicht niet volledig is, net als bij het filter op `dossiers.html`. Met elke sector én “Geen sector bekend” staat dat er niet. De tip om ook “Geen sector bekend” te kiezen staat er alleen als er dan actieve Nederlandse dossiers bij komen.
- Onderwerpen zijn niet te kiezen. Nederland en de EU gebruiken elk een eigen lijst, zodat je hetzelfde onderwerp twee keer zou moeten zoeken. De sectoren brengen die lijsten al samen.

### 5.5 Vaste teksten

- **De Nederlandse tekst is de sleutel.** In een sjabloon staat die op zijn plek, in `_("…")` of `{% trans %}`. Alle andere vaste teksten staan in `site/texts.py`, per soort. Hoe je er een toevoegt, staat in [CONTRIBUTING](../CONTRIBUTING.md#een-tekst-toevoegen-of-wijzigen).
- **Een invulplek is overal `%(naam)s`**, ook in de scripts. Een vertaling houdt dezelfde invulplekken en opmaak.
- `build()` stuurt elke vaste tekst door `translate` van de taal (`Language` in `build.py`), behalve die van de Nederlandse feeds en de exports. In het Nederlands geeft die de tekst zelf terug.
- Filterwaarden, ID's, `zoekindex.json` en `zoektekst.json` gaan niet door `translate`. Links met filters blijven dus in elke taal gelijk.
- **Wat van Backend komt, hoort hier niet bij:** namen van gebeurtenissen, toelichtingen bij een status, naam en inhoud van een bron, en foutmeldingen. Zie [5.6](#56-engelse-gegevens).
- `static/teksten-*.js` staat niet in de repository. De build maakt één bestand per deel van `BROWSER` in `texts.py`: `gedeeld` en één per pagina.
- `python -m lexscope.site.keys` geeft een CSV met `sleutel`, `plek` en `invulplekken`. Dat is de lijst voor een vertaling.

### 5.6 Engelse gegevens

`english.localize(dataset)` geeft een nieuwe `Dataset` om te tonen, en alle teksten daaruit die Nederlands bleven. De invoer verandert niet.

| Gegeven | Engels uit | Anders |
|---|---|---|
| Titels van EU-dossiers en EU-documenten | `titles["ENG"]` van het voorstel of de handeling | Nederlands, met `language` `nl` |
| Titel van een gewijzigde EU-handeling (`note` bij een relatie) | `amended_en` | Nederlands, of het nummer |
| EU-stappen, instellingen en onderwerpen | `labels_en` | Nederlands |
| Teksten van LexScope, soorten documenten, naam en inhoud van een bron | `engels.toml` | Nederlands |
| Alle andere woorden van een Nederlandse bron, en foutmeldingen | – | Altijd Nederlands |

- **Lijsten houden hun volgorde en lengte.** Het derde document in het Engels is dus het derde in het Nederlands.
- **Links naar EUR-Lex:** `/NL/TXT/` wordt `/EN/TXT/` bij een dossier, document, gebeurtenis en relatie, maar alleen als de bron van dat stuk een Engelse titel heeft. Alle andere adressen blijven gelijk.
- **Ongewijzigd:** ID's, `kind` van een dossier, gebeurtenis of relatie, `origin`, fasen, nummers en datums. Een datum in een tekst blijft `2026-12-25`. Een sjabloon vertaalt de fase en schrijft de datum uit.
- **Soort document** (`documents[].kind`) is een tekst en wordt wel vertaald.
- **`(redactionele titel)`** achter de titel van een regeling blijft staan, want `regulation_title` herkent de tekst daaraan.
- **Eén naam bij twee codes:** verschilt het Engels, dan blijft de naam Nederlands. Een verschil in alleen hoofdletters telt niet, zoals `Value added tax` en `Value Added Tax`. Bij een stap is de code bekend.
- **Leeg telt als ontbrekend.** Is een Engelse titel of naam leeg, of alleen spaties, dan blijft het Nederlands.
- **Titel van een dossier:** die van het stuk waar `url` naar wijst. De datum van een stuk zegt niet altijd welk stuk leidend is.
- **Een woord van een bron** blijft Nederlands, ook als het toevallig gelijk is aan een tekst van LexScope. `OWN` in `english.py` zegt per veld welke teksten LexScope daar zelf zet. Een nieuwe tekst in `normalize/texts.py` hoort daar ook bij; een test bewaakt dat. Alleen soorten Kamerstukken krijgen Engels uit `engels.toml`.
- **`language` zegt alleen in welke taal de titel nu staat.** Bijna elk EU-dossier heeft hier `en`. `record.language != "nl"` betekent op de Engelse site dus niet dat een Nederlandse titel ontbreekt. Vraag dat aan het Nederlandse dossier.
- **De tweede waarde** bevat hele teksten, zoals ze in de dataset staan. Kort een pagina een tekst in, kijk dan eerst of hij erin staat. Ook trefwoorden uit de sectortabel zonder Engelse naam staan erin.

Bepaal op de Nederlandse dossiers, niet op de Engelse:

- **sectoren** (`table.assign` en `sectors.overview`). `english.subject_names(dataset)` geeft daarna het Engels bij de naam van een onderwerp of trefwoord.
- **of een documenttitel iets toevoegt** (`document_title`). Die vergelijkt de titel met de Nederlandse soort.

### 5.7 Engelse pagina's

`build()` schrijft elke pagina twee keer: in het Nederlands op het vaste adres, en in het Engels onder `en/` met dezelfde bestandsnaam. Ook een verplaatst dossier heeft daar een verwijspagina.

| Per taal | Eén keer, in de hoofdmap |
|---|---|
| Pagina's, `static/`, `zoekindex.json`, `zoektekst.json`, `tijdlijn.json`, die van de oudere dossiers, `rss.xml` en `rss/` | `export/` en `404.html` |

- **De Nederlandse pagina's veranderen niet** door de Engelse, op de taalkeuze en de `hreflang`-regels na. `test_languages.py` vergelijkt daarvoor alle bestanden met een build zonder Engels.
- **Taalkeuze:** een gewone link naar dezelfde pagina in de andere taal, met `lang` en `hreflang`. `thema.js` geeft de filters en het anker mee, bij een klik, een nieuw tabblad en het contextmenu. Het thema en de keuze van [Mijn overzicht](#54-mijn-overzicht-mijnhtml) staan in de browser en gelden in beide talen; ze komen nooit in de link.
- **Voor zoekmachines** noemt elke pagina beide adressen. Nederlands is de standaard (`x-default`).
- **Dezelfde filters geven dezelfde dossiers.** Filterwaarden en volgorde zijn in beide zoekindexen gelijk, en nummers in beide zoekteksten. Alleen de titels en de taal ervan verschillen: een EU-dossier is te vinden op de Engelse titel, een Nederlands dossier op de Nederlandse.
- **Wat Nederlands blijft, heet zo.** Bij titels volgt `lang` uit `language`. Voor andere tekst uit de gegevens zet het filter `bron` `lang="nl"` om wat in de tweede waarde van `localize` staat. Sjablonen die tekst uit een bron tonen, gebruiken dat filter dus altijd. In `tijdlijn.json` staan zulke namen onder `nederlands`. Pagina's met Nederlandse titels zeggen in één zin dat die oorspronkelijk zijn.
- **Uitleg alleen op Engelse pagina's:** dat titels uit Nederlandse bronnen, de downloads en de foutmeldingen Nederlands zijn, en in welke taal je een titel zoekt.
- **`404.html`** is er één keer, omdat GitHub Pages die voor elk onbekend adres gebruikt. De tekst en de links staan er in beide talen. De pagina heeft daarom geen taalkeuze.
- **Omvang:** een Engelse pagina heeft in `config.toml` dezelfde grens als de Nederlandse.
- **Een ontbrekende vertaling stopt de build**, ook van de Nederlandse pagina's. De vorige website blijft dan staan.

### 5.8 Zoekindex en zoektekst

`zoekindex.json` heeft één rij per dossier, behalve de [oudere](#59-oudere-afgeronde-dossiers), met wat een lijst en een filter nodig hebben. Dossiers, Tijdlijn en Mijn overzicht halen die op. Waarin iemand zoekt, staat apart in `zoektekst.json`, want de meeste bezoekers zoeken niet. Alleen `dossiers.html` noemt dat bestand, in `data-zoektekst`.

Voor de volgorde heeft een rij `laatst` (de meest recente datum), `eerst` (`figures.started`; het filter Jaar gebruikt het jaar daarvan) en, als er nog iets komt, `volgend`. Met `verwacht` is die volgende datum nog niet vastgesteld. Dossiers zonder de gekozen datum staan achteraan, en de pagina zegt dat. Bij gelijke datums beslist het ID.

```json
{"{id}": [["{nummer}", "{nummer}"], [["{vervolg op de lijsttitel}", "{aanhef}"], "{hele titel}"]]}
```

- **Per dossier-ID `[nummers, titels]`,** voor elk dossier uit de index. Op ID en niet op volgorde, want de twee bestanden kunnen kort uit een andere publicatie komen.
- **`titels` zijn de titels die niet in de lijst staan.** Een tekst is een hele titel. Een lijst begint met het vervolg op een lijsttitel die is afgekapt en dus eindigt op ` …`: haal die twee tekens weg en plak het vervolg er direct achter. Het begint met een spatie, of midden in een woord als de titel na een streepje is afgekapt.
- **De aanhef** staat er alleen bij een EU-titel waarvan de lijst woorden weglaat. `site/titles.py` haalt in een lijst de instelling en de datum van vaststelling weg: “Verordening (EU) 2026/2817 ~~van het Europees Parlement en de Raad van 16 december 2026~~ tot wijziging van …”. Is alleen de aanhef weggelaten, dan is het vervolg leeg. Zoeken voegt de aanhef toe, dus die woorden blijven vindbaar. Herkent de regel de aanhef niet helemaal, dan verandert de titel niet. De dossierpagina, de feeds en de exports houden de officiële titel.
- **Een titel ontbreekt als hij helemaal in de lijsttitel of in een andere titel van hetzelfde dossier staat.** Zoeken kijkt of een woord ergens voorkomt, dus alles blijft vindbaar.
- **Wanneer:** zodra iemand iets in het zoekveld typt, of tegelijk met de index als het adres een `q` heeft. De focus op het veld telt niet.
- **Tijdens het laden** staat er `aria-busy` op `#resultaten`. De eerste 300 ms blijven de vorige lijst, het aantal en de download staan, zodat er op een gewone verbinding niets flikkert. Daarna worden de lijst, het aantal, de download, de begrotingsmelding en de uitleg bij een sector leeggemaakt, want een oud aantal hoort niet onder een nieuwe zoekvraag. Doortypen begint die 300 ms niet opnieuw.
- **Alleen de laatste keuze telt.** Zonder zoekvraag staat de lijst er meteen weer. Een klik op een dossier onthoudt tijdens het laden geen plek, want de lijst hoort nog bij de vorige keuze.
- **Mislukt het, duurt het langer dan 30 seconden, of ontbreekt een dossier,** dan staan er de melding `loadFailed`, geen lijst en geen download. Een volgende zoekvraag probeert het opnieuw, langs de cache van de browser. Dat gebeurt pas als het typen even stopt, niet bij elke toets. Een browser zonder `AbortSignal.timeout`, zoals Safari 15, kent de grens van 30 seconden niet. Het leegmaken werkt daar wel.
- **Smal scherm:** op Dossiers en Tijdlijn zijn de keuzelijsten tot 40rem breed ingeklapt (`choices` in `onderdelen.html`, `fold` in `gedeeld.js`). De knop zegt hoeveel er gekozen zijn. `gedeeld.js` en `stijl.css` moeten dezelfde grens gebruiken.
- **Pas bij gebruik:** `bestand.js`, dat de download maakt, komt pas als iemand op de knop drukt. Zo'n onderdeel haal je op met `import("./naam.js")`; de build zet er het kenmerk achter.
- **Tegelijk laden:** Dossiers, Tijdlijn en Mijn overzicht noemen in hun kop alle onderdelen van hun script (`script` in `onderdelen.html`). Gebruik precies hetzelfde adres als het script, anders haalt de browser een bestand twee keer op. De gegevens (`.json`) staan er bewust niet bij: WebKit, de motor van Safari, gebruikt een vooraf geladen bestand niet voor `fetch()` en haalt het dan twee keer op.
- **Grens:** een verouderde zoektekst met dezelfde dossiers valt bij het zoeken niet op. Een nieuw nummer of een nieuwe titel is dan nog niet te vinden. Alleen de [download](#34-csv) controleert het kenmerk en geeft dan geen bestand.

### 5.9 Oudere, afgeronde dossiers

Zo blijven de pagina's klein als er oudere jaren bij komen. `figures.older` is de enige plek met de regel. Een dossier is ouder als dit allemaal klopt:

- de fase is in werking, niet meer geldig, verworpen, ingetrokken of beëindigd, of het is een begrotingswet met de fase gepubliceerd;
- de status heeft een datum. Een intrekking blijkt soms alleen uit een brief, en dan is niet bekend wanneer het voorstel is afgerond;
- er is een gebeurtenis met een datum, en alle datums liggen vóór vandaag min 24 maanden, ook die van documenten, omzettingstermijnen, gemelde Nederlandse omzettingen en datums in de toekomst. De datum van een omzetting staat achteraan in `note`.

Al het andere is standaard zichtbaar. Een ouder dossier zit dus nooit in een kerncijfer, Nieuw of Binnenkort; `tests/test_older.py` legt dat vast voor elke fase.

| | Standaard | Pas met `ouder=ja` |
|---|---|---|
| Dossiers | `zoekindex.json`, en bij een zoekvraag `zoektekst.json` | `zoekindex-ouder.json`, en bij een zoekvraag `zoektekst-ouder.json` |
| Tijdlijn | `zoekindex.json`, `tijdlijn.json` | `zoekindex-ouder.json`, `tijdlijn-ouder.json` |
| Mijn overzicht | `zoekindex.json`, `tijdlijn.json` | nooit |

- **Dezelfde vorm.** Samen zijn twee bestanden precies wat één bestand zonder splitsing zou zijn. Dossiers voegt de rijen samen op `laatst` en `id`, van hoog naar laag, net als `search.index`.
- **Het vakje** staat bij de resultaten, buiten het formulier maar met `form="filters"`. Het hoort dus bij de filters, het adres en “Wis filters”. De tekst met het aantal is de omschrijving van het vakje. Een andere waarde dan `ja` is een onbekende waarde.
- **Het aantal** volgt de filters niet. Begrotingswetten tellen niet mee, behalve als Dossiers dat type toont, of als er bij een zoekvraag alleen oudere begrotingswetten zijn; dan gaat het aantal alleen daarover. Is het aantal nul, dan staat er niets, want dan is de lijst volledig.
- **Laden** volgt de regels van de zoektekst uit 5.8: na 300 ms verdwijnt de vorige lijst, en bij een storing staan er een melding, geen lijst en geen download. Wie het vakje uitzet, ziet de gewone lijst meteen weer. Het vakje verschuift niet als iemand het aan- of uitzet.
- **Tijdlijn:** met de oudere dossiers erbij komen er jaren bij. Valt de gekozen periode weg als het vakje uitgaat, dan toont de pagina alle jaren.
- **Mijn overzicht** toont alleen recente en komende datums en lopende dossiers. De pagina haalt oudere dossiers niet op en noemt ze niet. Het totaal bij de keuze moet wel kloppen. Daarom staan in `data-ouder` de aantallen per herkomst, type en sectoren (`search.summary`).
- **Alle dossiers** toont de standaarddossiers, met links naar `alle-dossiers-{jaar}.html`. Het jaar is dat van het filter Jaar (`figures.started`). Daar staan begrotingswetten wel bij.
- **Zonder oudere dossiers** zijn er geen extra bestanden of pagina's, en staat er nergens iets over.
- **Volledig blijven** `dossier/{id}.html`, `export/`, de feeds, `sectoren.html` en het totaal op het dashboard.
- **Grens:** vlak na een publicatie kan een browser bestanden uit twee publicaties krijgen. Een dossier kan dan kort in allebei staan of in geen van beide. De download controleert de kenmerken en geeft dan geen bestand.

### 5.10 Dossiers die al 15 jaar stilstaan

`figures.quiet` is de enige plek met de regel. Liggen alle datums van een dossier vóór vandaag min 15 jaar, dan staat het in geen lijst, telling, feed, zoekindex of download. Het gaat om dezelfde datums als bij 5.9, dus ook die van documenten. De status telt niet mee: een voorstel kan officieel nog openstaan. Zonder datum is niet bekend hoelang een dossier stilstaat, en blijft het zichtbaar.

- **De pagina blijft** in elke taal, met hetzelfde adres. Ze staat ook nog in `sitemap.xml`, en andere dossiers en regelingen kunnen ernaar linken.
- **De dataset verandert niet.** Komt er een nieuw document of een nieuwe stap bij, dan staat het dossier na de volgende run weer in de lijsten.
- Op 31 december 2026 waren het er vier: `nl-29757`, `nl-30309`, `nl-30417` en `nl-31108`.

## 6. Opdrachten en afsluitcodes

Voor elke opdracht geldt: `0` is goed, `3` is een inhoudelijke uitkomst waar de workflow op verdergaat, en elke andere code is een programmafout. Python gebruikt zelf `1` voor een onverwachte fout en `2` voor verkeerde argumenten.

| Opdracht | 0 | 3 |
|---|---|---|
| `python -m lexscope.update --data MAP [--config F] [--accept X]… [--signals F]` | Opgeslagen | Geblokkeerd; de dossiers zijn niet bijgewerkt, wel `bronnen.json`, `voorhang.json` en `uitvoeringsregels.json` |
| `python -m lexscope.site.build --data MAP --out MAP` | Website gemaakt | – |
| `python -m lexscope.site.keys` | Lijst van vaste teksten geschreven | – |
| `python -m lexscope.monitor.dataset --data MAP --signals F` | Dataset in orde | Er is iets gevonden |
| `python -m lexscope.monitor.links --data MAP --signals F` | Geen dode links gevonden | Dode links gevonden |
| `python -m lexscope.monitor.incidents --workflow NAAM --result success\|failure --run-url URL [--signals F]… [--dry-run]` | Issues bijgewerkt | – |

`update`, `site.build` en `monitor.reachability` bestaan. De andere opdrachten, `--signals` en code `3` zijn nieuw.

### 6.1 `update` (wijzigingen voor Backend)

- Geblokkeerd geeft `3` in plaats van `1`. Nu is een blokkade niet te onderscheiden van een programmafout.
- Een onverwachte fout bij normaliseren, samenvoegen of valideren wordt een blokkade met reden "verwerking mislukt: …" en een traceback op stderr. Nu gaat dan ook de bronstatus verloren.
- Bij een blokkade wordt per bron met nieuwe gegevens geprobeerd of het met haar vorige gegevens wel lukt. Is dat bij precies één bron zo, dan wordt dat opgeslagen en krijgt die bron de status `afwijking`. Anders blijft het een blokkade. Een bron die met `--accept` is geaccepteerd, wordt nooit teruggezet.
- Hetzelfde dossier-ID twee keer in één run is een blokkade.
- `meta["replaced"]` bevat geen ID's die weer als dossier bestaan.
- Een dossier zonder enige datum mag `files.write` niet laten stoppen.
- Elke afgedrukte regel is één regel: vervang witruimte door een spatie.

### 6.2 `build`

De workflow roept `build` alleen aan als `MAP/meta.json` bestaat. Dat bestand ontbreekt zolang er nog nooit iets is opgeslagen. De build moet tegen elke dataset kunnen die het schema toelaat, dus ook tegen een document zonder datum.

### 6.3 Signalen

`--signals` schrijft een JSON-lijst. `monitor.incidents` is de enige lezer.

```json
[{"source": "bwb", "kind": "storing", "active": true, "message": "HTTP 503"}]
```

`active: true` opent of werkt een issue bij, `false` sluit het. Is iets niet vast te stellen, dan ontbreekt het signaal en verandert er niets.

| `source` | `kind` | Actief | Hersteld |
|---|---|---|---|
| elke bron | `storing` | status `storing` | `in orde` of `afwijking` |
| elke bron | `afwijking` | status `afwijking` | `in orde` |
| `dossiers` | `publicatie` | run geblokkeerd | run opgeslagen |
| `dossiers` | `verdwenen` | een dossier ontbreekt minstens `missing_checks` keer | geen zulke dossiers; alleen na een opgeslagen run |
| `dossiers` | `dataset` | `monitor.dataset` vindt iets | niets gevonden |
| elke bron | `links` | dode links bij die bron | een hele ronde zonder dode links, met minstens één goede |
| `dagelijks`, `wekelijks` | `workflow` | `--result failure` | `--result success` |

Status `overgeslagen` geeft geen signaal: het probleem ligt bij de andere bron. Voor `storing` en `afwijking` tellen `voorhang` en `uitvoeringsregels` als bron.

### 6.4 Storingsissues (`monitor.incidents`)

- Gebruikt de GitHub-API via `urllib`, los van `http.py`, met `GITHUB_TOKEN` en `GITHUB_REPOSITORY` uit de omgeving.
- Herkent een issue aan het label `storing`, de maker `github-actions[bot]` en de regel `<!-- lexscope: {source}/{kind} -->` in de tekst. Alle drie moeten kloppen, want iedereen kan een issue openen.
- Hoogstens één open issue per `source` en `kind`. Zolang het duurt, wordt de tekst bijgewerkt, zonder nieuwe reacties. Bij herstel gaat het dicht, met daarna één reactie. Zijn er toch twee, dan blijft het oudste open. Een latere storing krijgt een nieuw issue.
- De titel komt uit een vaste lijst. `message` staat in een codeblok, ingekort en zonder backticks, zodat er geen vermeldingen of opmaak ontstaan.
- Een fout bij één signaal houdt de andere niet tegen. De opdracht eindigt dan met code `1`.
- Een ontbrekend signaalbestand mag alleen bij `--result failure`.

### 6.5 Wekelijkse controles

- `monitor.dataset` draait `rules.check` op de opgeslagen dossiers, met de dag van `meta["generated"]` als vandaag. Het meldt blokkerende problemen en een dataset die ouder is dan drie dagen.
- `monitor.links` controleert het veld `url` van elk dossier, met een eigen vaste lijst van de drie hosts uit het schema. Per host één aanvraag per seconde. `robots.txt` wordt gevolgd: wat daar niet mag, wordt niet gecontroleerd. De ronde begint elke ISO-week verderop in de lijst.
- Alleen 404 en 410 zijn dood. Elk ander antwoord dan 200 is "niet vast te stellen"; EUR-Lex gaf in het onderzoek bijvoorbeeld een leeg 202-antwoord. Na vijf zulke antwoorden op rij, of na veertig minuten, stopt de controle van die host. Zonder dode links volgt er dan geen signaal, omdat niet elke link aan de beurt kwam.

## 7. Workflows (Backend)

### 7.1 `dagelijks.yml`

`schedule` (niet op het hele uur) en `workflow_dispatch`. Alleen in `DaLuSt/LexScope` en vanaf `main`. `concurrency: publicatie`, zonder een lopende run af te breken. Bovenaan staat `permissions: {}`.

| Taak | Rechten | Stappen |
|---|---|---|
| `verwerken` | `contents: read` | `data` ophalen, `update`, dataset en signalen als artifact, dan `build`, `size` en het Pages-artifact |
| `opslaan` | `contents: write` | De nieuwe dataset committen op de versie van `data` die is verwerkt, en pushen. Is `data` intussen veranderd, dan mislukt de push. Geen Python, geen pakketten |
| `publiceren` | `pages: write`, `id-token: write` | Pages-artifact publiceren, omgeving `github-pages` |
| `storingen` (vanaf B3) | `contents: read`, `issues: write` | `monitor.incidents`, ook als een eerdere taak mislukte |

| `update` | `opslaan` | `publiceren` | Uitkomst van de workflow |
|---|---|---|---|
| 0 | Hele dataset | Nieuwe site | Groen |
| 3, met `meta.json` | Alleen `bronnen.json`, `voorhang.json` en `uitvoeringsregels.json` verschillen | Site uit de laatst goede dossiers, met de nieuwe bronstatus | Groen, met issue |
| 3, zonder `meta.json` | `bronnen.json`, `voorhang.json` en `uitvoeringsregels.json` | Overgeslagen | Groen, met issue |
| Anders, of `build` mislukt | Overgeslagen | Overgeslagen; de site blijft staan | Rood, met issue |

- **Branch `data` ophalen:** controleer eerst met `git ls-remote --exit-code`. Alleen code `2` betekent dat de branch niet bestaat; dan begint een lege. Elke andere fout stopt de run. Anders zou een netwerkfout de historie kunnen vervangen.
- **Pushen** gebeurt nooit met `--force`. Verwijderde bestanden worden ook op `data` verwijderd. De committekst bevat alleen vaste tekst en de datum.
- **Accepteren:** `workflow_dispatch` heeft een keuzelijst `accepteer` met `geen`, de vier bronnen, `voorhang` en `uitvoeringsregels`, en een vinkje `accepteer_dossiers`. Ze zijn te combineren en gaan via omgevingsvariabelen naar `--accept`. Zonder deze keuzes is een terechte grote afwijking op `data` niet door te laten.
- **Alleen publiceren:** met het vinkje `alleen_publiceren` maakt `verwerken` de site uit de laatste versie op `data`, zonder `update`. `opslaan` en `storingen` worden overgeslagen, dus `data` en de issues veranderen niet.
- **Opnieuw starten:** de naam van elk artifact eindigt op het nummer van de poging. Latere taken gebruiken de poging waarin `verwerken` slaagde.
- **Omvang:** `lexscope.site.size` meet na `build` per pagina wat een bezoeker ophaalt, gecomprimeerd en met alles erbij. Van de dossiers telt alleen de grootste. Dossiers staat er ook met alles wat er bij een zoekvraag bij komt (grens `dossiers-zoeken`), en dan nog eens met de oudere dossiers erbij (`dossiers-ouder`). Tijdlijn staat er ook met de oudere dossiers (`tijdlijn-ouder`). Een pagina per jaar heeft de grens van `alle-dossiers`. Boven een grens uit `[page_size]` in `config.toml` volgt een `::warning`. De code blijft 0 en de stap heeft `continue-on-error`, dus de publicatie gaat altijd door. De stap staat niet in `afgeschermd.sh`, want dan leest GitHub de waarschuwing niet; de uitvoer bevat daarom geen tekst van bronnen.
- **Uitvoer van `update`** kan tekst van bronnen bevatten. Zet er `::stop-commands::` met een willekeurige sleutel omheen, zodat GitHub die nooit als opdracht leest.
- `storingen` geeft `--result success` alleen als geen taak `failure` of `cancelled` is.

### 7.2 Overige workflows

- `wekelijks.yml`: contracttests (`pytest -m live tests/live`), `monitor.dataset` en `monitor.links` met `contents: read`, en daarna `storingen` zoals hierboven. Schrijft niets naar `data`. Eén run tegelijk (`concurrency: wekelijks`); de signalen worden ook bewaard als een controle vastloopt.
- `controle.yml`: blijft `contents: read`. Erbij komt een controle van nieuwe afhankelijkheden. Er wordt nooit `pull_request_target` gebruikt.
- `codeql.yml`: Python, JavaScript en Actions, met `security-events: write` alleen op die taak.
- Elke action staat vast op een commit-SHA, met de versie erachter als commentaar.

## 8. Tests

| Wie | Dekt |
|---|---|
| Backend | Afsluitcodes van `update`; bronstatus en `data_from` na een blokkade, storing en herstel; `overgeslagen`; fout tijdens normaliseren; teruggekeerd ID |
| Backend | `exports`: stabiele `guid` bij gewijzigde titel, unieke `guid`'s, geldige XML met vijandige tekst, HTML-escaping, formules, BOM, kolommen, licentie, dezelfde uitvoer bij dezelfde invoer |
| Backend | `incidents`: openen, bijwerken, sluiten, geen dubbele, vervalst issue van een ander, vijandige foutmelding. Alles met een nagebootste API |
| Frontend | Alle pagina's gebouwd uit `raw`, interne links, dossier zonder documentdatum, teruggekeerd ID, statuspagina bij elke status en bij een geblokkeerde run |
| Frontend | Browsertests op mobiel en desktop, licht en donker, met axe: zoeken, filters, tijdlijn, dossierpagina en statuspagina |
| QA | Onafhankelijke controle van deze contracten en van een build met de volledige dataset |

- Browsertests laden de site via een lokale webserver onder `/LexScope/`, niet via `file://`. Modules en `fetch` werken daar niet, en zo wordt het basispad meegetest.
- Tests gebruiken geen netwerk. Alleen tests met markering `live` doen dat.
- Nieuwe fixtures staan in het eigen testbestand, niet in `tests/conftest.py`.
