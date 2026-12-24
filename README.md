# LexScope

Wetgevingsmonitor Nederland & Europa.

LexScope wordt een openbare website die Nederlandse en Europese wetgeving volgt, van het eerste voorstel tot en met de inwerkingtreding. Het project is in opbouw: er is nog geen website en er worden nog geen gegevens gepubliceerd.

> LexScope is een onafhankelijk informatieplatform. De getoonde informatie is gebaseerd op beschikbare openbare bronnen en vormt geen officiële publicatie of juridisch advies. Raadpleeg altijd de officiële bron voor actuele en juridisch bindende informatie.

## Wat er nu is

- Een controle die test of de vier bronnen antwoorden met de verwachte structuur.
- Geautomatiseerde tests met echte, vastgelegde bronantwoorden.

## Installeren

Vereist Python 3.13 of nieuwer.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e ".[dev]"
```

| Opdracht | Doel |
|---|---|
| `pytest` | Tests, zonder netwerk |
| `ruff check . && ruff format --check .` | Codestijl |
| `python -m lexscope.monitor.reachability` | Bronnen live controleren |

## Documentatie

- [Bronnenonderzoek](docs/onderzoek/fase-1-bronnenonderzoek.md)
- [Architectuurvoorstel](docs/onderzoek/fase-2-architectuurvoorstel.md)
- [Roadmap](ROADMAP.md)

## Licentie

De software valt onder de [MIT-licentie](LICENSE). Die geldt niet voor de gegevens: de Nederlandse bronnen gebruiken CC0 1.0 en voor EU-inhoud geldt CC BY 4.0. Zie het bronnenonderzoek voor de onderbouwing.
