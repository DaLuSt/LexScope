"""Signalen van een controle: wat is er mis, en wat is hersteld.

Is iets niet vast te stellen, dan hoort er geen signaal te zijn.
"""

import json
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class Signal:
    source: str
    kind: str
    active: bool
    message: str = ""


def write(path: Path, signals: Iterable[Signal]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = [asdict(signal) for signal in signals]
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", "utf-8")
