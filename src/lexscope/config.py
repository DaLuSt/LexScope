"""Instellingen uit `config.toml`."""

import tomllib
from dataclasses import dataclass
from datetime import date
from pathlib import Path


@dataclass(frozen=True)
class Limits:
    decrease: float
    increase: float
    status_changes: float
    date_changes: float
    relation_changes: float
    title_changes: float
    min_dossiers: int
    missing_checks: int


@dataclass(frozen=True)
class Config:
    since: date
    limits: Limits
    page_size: dict[str, int]  # In kB, per soort pagina


def load(path: Path) -> Config:
    data = tomllib.loads(path.read_text("utf-8"))
    return Config(since=data["since"], limits=Limits(**data["limits"]), page_size=data["page_size"])
