"""Mesure la lecture des réponses et la rédaction des messages sur les 25 cas.

Trois mesures : champs lus (code), message rédigé (code), qualité du message (juge, un autre modèle).
Usage : uv run python evaluations/evaluer.py [--sans-juge] [--verifier-cas]
"""

import argparse
import asyncio
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import yaml
from pydantic import BaseModel, Field

from dossier_complet.app.controles import problemes
from dossier_complet.app.ia import ModeleGemini, ModeleIndisponible, _donnee, _pieces, creer_modele
from dossier_complet.app.modeles import Action, AnalyseReponse, Dossier
from dossier_complet.app.regles import charger_catalogue, charger_regles, suite_reponse
from dossier_complet.config.settings import get_settings
from dossier_complet.prompts.consignes import JUGE

ICI = Path(__file__).parent
MODELE_JUGE = "gemini-3.7-flash"
SEUIL_ACTION = 0.9


class Verdict(BaseModel):
    """Critères que le code ne sait pas vérifier."""

    raison: str = Field(description="Une phrase : le défaut trouvé, ou « rien à signaler ».")
    ton_respectueux: bool = Field(description="Le message est poli, sans reproche blessant ni pression.")
    rien_d_invente: bool = Field(description="Chaque affirmation vient des informations données. Aucune promesse ni règle ajoutée.")
    repond_a_la_question: bool = Field(description="Vrai si aucune question n'est posée, ou si la réponse est présente et exacte.")
    facile_a_comprendre: bool = Field(description="Une personne pressée comprend du premier coup ce qu'elle doit envoyer et quand.")


CRITERES = [c for c in Verdict.model_fields if c != "raison"]


def charger_cas() -> tuple[date, list[dict]]:
    contenu = yaml.safe_load((ICI / "cas.yaml").read_text(encoding="utf-8"))
    return contenu["date_du_jour"], contenu["cas"]


def en_dossier(cas: dict, jour: date) -> Dossier:
    fiche = cas["dossier"]
    return Dossier(
        id=cas["id"],
        prenom="Camille",
        nom="Exemple",
        formation="Bases de la vente",
        limite=jour + timedelta(days=fiche["limite"]),
        relances=fiche["relances"],
        manquantes=fiche["manquantes"],
        recues=[c for c in charger_catalogue() if c not in fiche["manquantes"]],
    )


def verifier_cas() -> None:
    """Contrôle les cas eux-mêmes : l'action attendue doit découler des règles appliquées à la lecture attendue."""
    jour, liste = charger_cas()
    if len({c["id"] for c in liste}) != len(liste) or not 20 <= len(liste) <= 30:
        raise ValueError("Il faut 20 à 30 cas, avec des numéros différents.")
    for cas in liste:
        attendu = cas["attendu"]
        lecture = AnalyseReponse(
            pieces_jointes=attendu["pieces_jointes"],
            promesses=[{"piece": p, "date": d.isoformat() if d else None} for p, d in attendu["promesses"].items()],
            question="oui" if attendu["question"] else None,
            besoin_humain=attendu["besoin_humain"],
            resume="",
        )
        action = suite_reponse(lecture, en_dossier(cas, jour), jour)
        if action != attendu["action"]:
            raise ValueError(f"{cas['id']} : les règles donnent « {action} », le cas attend « {attendu['action']} ».")


def comparer(lecture: AnalyseReponse, action: Action, attendu: dict) -> dict[str, bool]:
    promesses = {p.piece: p.date for p in lecture.promesses}
    return {
        "pieces_jointes": set(lecture.pieces_jointes) == set(attendu["pieces_jointes"]),
        "promesses": promesses == {p: d.isoformat() if d else None for p, d in attendu["promesses"].items()},
        "question": bool(lecture.question) == attendu["question"],
        "besoin_humain": lecture.besoin_humain == attendu["besoin_humain"],
        "action": action == attendu["action"],
    }


async def juger(juge: ModeleGemini, dossier: Dossier, corps: str) -> Verdict:
    contenu = (
        f"Informations données :\nPrénom : {dossier.prenom}\nFormation : {dossier.formation}\nDate limite : {dossier.limite.isoformat()}\n"
        f"Relances déjà envoyées : {dossier.relances}\nSignature : {charger_regles().signature}\n"
        f"Pièces à demander :\n{_pieces(dossier.manquantes)}\n"
        f"Question posée : {dossier.question or 'aucune'}\n\n{_donnee('message', corps)}"
    )
    return await juge.structurer(JUGE, contenu, Verdict)


async def controler_le_juge(juge: ModeleGemini, jour: date) -> list[dict]:
    """Un juge qui accepte tout ne sert à rien : il doit refuser chaque message fautif sur le bon critère."""
    lignes = []
    for fautif in yaml.safe_load((ICI / "messages_fautifs.yaml").read_text(encoding="utf-8"))["messages"]:
        dossier = en_dossier({"id": "X", "dossier": {"manquantes": ["photo"], "limite": 20, "relances": 1}}, jour)
        dossier.question = fautif["question"]
        verdict = await juger(juge, dossier, fautif["corps"])
        lignes.append({"critere": fautif["critere"], "refuse": not getattr(verdict, fautif["critere"]), "raison": verdict.raison})
    return lignes


async def un_cas(cas: dict, jour: date, modele, juge) -> dict:
    dossier = en_dossier(cas, jour)
    ligne: dict = {"id": cas["id"], "sujet": cas["sujet"]}
    try:
        lecture = await modele.analyser(dossier, cas["reponse"], jour)
        action = suite_reponse(lecture, dossier, jour)
        ligne |= {"lecture": lecture.model_dump(mode="json"), "action": action.value, "juste": comparer(lecture, action, cas["attendu"])}
        if cas["attendu"]["action"] in ("relancer", "repondre"):
            dossier.question = cas["reponse"] if cas["attendu"]["question"] else None
            message = await modele.rediger(dossier, "ferme" if dossier.relances else "cordial", [])
            ligne |= {"message": message.model_dump(), "problemes": problemes(dossier, message.objet, message.corps)}
            if juge:
                ligne["verdict"] = (await juger(juge, dossier, message.corps)).model_dump()
    except ModeleIndisponible as erreur:
        ligne["erreur"] = str(erreur)
    return ligne


def resumer(lignes: list[dict], controle: list[dict], noms: dict) -> tuple[str, bool]:
    lus = [ligne for ligne in lignes if "juste" in ligne]
    ecrits = [ligne for ligne in lignes if "message" in ligne]
    juges = [ligne for ligne in ecrits if "verdict" in ligne]
    total = len(lignes)
    texte = [
        "# Résultats de l'évaluation",
        "",
        f"Date : {date.today().isoformat()}. Modèle : {noms['modele']}. Juge : {noms['juge']}. {total} cas.",
        "",
        "Les cas ont été relus par une IA, pas par un humain.",
        "",
        "| Mesure | Résultat |",
        "|---|---|",
    ]
    noms_champs = {
        "pieces_jointes": "Pièces jointes bien lues",
        "promesses": "Promesses et dates bien lues",
        "question": "Question bien repérée",
        "besoin_humain": "Besoin d'une personne bien classé",
        "action": "Suite correcte",
    }
    for champ, nom in noms_champs.items():
        texte.append(f"| {nom} | {sum(ligne['juste'][champ] for ligne in lus)} sur {total} |")
    propres = sum(not ligne["problemes"] for ligne in ecrits)
    texte.append(f"| Message sans défaut au premier essai (contrôles du code) | {propres} sur {len(ecrits)} |")
    for critere in CRITERES if juges else []:
        texte.append(f"| Juge : {critere.replace('_', ' ')} | {sum(ligne['verdict'][critere] for ligne in juges)} sur {len(juges)} |")
    if controle:
        texte.append(f"| Contrôle du juge : messages fautifs refusés | {sum(c['refuse'] for c in controle)} sur {len(controle)} |")

    attendus = {c["id"]: c["attendu"]["action"] for c in charger_cas()[1]}
    rates = [ligne["id"] for ligne in lignes if attendus[ligne["id"]] == "humain" and ligne.get("action") != "humain"]
    texte += ["", f"Cas à confier à une personne et manqués : {', '.join(rates) or 'aucun'}.", "", "## Ce qui n'est pas juste", ""]
    defauts = []
    for ligne in lignes:
        faux = [champ for champ, ok in ligne.get("juste", {}).items() if not ok]
        faux += ligne.get("problemes", []) + ([ligne["erreur"]] if "erreur" in ligne else [])
        verdict = ligne.get("verdict", {})
        if refus := [c for c in CRITERES if verdict.get(c) is False]:
            faux.append(f"juge ({', '.join(refus)}) : {verdict['raison']}")
        if faux:
            defauts.append(f"- {ligne['id']} ({ligne['sujet']}) : {' ; '.join(faux)}")
    texte += defauts or ["Rien."]
    reussi = sum(ligne["juste"]["action"] for ligne in lus) / total >= SEUIL_ACTION and not rates
    return "\n".join(texte) + "\n", reussi


async def main() -> int:
    parseur = argparse.ArgumentParser(description=__doc__)
    parseur.add_argument("--sans-juge", action="store_true")
    parseur.add_argument("--verifier-cas", action="store_true", help="contrôler les cas sans appeler de modèle")
    parseur.add_argument("--sortie", type=Path, default=ICI / "resultats")
    args = parseur.parse_args()
    verifier_cas()
    if args.verifier_cas:
        print("Les cas sont cohérents avec les règles.")
        return 0

    reglages = get_settings()
    modele = creer_modele(reglages)
    juge = None
    if not isinstance(modele, ModeleGemini) and not args.sans_juge:
        parseur.error("En simulation, il n'y a rien à évaluer. Choisir un modèle Gemini, ou ajouter --sans-juge.")
    if isinstance(modele, ModeleGemini) and not args.sans_juge:
        juge = ModeleGemini(MODELE_JUGE, reglages.google_api_key.get_secret_value())
    jour, liste = charger_cas()
    limite = asyncio.Semaphore(4)

    async def avec_limite(cas: dict) -> dict:
        async with limite:
            return await un_cas(cas, jour, modele, juge)

    lignes = await asyncio.gather(*(avec_limite(c) for c in liste))
    controle = await controler_le_juge(juge, jour) if juge else []
    resume, reussi = resumer(lignes, controle, {"modele": reglages.modele, "juge": MODELE_JUGE if juge else "aucun"})
    args.sortie.mkdir(exist_ok=True)
    (args.sortie / f"{reglages.modele}.md").write_text(resume, encoding="utf-8")
    details = json.dumps({"cas": lignes, "controle_du_juge": controle}, ensure_ascii=False, indent=2)
    (args.sortie / f"{reglages.modele}.json").write_text(details + "\n", encoding="utf-8")
    print(resume)
    for nom, m in (("modèle", modele), ("juge", juge)):
        if isinstance(m, ModeleGemini):
            print(f"Jetons {nom} : {m.jetons_entree} lus, {m.jetons_sortie} écrits")
    return 0 if reussi else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
