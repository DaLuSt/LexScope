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

### Een tekst toevoegen of wijzigen

De website is er in het Nederlands en het Engels. De Nederlandse tekst is daarbij de sleutel. Zet een tekst dus nooit kaal in een sjabloon of script:

| Waar | Zo |
|---|---|
| Sjabloon, gewone tekst | `{{ _("Alle dossiers") }}` |
| Sjabloon, met een link of een waarde | `{% trans aantal=rows\|length %}{{ aantal }} dossiers{% endtrans %}` |
| Sjabloon, tekst uit een bron | met het filter `bron`: `{{ event.label\|bron }}`. Dat zegt een schermlezer op een Engelse pagina wat Nederlands is |
| Script | in `BROWSER` in `site/texts.py`, bij de juiste pagina; in het script `texts.naam` |
| Namen van fasen, typen, bronnen, kerncijfers en filters, en teksten voor RSS | in `site/texts.py`, per soort |

- Schrijf hele zinnen. Plak een zin niet uit stukken aan elkaar, want in een andere taal is de volgorde anders.
- Bij een enkelvoud en een meervoud schrijf je beide zinnen uit: met `{% pluralize %}` in een sjabloon, of als paar in `texts.py`.
- Zet de Engelse tekst erbij in `site/engels.toml`, met dezelfde invulplekken en opmaak. Een mens keurt elke vertaling goed, ook als alle controles groen zijn. Titels en andere gegevens uit een bron horen daar niet: LexScope vertaalt die niet zelf. Zonder Engelse tekst stopt de build.
- `pytest` bouwt de site ook in een namaaktaal en wijst zo een vergeten tekst aan. `python -m lexscope.site.keys` toont alle teksten met hun plek.

Met een bijdrage ga je ermee akkoord dat die onder de [MIT-licentie](LICENSE) valt.
