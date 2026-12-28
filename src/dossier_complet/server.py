"""Crée le serveur MCP et y attache les outils, les ressources et les prompts."""

from fastmcp import FastMCP

from dossier_complet.config.settings import get_settings
from dossier_complet.routers.prompts import register_mcp_prompts
from dossier_complet.routers.resources import register_mcp_resources
from dossier_complet.routers.tools import register_mcp_tools

INSTRUCTIONS = """\
Suivi des pièces manquantes d'un centre de formation fictif. Les règles décident, le modèle rédige, une personne approuve.
Aucun message ne part vraiment : l'envoi est simulé. Commencer par le prompt traiter_les_relances ou l'outil lister_dossiers."""


def create_mcp_server() -> FastMCP:
    reglages = get_settings()
    # Les erreurs imprévues sont masquées au client ; les ToolError, écrites pour lui, passent.
    mcp = FastMCP(name=reglages.server_name, version=reglages.server_version, instructions=INSTRUCTIONS, mask_error_details=True)
    register_mcp_tools(mcp)
    register_mcp_resources(mcp)
    register_mcp_prompts(mcp)
    return mcp


mcp = create_mcp_server()
