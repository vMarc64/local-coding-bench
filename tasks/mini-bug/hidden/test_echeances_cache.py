import datetime as dt
from echeances import prochaine_echeance as p


def test_decembre_jour_proche():
    assert p(dt.date(2026, 12, 3), 20) == dt.date(2026, 12, 20)


def test_decembre_suivant():
    assert p(dt.date(2026, 12, 31), 15) == dt.date(2027, 1, 15)


def test_novembre_30():
    assert p(dt.date(2026, 11, 10), 31) == dt.date(2026, 11, 30)


def test_bissextile():
    assert p(dt.date(2028, 2, 1), 30) == dt.date(2028, 2, 29)


def test_janvier_depuis_decembre_mois_court():
    assert p(dt.date(2026, 12, 31), 31) == dt.date(2026, 12, 31)


def test_fevrier_suivant():
    assert p(dt.date(2027, 1, 31), 30) == dt.date(2027, 2, 28)
