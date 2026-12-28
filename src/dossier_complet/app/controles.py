"""Contrôles d'un message avant qu'une personne le voie, et encore juste avant l'envoi."""

import re

from dossier_complet.app.modeles import Dossier
from dossier_complet.app.regles import charger_catalogue, charger_regles
from dossier_complet.utils.textes import MOIS, date_fr

DATE = re.compile(
    rf"\b\d{{1,2}}(?:er)?\s+(?:{'|'.join(MOIS)})(?:\s+\d{{4}})?|\b\d{{1,2}}[./]\d{{1,2}}(?:[./]\d{{2,4}})?\b|\b\d{{4}}-\d\d-\d\d\b", re.I
)
MONTANT = re.compile(r"\d[\d' ]*\s?(?:€|\$|francs?\b|euros?\b|CHF\b)|\bCHF\s?\d", re.I)
LIEN = re.compile(r"https?://|www\.", re.I)


def problemes(dossier: Dossier, objet: str, corps: str) -> list[str]:
    """Liste ce qui empêche l'envoi. Une liste vide veut dire que le message est acceptable."""
    regles, catalogue = charger_regles(), charger_catalogue()
    texte = f"{objet}\n{corps}"
    bas = texte.lower().replace("’", "'")
    trouves: list[str] = []

    if not corps.startswith(f"Bonjour {dossier.prenom}"):
        trouves.append(f"Le message doit commencer par « Bonjour {dossier.prenom} ».")
    if len(corps) > regles.longueur_maximum:
        trouves.append(f"Le message dépasse {regles.longueur_maximum} caractères.")
    for code, piece in catalogue.items():
        citee = piece["libelle"] in bas
        if code in dossier.manquantes and not citee:
            trouves.append(f"Pièce manquante non demandée : {piece['libelle']}.")
        if code not in dossier.manquantes and citee:
            trouves.append(f"Pièce demandée alors qu'elle est déjà reçue : {piece['libelle']}.")
    limite = date_fr(dossier.limite)
    if limite not in texte:
        trouves.append(f"La date limite manque : {limite}.")
    # « 12 janvier » sans l'année reste la bonne date.
    trouves += [f"Date inattendue : {m}." for m in DATE.findall(texte) if not limite.startswith(m)]
    if MONTANT.search(texte):
        trouves.append("Le message contient un montant.")
    if LIEN.search(texte):
        trouves.append("Le message contient un lien.")
    trouves += [f"Mot interdit : {mot}." for mot in regles.mots_interdits if mot in bas]
    if regles.signature not in corps:
        trouves.append(f"La signature manque : {regles.signature}.")
    return trouves
