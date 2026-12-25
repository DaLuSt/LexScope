import re

from lexscope.normalize import texts

TEXTS = [value for name, value in vars(texts).items() if name.isupper()]


def test_elke_ingevulde_tekst_is_aan_precies_een_vaste_tekst_te_herkennen():
    """Een vertaling zoekt de vaste tekst bij wat er in een dossier staat."""
    patterns = [re.sub(r"\\\{\w+\\\}", ".+", re.escape(text)) for text in TEXTS]
    for text in TEXTS:
        filled = re.sub(r"\{\w+\}", "36800, 36801", text)
        assert sum(bool(re.fullmatch(pattern, filled)) for pattern in patterns) == 1, text
