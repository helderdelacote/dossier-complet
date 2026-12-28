"""Demande l'accord d'une personne à travers le client MCP.

Le protocole a deux façons de le faire selon sa version. Avant le 28.07.2026, le serveur pose la question pendant
l'appel de l'outil. Depuis, l'outil rend une demande, et le client le rappelle avec la réponse. Les deux sont gérées ici.
Dans les deux cas, la réponse vient du client, jamais des arguments de l'outil : le modèle ne peut pas l'écrire.
Cela suppose un client honnête : un programme fait exprès pour tricher peut répondre à la place de la personne.
"""

from fastmcp import Context
from fastmcp.exceptions import ToolError
from fastmcp.server.elicitation import get_elicitation_schema
from mcp.types import ElicitRequest, ElicitRequestFormParams, ElicitResult, InputRequiredResult
from mcp_types.version import MODERN_PROTOCOL_VERSIONS
from pydantic import BaseModel, ValidationError

CLE = "accord"


async def demander[T: BaseModel](ctx: Context, message: str, forme: type[T], etat: str) -> T | InputRequiredResult | None:
    """Rend la réponse de la personne, None si elle refuse, ou une demande à transmettre telle quelle au client.

    `etat` identifie ce qui est montré (l'empreinte du texte). S'il a changé entre la question et la réponse, on redemande.
    """
    capacites = ctx.session.client_capabilities
    if capacites is None or capacites.elicitation is None:
        raise ToolError(
            "Ce client MCP ne sait pas demander l'accord d'une personne, donc rien n'a été fait. "
            "La personne peut le donner elle-même dans un terminal : voir le README. Ne pas le faire à sa place."
        )
    contexte = ctx.request_context
    if contexte is None or contexte.protocol_version not in MODERN_PROTOCOL_VERSIONS:
        reponse = await ctx.elicit(message, forme)
        return reponse.data if reponse.action == "accept" else None

    recue = (ctx.input_responses or {}).get(CLE)
    if not isinstance(recue, ElicitResult) or ctx.request_state != etat:
        question = ElicitRequestFormParams(message=message, requested_schema=get_elicitation_schema(forme))
        return InputRequiredResult(input_requests={CLE: ElicitRequest(params=question)}, request_state=etat)
    if recue.action != "accept":
        return None
    try:
        return forme.model_validate(recue.content)
    except ValidationError as erreur:
        raise ToolError("La réponse de la personne est illisible : rien n'a été fait.") from erreur
