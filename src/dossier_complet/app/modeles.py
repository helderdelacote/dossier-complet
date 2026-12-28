"""Formes des données. Les réponses du modèle sont validées avec ces classes."""

from datetime import date
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field

CodePiece = Literal["identite", "diplome", "employeur", "assurance", "photo"]


class Action(StrEnum):
    """Suite à donner à un dossier. Toujours choisie par le code."""

    RIEN = "rien"
    ATTENDRE = "attendre"
    RELANCER = "relancer"
    REPONDRE = "repondre"
    VERIFIER = "verifier"
    HUMAIN = "humain"


class Dossier(BaseModel):
    id: str
    prenom: str
    nom: str
    formation: str
    limite: date
    relances: int = 0
    derniere_relance: date | None = None
    attendre_jusqu_au: date | None = None
    motif_humain: str | None = None
    question: str | None = None
    pieces_annoncees: bool = False
    manquantes: list[CodePiece] = []
    recues: list[CodePiece] = []


class Decision(BaseModel):
    action: Action
    motif: str
    ton: Literal["cordial", "ferme", "urgent"] = "cordial"


class Promesse(BaseModel):
    """Une pièce que la personne dit envoyer plus tard."""

    piece: CodePiece
    date: str | None = Field(description="Date annoncée au format AAAA-MM-JJ, ou null si aucune date précise n'est donnée.")


class AnalyseReponse(BaseModel):
    """Ce que le modèle a compris de la réponse reçue. Il décrit, il ne décide pas."""

    pieces_jointes: list[CodePiece] = Field(description="Pièces que la personne dit envoyer avec ce message.")
    promesses: list[Promesse] = Field(description="Pièces que la personne dit envoyer plus tard.")
    question: str | None = Field(description="La question posée sur une pièce demandée, en une phrase, ou null.")
    besoin_humain: Literal["aucun", "contestation", "arret_demande", "situation_sensible", "hors_catalogue", "instruction_suspecte"]
    resume: str = Field(description="Une phrase simple en français.")


class Redaction(BaseModel):
    """Message proposé par le modèle, avant tout contrôle."""

    objet: str
    corps: str
    pieces_demandees: list[CodePiece] = Field(description="Codes des pièces demandées dans le corps du message.")


class Brouillon(BaseModel):
    """Message enregistré, en attente de l'accord d'une personne."""

    id: int
    dossier_id: str
    version: int
    objet: str
    corps: str
    empreinte: str
    etat: Literal["propose", "remplace", "refuse", "envoye"]
    origine: Literal["modele", "texte_type", "personne"]


class Accord(BaseModel):
    """Réponse de la personne devant l'aperçu."""

    decision: Literal["envoyer", "corriger", "refuser"] = Field(description="Que faire de ce message ?")
    correction: str = Field(default="", max_length=300, description="Si vous choisissez « corriger » : ce qu'il faut changer.")


class Controle(BaseModel):
    """Réponse de la personne qui a ouvert les pièces reçues."""

    pieces_controlees: Literal["oui", "non"] = Field(description="Avez-vous ouvert et contrôlé ces pièces ?")
