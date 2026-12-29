"""De scripts gebruiken niets wat de oudste ondersteunde browsers niet kennen.

De website ondersteunt Safari 15, Firefox 89 en Chrome 89, alle uit 2021: de eerste versies
met `await` buiten een functie. De lijst hieronder is van wat later kwam, volgens de gegevens van
MDN. Ze is niet volledig: voeg toe wat iemand wil gebruiken en te nieuw is.
"""

import re

import pytest

from lexscope.site.build import HERE

TOO_NEW = {
    "Array.at": r"\.at\(",
    "toReversed, toSorted en toSpliced": r"\.to(?:Reversed|Sorted|Spliced)\(",
    "findLast": r"\.findLast(?:Index)?\(",
    "Object.hasOwn": r"\bhasOwn\(",
    "Object.groupBy en Map.groupBy": r"\bgroupBy\(",
    "structuredClone": r"\bstructuredClone\(",
    "Promise.withResolvers": r"\bwithResolvers\(",
    "Array.fromAsync": r"\bfromAsync\(",
    # Mag wel als het zonder ook werkt: `AbortSignal.timeout?.(…)`.
    "AbortSignal.timeout zonder uitweg": r"AbortSignal\.(?:timeout|any)\(",
    "terugkijken in een zoekpatroon": r"\(\?<[=!]",
    "vlag v in een zoekpatroon": r"/[dgimsuy]*v[dgimsuy]*[.,;)]",
    "import met kenmerken": r"\bimport\b[^;\n]*\bwith\s*\{",
}


def too_new(text):
    return [name for name, pattern in TOO_NEW.items() if re.search(pattern, text)]


@pytest.mark.parametrize(
    ("script", "found"),
    [
        ("rows.at(-1)", ["Array.at"]),
        ("[...years].toReversed()", ["toReversed, toSorted en toSpliced"]),
        ("AbortSignal.timeout(30_000)", ["AbortSignal.timeout zonder uitweg"]),
        ("AbortSignal.timeout?.(30_000)", []),
        ("text.match(/(?<!a)b/)", ["terugkijken in een zoekpatroon"]),
        ("text.match(/(?<naam>b)/)", []),
        ("text.replace(/[a--b]/gv, x)", ["vlag v in een zoekpatroon"]),
        ("[...years].reverse(); format(a); text.replace(/a/gu, b)", []),
    ],
)
def test_controle_herkent_wat_te_nieuw_is(script, found):
    assert too_new(script) == found


@pytest.mark.parametrize("path", sorted((HERE / "static").glob("*.js")), ids=lambda path: path.name)
def test_script_werkt_in_de_oudste_ondersteunde_browsers(path):
    assert too_new(path.read_text("utf-8")) == []
