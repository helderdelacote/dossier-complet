"""Prompts MCP : les deux flux de travail, avec un arrêt pour la personne à chaque étape importante."""

from typing import Annotated

from fastmcp import FastMCP
from pydantic import Field

from dossier_complet.prompts.flux import TRAITER_LES_RELANCES, TRAITER_UNE_REPONSE


def register_mcp_prompts(mcp: FastMCP) -> None:
    @mcp.prompt()
    def traiter_les_relances(maximum: Annotated[int, Field(ge=1, le=20, description="Nombre de dossiers à traiter.")] = 5) -> str:
        """Passe en revue les dossiers, prépare les relances et demande un accord avant chaque envoi simulé."""
        return TRAITER_LES_RELANCES.format(maximum=maximum)

    @mcp.prompt()
    def traiter_une_reponse(dossier_id: Annotated[str, Field(description="Numéro du dossier, par exemple D-001.")]) -> str:
        """Lit une réponse reçue, la fait valider par la personne, puis propose la suite."""
        return TRAITER_UNE_REPONSE.format(dossier_id=dossier_id)
