"""Ressources MCP : ce que le client peut lire sans rien déclencher."""

import json

from fastmcp import FastMCP
from fastmcp.exceptions import ResourceError

from dossier_complet.app.service import get_service
from dossier_complet.config.settings import DONNEES
from dossier_complet.utils.base import Introuvable


def register_mcp_resources(mcp: FastMCP) -> None:
    @mcp.resource("dossier://regles", mime_type="application/yaml")
    def regles() -> str:
        """Les règles de relance appliquées par le code."""
        return (DONNEES / "regles.yaml").read_text(encoding="utf-8")

    @mcp.resource("dossier://catalogue", mime_type="application/yaml")
    def catalogue() -> str:
        """Les pièces demandées, avec ce qui est accepté pour chacune."""
        return (DONNEES / "catalogue.yaml").read_text(encoding="utf-8")

    @mcp.resource("dossier://journal", mime_type="application/json")
    def journal() -> str:
        """Les 30 derniers événements : analyses, brouillons, accords et envois simulés."""
        return json.dumps(get_service().base.journal(), ensure_ascii=False, indent=2)

    @mcp.resource("dossier://dossiers/{dossier_id}", mime_type="application/json")
    def dossier(dossier_id: str) -> str:
        """Un dossier complet."""
        try:
            return get_service().base.dossier(dossier_id).model_dump_json(indent=2)
        except Introuvable as erreur:
            raise ResourceError(str(erreur)) from erreur
