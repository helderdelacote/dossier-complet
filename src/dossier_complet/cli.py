"""Ligne de commande : lancer le serveur, ou donner un accord quand le client MCP ne sait pas le demander."""

import argparse
import sys

from dossier_complet.app.service import Refus, get_service
from dossier_complet.utils.base import Introuvable


def _oui(question: str) -> bool:
    """Évite un accord donné par accident. N'arrête pas un agent décidé, qui peut imiter un terminal."""
    if not sys.stdin.isatty():
        raise Refus("Cette commande demande une personne devant un terminal.")
    return input(f"{question} Écrire OUI pour accepter : ").strip() == "OUI"


def _approuver(numero: int) -> str:
    service = get_service()
    brouillon, dossier = service.verifier_avant_envoi(numero)
    print(service.apercu(brouillon, dossier), end="\n\n")
    if not _oui("Envoyer ce texte (simulation) ?"):
        service.base.refuser(brouillon)
        return "Refusé. Rien n'est parti."
    service.envoyer(numero, brouillon.empreinte)
    return "Envoi simulé et noté dans le journal."


def _confirmer(dossier_id: str, pieces: list[str]) -> str:
    service = get_service()
    print("Pièces : " + ", ".join(service.pieces_a_confirmer(dossier_id, pieces)))
    if not _oui("Les avez-vous ouvertes et contrôlées ?"):
        service.base.ecarter_pieces(dossier_id, pieces)
        return "Pièces écartées : elles restent manquantes."
    service.base.confirmer_pieces(dossier_id, pieces)
    return "Pièces marquées comme reçues."


def _classer(dossier_id: str) -> str:
    service = get_service()
    dossier = service.base.dossier(dossier_id)
    if dossier.motif_humain is None:
        raise Refus(f"{dossier_id} n'attend pas de réponse d'une personne.")
    print(dossier.motif_humain)
    if not _oui("Avez-vous traité ce cas ?"):
        return "Rien n'a changé."
    service.base.rendre_aux_regles(dossier_id)
    return "Cas classé. Les règles décident de nouveau de la suite."


def _lister() -> str:
    service = get_service()
    lignes = [f"{'DOSSIER':<9}{'PERSONNE':<10}{'MANQUE':<8}{'SUITE':<10}POURQUOI"]
    for dossier in service.base.dossiers():
        decision = service.decision(dossier)
        lignes.append(f"{dossier.id:<9}{dossier.prenom:<10}{len(dossier.manquantes):<8}{decision.action.value:<10}{decision.motif}")
    return "\n".join(lignes)


def main() -> None:
    parseur = argparse.ArgumentParser(prog="dossier-complet", description="Serveur MCP de suivi des pièces manquantes.")
    commandes = parseur.add_subparsers(dest="commande")
    serveur = commandes.add_parser("serveur", help="lancer le serveur MCP (par défaut)")
    serveur.add_argument("--transport", choices=["stdio", "http"], default="stdio")
    serveur.add_argument("--hote", default="127.0.0.1")
    serveur.add_argument("--port", type=int, default=8000)
    commandes.add_parser("lister", help="montrer chaque dossier et la suite décidée par les règles")
    accord = commandes.add_parser("approuver", help="relire un brouillon et accepter son envoi simulé")
    accord.add_argument("brouillon", type=int)
    pieces = commandes.add_parser("confirmer", help="marquer des pièces comme reçues")
    pieces.add_argument("dossier")
    pieces.add_argument("pieces", nargs="+")
    cas = commandes.add_parser("classer", help="dire qu'un cas confié à une personne est traité")
    cas.add_argument("dossier")
    args = parseur.parse_args()
    try:
        if args.commande == "lister":
            print(_lister())
        elif args.commande == "approuver":
            print(_approuver(args.brouillon))
        elif args.commande == "confirmer":
            print(_confirmer(args.dossier, args.pieces))
        elif args.commande == "classer":
            print(_classer(args.dossier))
        else:
            from dossier_complet.server import mcp

            if getattr(args, "transport", "stdio") == "http":
                mcp.run(transport="http", host=args.hote, port=args.port)
            else:
                mcp.run()
    except (Refus, Introuvable) as erreur:
        sys.exit(str(erreur))


if __name__ == "__main__":
    main()
