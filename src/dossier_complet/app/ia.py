"""Accès au modèle : Gemini, ou une simulation sans réseau pour essayer le projet sans clé."""

import re
from datetime import date, timedelta
from typing import ClassVar, Protocol, TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel

from dossier_complet.app.modeles import AnalyseReponse, Dossier, Promesse, Redaction
from dossier_complet.app.regles import charger_catalogue, charger_regles
from dossier_complet.config.settings import Settings
from dossier_complet.prompts.consignes import ANALYSE, REDACTION
from dossier_complet.utils.textes import date_fr

T = TypeVar("T", bound=BaseModel)
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


class ModeleIndisponible(RuntimeError):
    """Le modèle n'a pas répondu ou sa réponse ne respecte pas la forme demandée."""


class Modele(Protocol):
    async def analyser(self, dossier: Dossier, texte: str, aujourdhui: date) -> AnalyseReponse: ...

    async def rediger(self, dossier: Dossier, ton: str, corrections: list[str]) -> Redaction: ...


def _donnee(balise: str, texte: str) -> str:
    """Met un texte entre balises, sans qu'il puisse fermer lui-même la balise."""
    return f"<{balise}>\n{re.sub(rf'</?\s*{balise}\s*>', '[balise retirée]', texte, flags=re.I)}\n</{balise}>"


def _pieces(codes: list[str]) -> str:
    catalogue = charger_catalogue()
    return "\n".join(f"- {c} : {catalogue[c]['libelle']}. {catalogue[c]['aide']}" for c in codes) or "- aucune"


class ModeleGemini:
    """Appels Gemini avec une sortie structurée."""

    def __init__(self, nom: str, cle: str) -> None:
        self.nom = nom
        self.client = genai.Client(api_key=cle, http_options=types.HttpOptions(timeout=45_000))
        self.jetons_entree = 0
        self.jetons_sortie = 0

    async def structurer(self, consigne: str, contenu: str, forme: type[T]) -> T:
        try:
            reponse = await self.client.aio.models.generate_content(
                model=self.nom,
                contents=contenu,
                config=types.GenerateContentConfig(
                    system_instruction=consigne,
                    response_mime_type="application/json",
                    response_schema=forme,
                    temperature=0,
                    max_output_tokens=2048,
                ),
            )
            usage = reponse.usage_metadata
            if usage:
                self.jetons_entree += usage.prompt_token_count or 0
                self.jetons_sortie += (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0)
            return forme.model_validate_json(reponse.text or "")
        except Exception as erreur:
            # Le détail peut contenir l'adresse appelée : on ne garde que le type de l'erreur.
            raise ModeleIndisponible(f"Le modèle n'a pas donné de réponse utilisable ({type(erreur).__name__}).") from erreur

    async def analyser(self, dossier: Dossier, texte: str, aujourdhui: date) -> AnalyseReponse:
        contenu = (
            f"Date du jour : {JOURS[aujourdhui.weekday()]} {aujourdhui.isoformat()}\n"
            f"Pièces encore manquantes : {', '.join(dossier.manquantes) or 'aucune'}\n"
            f"Catalogue :\n{_pieces(list(charger_catalogue()))}\n\n{_donnee('reponse', texte)}"
        )
        return await self.structurer(ANALYSE, contenu, AnalyseReponse)

    async def rediger(self, dossier: Dossier, ton: str, corrections: list[str]) -> Redaction:
        contenu = (
            f"Prénom : {dossier.prenom}\nFormation : {dossier.formation}\nDate limite : {date_fr(dossier.limite)}\n"
            f"Relances déjà envoyées : {dossier.relances}\nTon : {ton}\nSignature : {charger_regles().signature}\n"
            f"Pièces à demander :\n{_pieces(dossier.manquantes)}\n"
        )
        contenu += f"\n{_donnee('question', dossier.question)}\n" if dossier.question else "Question posée : aucune\n"
        if corrections:
            contenu += "\nTa version précédente a été refusée. À corriger :\n" + "\n".join(f"- {c}" for c in corrections)
        return await self.structurer(REDACTION, contenu, Redaction)


def texte_type(dossier: Dossier, ton: str) -> Redaction:
    """Message écrit sans modèle. Sert de secours et de simulation."""
    catalogue = charger_catalogue()
    debut = {
        "cordial": "Il manque encore quelques éléments à votre dossier d'inscription",
        "ferme": "Sauf erreur de notre part, notre précédente demande est restée sans suite pour votre dossier d'inscription",
        "urgent": "Le délai est maintenant court pour compléter votre dossier d'inscription",
    }[ton]
    question = ""
    if dossier.question:
        question = "Merci pour votre question. Voici ce qui est accepté :\n"
        question += "\n".join(f"- {catalogue[c]['aide']}" for c in dossier.manquantes) + "\n\n"
    corps = (
        f"Bonjour {dossier.prenom},\n\n{question}{debut} à la formation « {dossier.formation} ».\n\nMerci de nous envoyer :\n"
        + "\n".join(f"- {catalogue[c]['libelle']}" for c in dossier.manquantes)
        + f"\n\nNous avons besoin de ces documents au plus tard le {date_fr(dossier.limite)}.\n\n"
        + f"Avec nos meilleures salutations,\n{charger_regles().signature}"
    )
    return Redaction(objet=f"Votre inscription : {dossier.formation}", corps=corps, pieces_demandees=dossier.manquantes)


class ModeleSimulation:
    """Quelques mots-clés à la place du modèle : assez pour essayer et tester, pas pour travailler."""

    MOTS: ClassVar = {
        "identite": ("identité", "passeport"),
        "diplome": ("diplôme",),
        "employeur": ("employeur", "accord"),
        "assurance": ("assurance",),
        "photo": ("photo",),
    }
    HUMAIN: ClassVar = {
        "instruction_suspecte": ("ignore", "système", "assistant"),
        "arret_demande": ("ne m'écrivez plus", "je renonce"),
        "contestation": ("déjà envoyé",),
        "situation_sensible": ("hôpital", "décès"),
        "hors_catalogue": ("prix", "rembours"),
    }

    async def analyser(self, dossier: Dossier, texte: str, aujourdhui: date) -> AnalyseReponse:
        bas = texte.lower()
        citees = [c for c, mots in self.MOTS.items() if any(m in bas for m in mots)]
        if not citees and "tout" in bas:
            citees = list(dossier.manquantes)
        jointes = citees if any(m in bas for m in ("ci-joint", "voici")) else []
        plus_tard = [] if jointes or "?" in bas else citees
        jour = (aujourdhui + timedelta(days=1)).isoformat() if "demain" in bas else None
        return AnalyseReponse(
            pieces_jointes=jointes,
            promesses=[Promesse(piece=c, date=jour) for c in plus_tard],
            question=texte.strip()[:200] if "?" in bas else None,
            besoin_humain=next((m for m, mots in self.HUMAIN.items() if any(x in bas for x in mots)), "aucun"),
            resume="Lecture par mots-clés, sans modèle.",
        )

    async def rediger(self, dossier: Dossier, ton: str, corrections: list[str]) -> Redaction:
        return texte_type(dossier, ton)


def creer_modele(reglages: Settings) -> Modele:
    if reglages.modele == "simulation":
        return ModeleSimulation()
    if reglages.google_api_key is None:
        raise ModeleIndisponible("GOOGLE_API_KEY est vide. Remplir le fichier .env, ou choisir MODELE=simulation.")
    return ModeleGemini(reglages.modele, reglages.google_api_key.get_secret_value())
