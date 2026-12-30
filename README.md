# LexScope

Wetgevingsmonitor Nederland & Europa.

**Bekijk de website: [dalust.github.io/LexScope](https://dalust.github.io/LexScope/)**

LexScope is een openbare website die Nederlandse en Europese wetgeving volgt, van het eerste voorstel tot en met de inwerkingtreding. De gegevens worden elke nacht bijgewerkt. Het project is nog in opbouw.

> LexScope is een onafhankelijk informatieplatform. De getoonde informatie is gebaseerd op beschikbare openbare bronnen en vormt geen officiële publicatie of juridisch advies. Raadpleeg altijd de officiële bron voor actuele en juridisch bindende informatie.

## Wat er nu is

- Koppelingen die ruwe gegevens ophalen bij de Tweede Kamer, het Staatsblad, het Basiswettenbestand en het EU-publicatiebureau.
- Een gegevensmodel en regels die ruwe gegevens omzetten naar dossiers met tijdlijn en status.
- Een controleketen die nieuwe gegevens pas opslaat als ze kloppen, met een wijzigingslog en behoud van de laatst goede versie.
- Een website met dashboard, dossierpagina's, zoeken en filters, een tijdlijn en een statuspagina voor de bronnen, als statische HTML.
- Dezelfde website in het Engels, onder [`/en/`](https://dalust.github.io/LexScope/en/). Titels van Nederlandse dossiers blijven Nederlands.
- Sectoren bij dossiers, afgeleid van officiële onderwerpen met een vaste tabel.
- Een agenda met komende ingangsdatums en omzettingstermijnen, om je op te abonneren: [`agenda.ics`](https://dalust.github.io/LexScope/agenda.ics).
- RSS-feeds, voor alles en per sector, en een CSV- en JSON-export van alle dossiers, bij elke publicatie bijgewerkt.
- Een dagelijkse workflow die de gegevens bijwerkt, op branch `data` opslaat en de website publiceert.
- Een wekelijkse workflow die de bronnen, de opgeslagen dataset en links naar de bronnen nakijkt.
- Storingsissues: GitHub-issues met label `storing`, die vanzelf opengaan bij een probleem en dichtgaan bij herstel.
- Een controle die test of de vier bronnen antwoorden met de verwachte structuur.
- Geautomatiseerde tests met echte, vastgelegde bronantwoorden.

## Installeren

Vereist Python 3.13 of nieuwer.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e ".[dev,browser]"
playwright install chromium
```

| Opdracht | Doel |
|---|---|
| `pytest` | Tests, zonder netwerk |
| `pytest -m browser` | Browsertests, met toegankelijkheidscontrole. Een andere browser: `BROWSER=firefox` of `BROWSER=webkit` ervoor, na `playwright install` van die browser |
| `ruff check . && ruff format --check .` | Codestijl |
| `pytest -m live` | Contracttests tegen de echte bronnen |
| `python -m lexscope.monitor.reachability` | Snelle controle of de bronnen antwoorden |
| `python -m lexscope.update --data dataset` | Alles ophalen, controleren en opslaan in de map `dataset` (ongeveer tien minuten) |
| `python -m lexscope.site.build --data dataset --out build/site` | De website maken |
| `python -m http.server -d build/site` | De website bekijken op http://localhost:8000 |
| `python -m lexscope.monitor.dataset --data dataset --signals build/dataset.json` | De opgeslagen dataset nakijken |
| `python -m lexscope.monitor.links --data dataset --signals build/links.json` | Dode links naar de bronnen zoeken (tien minuten of langer) |

`update` en de twee controles geven afsluitcode 3 bij een inhoudelijke uitkomst: er is niets opgeslagen, of er is iets gevonden. Elke andere code dan 0 of 3 is een programmafout.

## Documentatie

| Document | Inhoud |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | Onderdelen en gegevensstroom |
| [DATA_MODEL.md](DATA_MODEL.md) | Dossiers, gebeurtenissen en fasen |
| [SOURCES.md](SOURCES.md) | Bronnen, koppelingen en hergebruik van gegevens |
| [DATA_QUALITY.md](DATA_QUALITY.md) | Controles op nieuwe gegevens |
| [LIMITATIONS.md](LIMITATIONS.md) | Wat ontbreekt of onzeker is |
| [OPERATIONS.md](OPERATIONS.md) | Instellen, dagelijkse werking en afwijkingen accepteren |
| [TROUBLESHOOTING.md](TROUBLESHOOTING.md) | Storingen oplossen en herstellen |
| [SECURITY.md](SECURITY.md) | Beveiliging, en een kwetsbaarheid melden |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Bijdragen |
| [AGENTS.md](AGENTS.md) | Instructies voor AI-coding agents |
| [ROADMAP.md](ROADMAP.md) | Wat er nog komt |

Achtergrond: [opleverrapport](docs/oplevering-mvp.md), [bronnenonderzoek](docs/onderzoek/fase-1-bronnenonderzoek.md), [architectuurvoorstel](docs/onderzoek/fase-2-architectuurvoorstel.md) en [afspraken tussen onderdelen](docs/contracten.md).

## Licentie

De software valt onder de [MIT-licentie](LICENSE). Die geldt niet voor de gegevens: de Nederlandse bronnen gebruiken CC0 1.0 en voor EU-inhoud geldt CC BY 4.0. Zie [SOURCES.md](SOURCES.md#hergebruik-van-de-gegevens).
