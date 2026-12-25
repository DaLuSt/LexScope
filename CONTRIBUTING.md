# Bijdragen

Fouten in gegevens, ideeën en verbeteringen zijn welkom.

- **Fout in een dossier?** Open een [issue](https://github.com/DaLuSt/LexScope/issues) met het adres van de dossierpagina en een link naar de officiële bron.
- **Idee?** Kijk eerst in de [roadmap](ROADMAP.md) of het er al staat. Nieuwe functionaliteit wordt pas gebouwd na een besluit van de eigenaar.
- **Kwetsbaarheid?** Zie [SECURITY.md](SECURITY.md).

## Code

Installeren staat in de [README](README.md). Voor een pull request:

```bash
ruff check . && ruff format --check .
pytest               # zonder netwerk
pytest -m browser    # in een echte browser
```

Raak je een koppeling, draai dan ook `pytest -m live tests/live`.

- Houd een pull request klein en over één onderwerp.
- Een fout herstel je met een test die eerst faalt.
- Een testvoorbeeld is een echt, ingekort antwoord van de bron, zonder namen van personen.
- Voeg geen afhankelijkheid toe als de standaardbibliotheek volstaat.
- Teksten op de website en in de documentatie zijn Nederlands, kort en neutraal.
- Een mens keurt wijzigingen goed aan het gegevensmodel, de koppelingen, de statusregels en de workflows.

Met een bijdrage ga je ermee akkoord dat die onder de [MIT-licentie](LICENSE) valt.
