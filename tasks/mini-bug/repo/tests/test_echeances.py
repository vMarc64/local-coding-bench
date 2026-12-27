import datetime as dt
from echeances import prochaine_echeance as p


def test_meme_mois():
    assert p(dt.date(2026, 3, 5), 20) == dt.date(2026, 3, 20)


def test_mois_suivant():
    assert p(dt.date(2026, 3, 25), 20) == dt.date(2026, 4, 20)


def test_mois_court():
    assert p(dt.date(2026, 2, 3), 31) == dt.date(2026, 2, 28)


def test_decembre_vers_janvier():
    assert p(dt.date(2026, 12, 25), 10) == dt.date(2027, 1, 10)
