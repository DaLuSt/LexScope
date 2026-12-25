"""De Engelse versie van de vaste teksten, uit `engels.toml`.

Een mens keurt elke vertaling goed. Ontbreekt er een, dan stopt de build: een pagina met twee
talen door elkaar is geen Engelse pagina.
"""

import tomllib
from functools import cache
from pathlib import Path

TEXTS = Path(__file__).with_name("engels.toml")


@cache
def load() -> dict[str, str]:
    """De Engelse tekst bij elke Nederlandse, uit beide delen van het bestand."""
    parts = tomllib.loads(TEXTS.read_text("utf-8"))
    return {dutch: text for part in parts.values() for dutch, text in part.items()}


def translate(text: str) -> str:
    """De Engelse vaste tekst. Een onbekende tekst geeft een `KeyError`."""
    return load()[text]
