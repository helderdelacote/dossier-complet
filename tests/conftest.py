"""Outils communs aux tests : date figée, base neuve, aucun appel dehors."""

from datetime import date

import pytest
from fastmcp import Client

from dossier_complet.app import service as module_service
from dossier_complet.app.service import Service
from dossier_complet.config.settings import Settings

JOUR = date(2027, 3, 1)


@pytest.fixture
def service(tmp_path, monkeypatch) -> Service:
    reglages = Settings(_env_file=None, modele="simulation", base_sqlite=tmp_path / "essai.db", date_du_jour=JOUR)
    neuf = Service(reglages)
    monkeypatch.setattr(module_service, "_service", neuf)
    return neuf


@pytest.fixture(params=["legacy", "auto"], ids=["ancien-protocole", "nouveau-protocole"])
def ouvrir(service, request):
    """Ouvre un client MCP qui répond comme la personne demandée, ou qui ne sait pas demander."""
    from dossier_complet.server import create_mcp_server

    def _ouvrir(reponse=None):
        async def repondre(message, response_type, params, context):
            _ouvrir.vus.append(message)
            return reponse

        return Client(create_mcp_server(), elicitation_handler=repondre if reponse is not None else None, mode=request.param)

    _ouvrir.vus = []
    return _ouvrir
