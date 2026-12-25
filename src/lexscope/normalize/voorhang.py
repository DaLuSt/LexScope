"""Zaken van de Tweede Kamer waarin een ontwerp is voorgelegd: voorhang en nahang.

Dit zijn geen dossiers. De bron zegt niet of het om een AMvB gaat en noemt de latere publicatie
niet, dus er is geen koppeling met een dossier.
"""

from lexscope.normalize.netherlands import document_url

LETTER = "Brief regering"


def normalize(cases: list[dict]) -> tuple[list[dict], list[str]]:
    """Geef de lijst, nieuwste brief eerst, en de nummers van zaken zonder precies één brief."""
    items, left_out = [], []
    for case in cases:
        letters = [item for item in case["Document"] if item["Soort"] == LETTER]
        if len(letters) != 1:
            left_out.append(case["Nummer"])
            continue
        items.append(
            {
                "id": case["Nummer"],
                "subject": " ".join(case["Onderwerp"].split()),
                "article": " ".join(case["Voorhang"].split()),
                "date": letters[0]["Datum"][:10],
                "end_date": case["Termijn"][:10] if case["Termijn"] else None,
                "url": document_url(letters[0]["Nummer"]),
            }
        )
    items.sort(key=lambda item: (item["date"], item["id"]), reverse=True)
    return items, sorted(left_out)
