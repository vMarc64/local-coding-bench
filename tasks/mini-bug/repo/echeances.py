"""Calcul de la prochaine échéance mensuelle d'une facture."""
import datetime as dt


def prochaine_echeance(depuis: dt.date, jour: int) -> dt.date:
    """Prochaine date (>= depuis) tombant le `jour` du mois ; si le mois est trop court, dernier jour du mois."""
    annee, mois = depuis.year, depuis.month
    if depuis.day > jour:
        mois += 1
        if mois > 12:
            mois = 1
    dernier = (dt.date(annee + (mois == 12), mois % 12 + 1, 1) - dt.timedelta(days=1)).day
    return dt.date(annee, mois, min(jour, dernier))
