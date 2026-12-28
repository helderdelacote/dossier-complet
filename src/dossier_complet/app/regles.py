"""Règles de relance : du code simple, testable, sans modèle."""

from dataclasses import dataclass
from datetime import date
from functools import lru_cache

import yaml

from dossier_complet.app.modeles import Action, AnalyseReponse, Decision, Dossier
from dossier_complet.config.settings import DONNEES


@dataclass(frozen=True)
class Regles:
    jours_entre_deux_relances: int
    relances_maximum: int
    urgent_si_limite_dans_jours: int
    longueur_maximum: int
    mots_interdits: list[str]
    signature: str


@lru_cache
def charger_regles() -> Regles:
    return Regles(**yaml.safe_load((DONNEES / "regles.yaml").read_text(encoding="utf-8")))


@lru_cache
def charger_catalogue() -> dict[str, dict[str, str]]:
    return yaml.safe_load((DONNEES / "catalogue.yaml").read_text(encoding="utf-8"))["pieces"]


def _compter(nombre: int, un: str, plusieurs: str) -> str:
    return f"{nombre} {un if nombre < 2 else plusieurs}"


def decider(dossier: Dossier, aujourdhui: date) -> Decision:
    """Donne la suite d'un dossier. L'ordre des tests est l'ordre des priorités."""
    regles = charger_regles()
    reste = (dossier.limite - aujourdhui).days
    ton = "urgent" if reste <= regles.urgent_si_limite_dans_jours else "ferme" if dossier.relances else "cordial"

    def suite(action: Action, motif: str) -> Decision:
        return Decision(action=action, motif=motif, ton=ton)

    if dossier.motif_humain:
        return suite(Action.HUMAIN, dossier.motif_humain)
    if not dossier.manquantes:
        return suite(Action.RIEN, "Toutes les pièces sont là.")
    if dossier.pieces_annoncees:
        return suite(Action.VERIFIER, "La personne dit avoir envoyé des pièces : les ouvrir d'abord.")
    # Une question ne fait pas passer outre ces deux limites : c'est alors une personne qui répond.
    if reste < 0:
        return suite(Action.HUMAIN, "La date limite est dépassée.")
    if dossier.relances >= regles.relances_maximum:
        return suite(Action.HUMAIN, f"Déjà {dossier.relances} relances sans résultat.")
    if dossier.question:
        return suite(Action.REPONDRE, f"Question reçue : {dossier.question}")
    if dossier.attendre_jusqu_au and aujourdhui <= dossier.attendre_jusqu_au:
        return suite(Action.ATTENDRE, f"Pièces promises pour le {dossier.attendre_jusqu_au.isoformat()}.")
    if dossier.derniere_relance:
        depuis = (aujourdhui - dossier.derniere_relance).days
        if depuis < regles.jours_entre_deux_relances:
            return suite(Action.ATTENDRE, f"Dernière relance il y a {_compter(depuis, 'jour', 'jours')}.")
    return suite(
        Action.RELANCER,
        f"{_compter(len(dossier.manquantes), 'pièce manquante', 'pièces manquantes')}, {_compter(reste, 'jour', 'jours')} avant la limite.",
    )


def date_promise(analyse: AnalyseReponse, dossier: Dossier, aujourdhui: date) -> date | None:
    """Date jusqu'à laquelle attendre : seulement si chaque pièce manquante a une date valable avant la limite."""
    dates: dict[str, date] = {}
    for promesse in analyse.promesses:
        try:
            jour = date.fromisoformat(promesse.date or "")
        except ValueError:
            continue
        if aujourdhui <= jour <= dossier.limite:
            dates[promesse.piece] = jour
    return max(dates.values()) if dossier.manquantes and set(dossier.manquantes) <= set(dates) else None


def suite_reponse(analyse: AnalyseReponse, dossier: Dossier, aujourdhui: date) -> Action:
    """Transforme ce que le modèle a compris en une action. Le doute va toujours vers une personne."""
    if analyse.besoin_humain != "aucun":
        return Action.HUMAIN
    if set(analyse.pieces_jointes) & set(dossier.manquantes):
        return Action.VERIFIER
    if analyse.question:
        return Action.REPONDRE
    if date_promise(analyse, dossier, aujourdhui):
        return Action.ATTENDRE
    return Action.RELANCER
