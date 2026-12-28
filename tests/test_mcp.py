"""Le serveur vu par un vrai client MCP, en mémoire."""

import json

import pytest
from fastmcp.exceptions import ToolError

ENVOYER = {"decision": "envoyer", "correction": ""}


async def test_ce_que_le_serveur_expose(ouvrir):
    async with ouvrir() as client:
        outils = {o.name for o in await client.list_tools()}
        prompts = {p.name for p in await client.list_prompts()}
        ressources = {str(r.uri) for r in await client.list_resources()}
        texte = (await client.get_prompt("traiter_les_relances", {"maximum": "3"})).messages[0].content.text
    assert outils == {
        "lister_dossiers",
        "analyser_dossier",
        "analyser_reponse",
        "preparer_relance",
        "modifier_relance",
        "approuver_et_envoyer",
        "confirmer_pieces",
    }
    assert prompts == {"traiter_les_relances", "traiter_une_reponse"}
    assert ressources == {"dossier://regles", "dossier://catalogue", "dossier://journal"}
    assert "ARRÊT" in texte and texte.endswith("3.")


async def test_parcours_complet_avec_accord(ouvrir, service):
    async with ouvrir(ENVOYER) as client:
        a_traiter = (await client.call_tool("lister_dossiers", {"seulement_a_traiter": True})).data
        assert "D-005" not in {ligne["id"] for ligne in a_traiter}
        brouillon = (await client.call_tool("preparer_relance", {"dossier_id": "D-001"})).data["brouillon"]
        rendu = (await client.call_tool("approuver_et_envoyer", {"brouillon_id": brouillon["id"]})).data
        assert rendu["envoye"] and rendu["simulation"]
        assert brouillon["corps"] in ouvrir.vus[0]
        with pytest.raises(ToolError, match="plus ouvert"):
            await client.call_tool("approuver_et_envoyer", {"brouillon_id": brouillon["id"]})
        journal = json.loads((await client.read_resource("dossier://journal"))[0].text)
    assert journal[0]["evenement"] == "envoye_simulation"
    assert service.base.dossier("D-001").relances == 1


@pytest.mark.parametrize("decision", ["refuser", "corriger"])
async def test_sans_accord_rien_ne_part(ouvrir, service, decision):
    async with ouvrir({"decision": decision, "correction": "plus court"}) as client:
        brouillon = (await client.call_tool("preparer_relance", {"dossier_id": "D-001"})).data["brouillon"]
        rendu = (await client.call_tool("approuver_et_envoyer", {"brouillon_id": brouillon["id"]})).data
    assert not rendu["envoye"]
    assert service.base.dossier("D-001").relances == 0


async def test_un_client_qui_ne_sait_pas_demander_est_refuse(ouvrir, service):
    async with ouvrir() as client:
        brouillon = (await client.call_tool("preparer_relance", {"dossier_id": "D-001"})).data["brouillon"]
        with pytest.raises(ToolError, match="voir le README"):
            await client.call_tool("approuver_et_envoyer", {"brouillon_id": brouillon["id"]})
        with pytest.raises(ToolError, match="voir le README"):
            await client.call_tool("confirmer_pieces", {"dossier_id": "D-001", "pieces": ["identite"]})
    assert service.base.dossier("D-001").relances == 0


@pytest.mark.parametrize(("reponse", "reste"), [("oui", ["assurance"]), ("non", ["identite", "assurance"])])
async def test_confirmer_des_pieces(ouvrir, reponse, reste):
    async with ouvrir({"pieces_controlees": reponse}) as client:
        rendu = (await client.call_tool("confirmer_pieces", {"dossier_id": "D-001", "pieces": ["identite"]})).data
    assert rendu["manquantes"] == reste


async def test_les_erreurs_disent_quoi_faire(ouvrir):
    async with ouvrir() as client:
        with pytest.raises(ToolError, match="lister_dossiers"):
            await client.call_tool("analyser_dossier", {"dossier_id": "D-999"})
        with pytest.raises(ToolError, match="Pas de message"):
            await client.call_tool("preparer_relance", {"dossier_id": "D-005"})


def test_le_terminal_refuse_un_script(service, monkeypatch):
    from dossier_complet import cli

    monkeypatch.setattr("sys.stdin", open("/dev/zero"))  # noqa: SIM115
    with pytest.raises(cli.Refus, match="devant un terminal"):
        cli._oui("?")


async def test_un_texte_change_pendant_la_question_est_montre_a_nouveau(service):
    """Nouveau protocole : l'accord donné pour une version ne sert pas pour une autre."""
    from fastmcp import Client

    from dossier_complet.server import create_mcp_server

    vus = []

    async def repondre(message, response_type, params, context):
        vus.append(message)
        if len(vus) == 1:  # le texte change pendant que la personne lit
            with service.base._connexion() as cx:
                cx.execute("UPDATE brouillons SET empreinte = 'modifiee' WHERE etat = 'propose'")
        return ENVOYER

    async with Client(create_mcp_server(), elicitation_handler=repondre) as client:
        brouillon = (await client.call_tool("preparer_relance", {"dossier_id": "D-001"})).data["brouillon"]
        await client.call_tool("approuver_et_envoyer", {"brouillon_id": brouillon["id"]})
    assert len(vus) == 2
    assert "modifiee" in vus[1]
