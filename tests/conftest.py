import json
from pathlib import Path

import pytest

from tests.test_normalize_europe import act, proposal
from tests.test_normalize_netherlands import law

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def fixture_bytes():
    return lambda name: (FIXTURES / name).read_bytes()


@pytest.fixture
def raw(fixture_bytes):
    """Twee echte wetsvoorstellen, dertig AMvB's en een EU-voorstel met en zonder handeling."""
    names = ("zaak-36932-aangenomen", "zaak-36777-verworpen")
    bills = [json.loads(fixture_bytes(f"tweedekamer/{name}.json"))["value"][0] for name in names]
    publications = [law(f"stb-2026-{n}", type="AMvB", dossiers=[]) for n in range(1, 31)]
    pending = proposal(celex="52025PC0002", procedure=["2025/0002/COD"])
    return {
        "tweede-kamer": bills,
        "officiele-publicaties": publications,
        "bwb": {
            "regulations": {item["id"]: ["BWBR0000001"] for item in publications},
            "changes": {
                "BWBR0000001": [
                    {
                        "publication": item["id"],
                        "date": "2027-01-01",
                        "change": "wijziging",
                        "commencement": [],
                        "dossiers": [],
                    }
                    for item in publications
                ]
            },
        },
        "eu-cellar": {
            "proposals": {"52025PC0001": proposal(), "52025PC0002": pending},
            "acts": {"32026R0001": act()},
            "measures": [],
            "labels": {},
        },
    }
