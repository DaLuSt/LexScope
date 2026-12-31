"""De dataset als JSON-bestanden, klaar voor een aparte Git-branch.

dossiers/nl/2026.json    dossiers per herkomst en jaar van de eerste gebeurtenis
wijzigingen/2026-12.json waargenomen wijzigingen per maand
ruw/bwb.json             laatst goede antwoord per bron
voorhang.json            zaken in voorhang, los van de dossiers en met een eigen toestand
uitvoeringsregels.json   uitvoeringsregels van de EU die nog ingaan, op dezelfde manier
bronnen.json             toestand van de bronnen
meta.json                versie van de regels, aantallen en vervangen dossiers
"""

import json
import os
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Dataset:
    records: dict[str, dict] = field(default_factory=dict)
    raw: dict[str, object] = field(default_factory=dict)
    sources: dict[str, dict] = field(default_factory=dict)
    meta: dict = field(default_factory=dict)
    # Alleen om te lezen; `write` slaat deze lijsten over.
    voorhang: dict = field(default_factory=dict)
    eu_rules: dict = field(default_factory=dict)


def read(root: Path) -> Dataset:
    records: dict[str, dict] = {}
    for path in sorted(root.glob("dossiers/*/*.json")):
        records.update((item["id"], _upgrade(item)) for item in _load(path))
    return Dataset(
        records=records,
        raw={path.stem: _load(path) for path in sorted(root.glob("ruw/*.json"))},
        sources=_load(root / "bronnen.json", {}),
        meta=_load(root / "meta.json", {}),
        voorhang=read_voorhang(root),
        eu_rules=_load(root / "uitvoeringsregels.json", {}),
    )


def _upgrade(record: dict) -> dict:
    """Datasets van voor 26 december 2026 hebben een leeg veld `sectors` en geen trefwoorden."""
    record.pop("sectors", None)
    return {"eurovoc": [], **record}


def write(root: Path, dataset: Dataset, changes: list[dict], today: str) -> None:
    """Vervang de dataset. Roep dit alleen aan als alle controles geslaagd zijn."""
    groups: dict[str, list[dict]] = defaultdict(list)
    for key in sorted(dataset.records):
        record = dataset.records[key]
        groups[f"dossiers/{record['origin']}/{_year(record)}.json"].append(record)
    files: dict[str, object] = dict(groups)
    files |= {f"ruw/{name}.json": data for name, data in dataset.raw.items()}
    if changes:
        log = f"wijzigingen/{today[:7]}.json"
        files[log] = _load(root / log, []) + changes
    files["meta.json"] = dataset.meta
    for name, data in files.items():
        _save(root / name, data)
    for path in root.glob("dossiers/*/*.json"):
        if path.relative_to(root).as_posix() not in files:
            path.unlink()
    write_sources(root, dataset.sources)


def write_sources(root: Path, sources: dict[str, dict]) -> None:
    """De toestand van de bronnen wordt ook bijgewerkt als er niet gepubliceerd wordt."""
    _save(root / "bronnen.json", sources)


def read_voorhang(root: Path) -> dict:
    """De voorhangzaken in `items`, met hun toestand. Leeg als er nog nooit iets is opgeslagen."""
    return _load(root / "voorhang.json", {})


def write_voorhang(root: Path, voorhang: dict) -> None:
    _save(root / "voorhang.json", voorhang)


def write_eu_rules(root: Path, eu_rules: dict) -> None:
    _save(root / "uitvoeringsregels.json", eu_rules)


def _year(record: dict) -> str:
    dates = [item["date"] for item in (*record["events"], *record["documents"]) if item["date"]]
    return min(dates)[:4] if dates else "onbekend"


def _load(path: Path, default: object = None):
    if default is not None and not path.exists():
        return default
    return json.loads(path.read_text("utf-8"))


def _save(path: Path, data: object) -> None:
    """Schrijf eerst naar een tijdelijk bestand, zodat een onderbreking niets half achterlaat."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", "utf-8")
    os.replace(temporary, path)
