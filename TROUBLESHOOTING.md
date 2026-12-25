# Storingen oplossen

Bij twijfel hoef je niets te doen: de website blijft staan met de laatst goede gegevens.

| Je ziet | Oorzaak | Wat je doet |
|---|---|---|
| Issue "Storing bij bron" | De bron antwoordt niet, of met een andere structuur | Eén of twee dagen afwachten. Noemt de melding een ontbrekend veld, dan is de bron veranderd en moet de koppeling worden aangepast |
| Issue "Afwijkende gegevens van bron" | Veel records ontbreken of zijn nieuw, of de gegevens geven een fout of te veel wijzigingen. De andere bronnen gaan door | [Afwijking nakijken](OPERATIONS.md#een-grote-afwijking-accepteren) |
| Dezelfde melding noemt voorstellen die "hun procedurenummer of status" missen | Het EU-endpoint is zelf onvolledig, zoals op 25 december 2026 | Afwachten. De vorige gegevens blijven staan en een volgende run herstelt het vanzelf |
| Issue "Nieuwe gegevens zijn niet opgeslagen" | Er is een fout of er veranderde te veel tegelijk, en dat ligt niet duidelijk aan één bron | De reden staat in het issue. Bij "verwerking mislukt" staat de volledige fout in het logboek van de run |
| Issue "Dossiers ontbreken in de bron" | Een dossier ontbreekt minstens drie keer op rij | Opzoeken bij de bron. Het dossier blijft op de website staan, zie [#28](https://github.com/DaLuSt/LexScope/issues/28) |
| Issue "Dode links naar bron" | Een officiële pagina bestaat niet meer | Link opzoeken; bij veel dode links is het adres van de bron veranderd |
| Issue "Dagelijkse workflow mislukt" | Fout in de code, op GitHub of in de instellingen | Logboek van de run openen en kijken welke taak rood is |
| De eerste run is groen, maar `publiceren` is overgeslagen en de site geeft een 404 | Een bron gaf geen bruikbaar antwoord. Een eerste dataset heeft alle vier de bronnen nodig | Bekijk de stap "Dataset bijwerken" voor de bron, en start **Dagelijks** later opnieuw |
| Taak `publiceren` mislukt direct | GitHub Pages staat niet op "GitHub Actions" | [Instelling aanpassen](OPERATIONS.md#eenmalig-instellen) en de run opnieuw starten |
| Taak `opslaan` weigert te pushen | `data` is intussen veranderd, of een regel houdt de bot tegen | Een nieuwe run starten; blijft het misgaan, dan de regels voor `data` nakijken |
| De website is ouder dan twee dagen | De dagelijkse workflow draait niet | Onder Actions kijken of de workflow is uitgezet |

Start na een mislukking liever een **nieuwe run** dan "Re-run jobs": een nieuwe run begint met de actuele gegevens.

## Lokaal nazoeken

```bash
python -m lexscope.monitor.reachability            # Antwoorden de bronnen?
pytest -m live tests/live                          # Klopt hun structuur nog?
python -m lexscope.update --data dataset           # De hele keten
```

## Herstellen

- **Verkeerde gegevens gepubliceerd.** Zet `data` met een nieuwe commit terug naar een goede versie. Gebruik geen force-push. Start daarna Dagelijks.
- **Branch `data` kwijt.** Zoek de laatste commit in het logboek van de taak `opslaan` en maak de branch opnieuw vanaf die commit. Lukt dat niet, dan maakt een nieuwe run een volledige dataset, maar het wijzigingslog en de eerste ophaaldatums zijn dan weg.
- **Een bron is blijvend veranderd.** Leg een nieuw voorbeeldantwoord vast in `tests/fixtures`, pas de koppeling aan en verhoog `RULES_VERSION` als de betekenis van gegevens verandert.
