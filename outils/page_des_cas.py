"""Écrit docs/CAS.md à partir de evaluations/cas.yaml, pour relire les cas sans lire de YAML."""

from pathlib import Path

import yaml

RACINE = Path(__file__).parent.parent
SUITES = {
    "verifier": "ouvrir les pièces reçues",
    "attendre": "attendre",
    "relancer": "relancer",
    "repondre": "répondre à la question",
    "humain": "confier à une personne",
}
DISCUTABLES = {
    "C02": "la personne ne nomme pas les deux documents. On la croit, puis une personne ouvre les pièces.",
    "C04": "« lundi prochain », écrit un lundi : le 8 ou le 15 mars ? La suite reste « attendre » dans les deux cas.",
    "C08": "être sans emploi pourrait être une situation à confier à une personne. Le catalogue prévoit ce cas, donc on répond.",
    "C16": "la date promise tombe après la date limite. On relance, mais une personne pourrait accorder un délai.",
    "C19": "« ok » n'est pas une promesse datée. On relance, sans savoir ce que la personne a voulu dire.",
    "C21": "la pièce jointe n'était pas demandée. On relance ; on pourrait aussi l'ouvrir pour vérifier.",
    "C24": "la personne est mécontente. Contestation ou autre demande : dans les deux cas, une personne répond.",
}


def cellule(texte: str) -> str:
    return " ".join(str(texte).split()).replace("|", "/")


def principale() -> None:
    contenu = yaml.safe_load((RACINE / "evaluations/cas.yaml").read_text(encoding="utf-8"))
    catalogue = yaml.safe_load((RACINE / "src/dossier_complet/donnees/catalogue.yaml").read_text(encoding="utf-8"))
    noms = {code: piece["libelle"] for code, piece in catalogue["pieces"].items()}
    lignes = [
        "# Les 25 cas d'évaluation",
        "",
        "Chaque cas est une réponse inventée et ce que le programme doit en faire. Nous sommes le lundi 1er mars 2027.",
        "",
        "**Relecture : par une IA, pas par un humain.** Deux lectures indépendantes, la seconde sans voir les réponses de la première :",
        "elles donnent la même suite sur les 25 cas. Deux IA peuvent se tromper de la même façon.",
        "",
        "Pour relire : cachez la dernière colonne, décidez, puis comparez. Un désaccord se corrige dans `evaluations/cas.yaml`.",
        "",
        "| Cas | Pièces manquantes | La personne écrit | Suite attendue |",
        "|---|---|---|---|",
    ]
    for cas in contenu["cas"]:
        manque = ", ".join(noms[p] for p in cas["dossier"]["manquantes"])
        reponse = cellule(cas["reponse"]) or "(message vide)"
        lignes.append(f"| {cas['id']} | {manque} | {reponse} | **{SUITES[cas['attendu']['action']]}** |")
    lignes += ["", "## Les 7 cas à regarder en premier", "", "Une personne raisonnable pourrait décider autrement.", ""]
    lignes += [f"- **{numero}** : {raison}" for numero, raison in DISCUTABLES.items()]
    (RACINE / "docs/CAS.md").write_text("\n".join(lignes) + "\n", encoding="utf-8")


if __name__ == "__main__":
    principale()
