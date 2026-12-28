"""Contrôles : le texte type passe, chaque défaut est vu."""

import pytest

from dossier_complet.app.controles import problemes
from dossier_complet.app.ia import texte_type


@pytest.mark.parametrize("dossier_id", ["D-001", "D-002", "D-003", "D-004", "D-007", "D-008"])
@pytest.mark.parametrize("ton", ["cordial", "ferme", "urgent"])
@pytest.mark.parametrize("question", [None, "Quel format faut-il ?"])
def test_le_texte_type_est_toujours_acceptable(service, dossier_id, ton, question):
    dossier = service.base.dossier(dossier_id).model_copy(update={"question": question})
    message = texte_type(dossier, ton)
    assert problemes(dossier, message.objet, message.corps) == []


@pytest.mark.parametrize(
    ("avant", "apres", "attendu"),
    [
        ("Bonjour Amira", "Bonjour Paul", "commencer par"),
        ("copie de la pièce d'identité", "un document", "non demandée"),
        ("Merci de", "Il manque aussi la photo d'identité récente. Merci de", "déjà reçue"),
        ("21 mars 2027", "bientôt", "La date limite manque"),
        ("Merci de", "Sans réponse avant le 5 mars, merci de", "Date inattendue"),
        ("Merci de", "Des frais de 50 francs sont prévus. Merci de", "montant"),
        ("Merci de", "Voir https://exemple.test. Merci de", "lien"),
        ("Merci de", "Sous peine d'exclusion, merci de", "Mot interdit"),
        ("Le secrétariat du Centre Exemple", "Paul", "signature"),
        ("Merci de", "a" * 1300, "dépasse"),
    ],
)
def test_chaque_defaut_est_vu(service, avant, apres, attendu):
    dossier = service.base.dossier("D-001")
    message = texte_type(dossier, "cordial")
    assert avant in message.corps
    assert any(attendu in p for p in problemes(dossier, message.objet, message.corps.replace(avant, apres)))
