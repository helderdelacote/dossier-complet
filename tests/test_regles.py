"""Règles : chaque suite possible, et l'ordre des priorités."""

from datetime import timedelta

import pytest
from conftest import JOUR

from dossier_complet.app.modeles import Action, AnalyseReponse, Promesse
from dossier_complet.app.regles import suite_reponse


@pytest.mark.parametrize(
    ("dossier_id", "action", "ton"),
    [
        ("D-001", Action.RELANCER, "cordial"),
        ("D-002", Action.RELANCER, "urgent"),
        ("D-003", Action.ATTENDRE, "ferme"),
        ("D-004", Action.HUMAIN, "ferme"),
        ("D-005", Action.RIEN, "cordial"),
        ("D-006", Action.HUMAIN, "urgent"),
        ("D-007", Action.RELANCER, "ferme"),
    ],
)
def test_suite_de_chaque_dossier(service, dossier_id, action, ton):
    decision = service.decision(service.base.dossier(dossier_id))
    assert (decision.action, decision.ton) == (action, ton)


@pytest.mark.parametrize(("ecart", "action"), [(4, Action.ATTENDRE), (5, Action.RELANCER)])
def test_delai_entre_deux_relances(service, ecart, action):
    dossier = service.base.dossier("D-007").model_copy(update={"derniere_relance": JOUR - timedelta(days=ecart)})
    assert service.decision(dossier).action is action


@pytest.mark.parametrize(("reste", "action"), [(0, Action.RELANCER), (-1, Action.HUMAIN)])
def test_date_limite(service, reste, action):
    dossier = service.base.dossier("D-001").model_copy(update={"limite": JOUR + timedelta(days=reste)})
    assert service.decision(dossier).action is action


def analyse(**champs) -> AnalyseReponse:
    return AnalyseReponse(**({"pieces_jointes": [], "promesses": [], "question": None, "besoin_humain": "aucun", "resume": ""} | champs))


def promesse(piece: str, jours: int | None) -> Promesse:
    return Promesse(piece=piece, date=(JOUR + timedelta(days=jours)).isoformat() if jours is not None else None)


@pytest.mark.parametrize(
    ("champs", "action"),
    [
        ({"besoin_humain": "contestation", "pieces_jointes": ["identite"]}, Action.HUMAIN),
        ({"pieces_jointes": ["identite"], "question": "Quel format ?"}, Action.VERIFIER),
        ({"pieces_jointes": ["photo"]}, Action.RELANCER),  # déjà reçue pour D-001
        ({"question": "Quel format ?"}, Action.REPONDRE),
        ({"promesses": [promesse("identite", 3), promesse("assurance", 5)]}, Action.ATTENDRE),
        ({"promesses": [promesse("identite", 3)]}, Action.RELANCER),  # une seule pièce sur deux
        ({"promesses": [promesse("identite", 3), promesse("assurance", None)]}, Action.RELANCER),
        ({"promesses": [promesse("identite", 3), promesse("assurance", 90)]}, Action.RELANCER),  # après la limite
        ({"promesses": [Promesse(piece="identite", date="bientôt")]}, Action.RELANCER),
        ({}, Action.RELANCER),
    ],
)
def test_suite_d_une_reponse(service, champs, action):
    assert suite_reponse(analyse(**champs), service.base.dossier("D-001"), JOUR) is action
