"""Elke Nederlandse tekst heeft een Engelse, met dezelfde invulplekken en opmaak."""

import re
import tomllib

import pytest

from lexscope.model import Phase
from lexscope.normalize import texts as record_texts
from lexscope.site import english, keys
from lexscope.site import texts as site_texts
from lexscope.update import SOURCES

PARTS = tomllib.loads(english.TEXTS.read_text("utf-8"))
# Invulplekken van de website en van de dossiers, tags met hun attributen, en tekens als `&amp;`.
FIXED = re.compile(r"%\(\w+\)s|\{\w+\}|<[^>]*>|&\w+;|%(?!\()")


def fault(dutch: str, text: str) -> str | None:
    """Wat er mis is met een vertaling, of niets."""
    if not text.strip() or text != text.strip():
        return "leeg, of met spaties aan het begin of eind"
    if sorted(FIXED.findall(dutch)) != sorted(FIXED.findall(text)):
        return "andere invulplekken of opmaak"
    if ("<" in FIXED.sub("", text)) or (">" in FIXED.sub("", text)):
        return "losse punthaak"
    return None


def test_elke_tekst_van_de_website_heeft_een_vertaling_en_andersom():
    assert PARTS["website"].keys() == keys.collect().keys()


def test_elke_tekst_in_een_dossier_heeft_een_vertaling():
    own = {value for name, value in vars(record_texts).items() if name.isupper()}
    sources = {text for name, _, content in SOURCES.values() for text in (name, content)}
    assert own | sources | {str(phase) for phase in Phase} <= english.load().keys()


def test_geen_tekst_staat_er_twee_keer_met_een_andere_vertaling():
    assert not PARTS["website"].keys() & PARTS["dossiers"].keys()


def test_vertalingen_houden_hun_invulplekken_en_opmaak():
    faults = {dutch: fault(dutch, text) for dutch, text in english.load().items()}
    assert {dutch: found for dutch, found in faults.items() if found} == {}


@pytest.mark.parametrize(
    "text",
    [
        "",
        " Based on %(regeling)s",
        "Based on",
        "Based on %(rule)s",
        "Based on <b>%(regeling)s</b>",
        "Based on %(regeling)s <",
        "Based on %(regeling)s and %(regeling)s",
    ],
)
def test_een_foute_vertaling_valt_op(text):
    assert fault("Rust op %(regeling)s", text)


def test_maanden_blijven_twaalf_in_dezelfde_volgorde():
    for dutch in (site_texts.MONTHS, site_texts.BROWSER["tijdlijn"]["shortMonths"]):
        assert len(english.translate(dutch).split()) == 12
    assert english.translate(site_texts.MONTHS).split()[4] == "May"


def test_een_onbekende_tekst_is_een_fout():
    with pytest.raises(KeyError):
        english.translate("Deze tekst bestaat niet")
