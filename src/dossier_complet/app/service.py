"""Enchaîne les règles, le modèle, les contrôles et la base. Les outils MCP et le terminal passent tous par ici."""

import logging
from collections.abc import Callable
from datetime import date

from dossier_complet.app.controles import problemes
from dossier_complet.app.ia import Modele, ModeleIndisponible, creer_modele, texte_type
from dossier_complet.app.modeles import Action, AnalyseReponse, Brouillon, Decision, Dossier
from dossier_complet.app.regles import charger_catalogue, date_promise, decider, suite_reponse
from dossier_complet.config.settings import Settings, get_settings
from dossier_complet.utils.base import Base
from dossier_complet.utils.textes import differences

journal = logging.getLogger(__name__)
LONGUEUR_REPONSE = 5000


class Refus(ValueError):
    """L'opération est interdite par les règles. Le message dit pourquoi et quoi faire."""


class Service:
    def __init__(self, reglages: Settings, fabrique: Callable[[Settings], Modele] = creer_modele) -> None:
        self.reglages = reglages
        self.base = Base(reglages.base_sqlite)
        self.base.installer(self.aujourdhui)
        self._fabrique = fabrique
        self._modele: Modele | None = None

    @property
    def aujourdhui(self) -> date:
        return self.reglages.aujourdhui()

    @property
    def modele(self) -> Modele:
        """Créé au premier besoin : lister et analyser les dossiers marche sans clé."""
        if self._modele is None:
            self._modele = self._fabrique(self.reglages)
        return self._modele

    def decision(self, dossier: Dossier) -> Decision:
        return decider(dossier, self.aujourdhui)

    async def analyser_reponse(self, dossier_id: str, texte: str) -> tuple[AnalyseReponse, Action, Dossier]:
        dossier = self.base.dossier(dossier_id)
        if not texte.strip():
            raise Refus("La réponse est vide.")
        if len(texte) > LONGUEUR_REPONSE:
            raise Refus(f"La réponse dépasse {LONGUEUR_REPONSE} caractères : la faire lire par une personne.")
        analyse = await self.modele.analyser(dossier, texte, self.aujourdhui)
        action = suite_reponse(analyse, dossier, self.aujourdhui)
        self.base.noter_reponse(
            dossier_id,
            attendre=date_promise(analyse, dossier, self.aujourdhui) if action is Action.ATTENDRE else None,
            question=analyse.question if action is Action.REPONDRE else None,
            humain=f"Réponse à lire par une personne : {analyse.besoin_humain}." if action is Action.HUMAIN else None,
            annoncees=action is Action.VERIFIER,
            action=action.value,
            pieces_jointes=analyse.pieces_jointes,
            besoin_humain=analyse.besoin_humain,
        )
        dossier = self.base.dossier(dossier_id)
        # Les limites du dossier (date, nombre de relances) passent avant ce que dit la réponse.
        if self.decision(dossier).action is Action.HUMAIN:
            action = Action.HUMAIN
        return analyse, action, dossier

    async def preparer(self, dossier_id: str, consigne: str = "") -> tuple[Brouillon, list[str]]:
        """Rédige, contrôle, redemande une fois si besoin, puis se rabat sur le texte type."""
        dossier = self.base.dossier(dossier_id)
        decision = self.decision(dossier)
        if decision.action not in (Action.RELANCER, Action.REPONDRE):
            raise Refus(f"Pas de message pour {dossier_id} : action « {decision.action} ». {decision.motif}")
        remarques: list[str] = []
        corrections = [consigne] if consigne else []
        for _ in range(2):
            try:
                redaction = await self.modele.rediger(dossier, decision.ton, corrections)
            except ModeleIndisponible as erreur:
                remarques.append(str(erreur))
                break
            trouves = problemes(dossier, redaction.objet, redaction.corps)
            if not trouves:
                return self.base.proposer(dossier, redaction.objet, redaction.corps, "modele"), remarques
            remarques += trouves
            corrections = ([consigne] if consigne else []) + trouves
        journal.warning("Texte type utilisé pour %s : %s", dossier_id, "; ".join(remarques))
        secours = texte_type(dossier, decision.ton)
        remarques.append("Le texte type du centre a été utilisé à la place du modèle.")
        return self.base.proposer(dossier, secours.objet, secours.corps, "texte_type"), remarques

    def modifier(self, brouillon_id: int, objet: str, corps: str) -> tuple[Brouillon, str]:
        """Remplace un brouillon ouvert par une nouvelle version, contrôlée elle aussi."""
        avant = self.base.brouillon(brouillon_id)
        self._exiger_ouvert(avant)
        dossier = self.base.dossier(avant.dossier_id)
        if trouves := problemes(dossier, objet, corps):
            raise Refus("Modification refusée. " + " ".join(trouves))
        apres = self.base.proposer(dossier, objet, corps, "personne")
        return apres, self._ecarts(avant, apres)

    @staticmethod
    def _ecarts(avant: Brouillon, apres: Brouillon) -> str:
        return differences(f"{avant.objet}\n\n{avant.corps}", f"{apres.objet}\n\n{apres.corps}")

    def apercu(self, brouillon: Brouillon, dossier: Dossier) -> str:
        """Ce que la personne lit avant de donner son accord : le texte entier, puis ce qui a changé."""
        avant = self.base.version_precedente(brouillon)
        ecarts = self._ecarts(avant, brouillon) if avant else ""
        return (
            f"Destinataire : {dossier.prenom} {dossier.nom} ({dossier.id})\n"
            f"Objet : {brouillon.objet}\n\n{brouillon.corps}\n\n"
            + (f"Changements depuis la version {avant.version} :\n{ecarts}\n\n" if avant and ecarts else "")
            + f"[version {brouillon.version}, empreinte {brouillon.empreinte}, envoi simulé]"
        )

    @staticmethod
    def _exiger_ouvert(brouillon: Brouillon) -> None:
        if brouillon.etat != "propose":
            raise Refus(f"Le brouillon {brouillon.id} n'est plus ouvert (état : {brouillon.etat}).")

    def verifier_avant_envoi(self, brouillon_id: int) -> tuple[Brouillon, Dossier]:
        """Le dossier a pu changer depuis la rédaction : tout est contrôlé une seconde fois."""
        brouillon = self.base.brouillon(brouillon_id)
        self._exiger_ouvert(brouillon)
        dossier = self.base.dossier(brouillon.dossier_id)
        decision = self.decision(dossier)
        if decision.action not in (Action.RELANCER, Action.REPONDRE):
            raise Refus(f"Envoi bloqué : le dossier est passé à « {decision.action} ». {decision.motif}")
        if trouves := problemes(dossier, brouillon.objet, brouillon.corps):
            raise Refus("Envoi bloqué. " + " ".join(trouves))
        return brouillon, dossier

    def envoyer(self, brouillon_id: int, empreinte_vue: str) -> None:
        """Envoi simulé. À n'appeler qu'après l'accord d'une personne sur ce texte exact."""
        self.verifier_avant_envoi(brouillon_id)
        if not self.base.envoyer_simulation(brouillon_id, empreinte_vue, self.aujourdhui):
            raise Refus("Le texte a changé depuis l'accord : montrer la nouvelle version.")

    def pieces_a_confirmer(self, dossier_id: str, pieces: list[str]) -> list[str]:
        dossier = self.base.dossier(dossier_id)
        inconnues = [p for p in pieces if p not in dossier.manquantes]
        if inconnues or not pieces:
            attendues = ", ".join(dossier.manquantes) or "aucune"
            raise Refus(f"Ces pièces ne sont pas attendues : {', '.join(inconnues) or 'liste vide'}. Encore manquantes : {attendues}.")
        return [charger_catalogue()[p]["libelle"] for p in pieces]


_service: Service | None = None


def get_service() -> Service:
    global _service
    if _service is None:
        _service = Service(get_settings())
    return _service
