"""Petits outils sur les textes : empreinte, différences, dates en français."""

import difflib
import hashlib
from datetime import date

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


def empreinte(destinataire: str, objet: str, corps: str) -> str:
    """Identifie un message exact. Un seul caractère changé donne une autre empreinte."""
    return hashlib.sha256("\x1f".join((destinataire, objet, corps)).encode()).hexdigest()[:16]


def differences(avant: str, apres: str) -> str:
    """Montre ce qui change entre deux versions, comme dans une revue de code."""
    lignes = difflib.unified_diff(avant.splitlines(), apres.splitlines(), "avant", "après", lineterm="", n=1)
    return "\n".join(lignes)


def date_fr(jour: date) -> str:
    return f"{'1er' if jour.day == 1 else jour.day} {MOIS[jour.month - 1]} {jour.year}"
