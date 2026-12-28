# Dossier complet

![Python 3.14](https://img.shields.io/badge/python-3.14-blue)
![Licence MIT](https://img.shields.io/badge/licence-MIT-green)

> **In English.** An MCP server (FastMCP, Python 3.14) for a training centre that has to chase missing enrolment
> documents. Plain code decides *whether* to write; the model only reads replies and drafts messages; a person approves
> the exact text before anything is sent. Sending is simulated and all data is invented. It runs without any API key
> (`MODELE=simulation`). The rest of this page is in French. Built with the help of Claude Code.

Un centre de formation attend des pièces : carte d'identité, diplôme, attestation. Il en manque souvent une. Quelqu'un doit
voir laquelle, écrire à la personne, lire sa réponse et recommencer.

Ce serveur MCP aide à le faire depuis un assistant (Claude Code, Cursor...). **Une règle simple décide s'il faut écrire. Le
modèle rédige. Une personne accepte le texte exact avant l'envoi.**

L'envoi est **simulé** : il est noté dans un journal, aucun message ne part. Les personnes, les dossiers et le centre sont
inventés.

## À quoi il sert

- Savoir en une question quels dossiers sont incomplets, urgents ou à confier à une personne.
- Préparer une relance polie qui nomme les bonnes pièces et la bonne date.
- Lire une réponse libre (« je l'envoie vendredi », « un passeport suffit ? ») et proposer la suite.
- Garder une trace : quel texte a été accepté, et quand.

## Comment ça marche

```mermaid
flowchart TD
  A[Assistant] -->|demande| R{Règles<br/>du code}
  R -->|attendre| J[(Journal<br/>SQLite)]
  R -->|écrire| M[Modèle<br/>rédige]
  M -->|brouillon| C{Contrôles<br/>du code}
  C -->|texte exact| P[Personne<br/>accepte]
  P -->|envoi simulé| J
```

Les choix et leurs raisons tiennent sur une page : [docs/EXPLICATION.md](docs/EXPLICATION.md).

## Installer

Il faut [git](https://git-scm.com) et [uv](https://docs.astral.sh/uv/getting-started/installation/) (il installe Python 3.14 tout seul).

```bash
git clone https://github.com/helderdelacote/dossier-complet.git
cd dossier-complet
uv sync
cp .env.sample .env
uv run dossier-complet
```

Pour voir tout de suite ce que décident les règles, sans assistant : `uv run dossier-complet lister`.

La dernière commande du bloc lance le serveur, qui attend un assistant : c'est normal que rien d'autre ne se passe. `Ctrl+C` l'arrête.
En général, on ne la tape pas : l'assistant lance le serveur lui-même.

## Réglages

Tout se règle dans le fichier `.env`.

| Variable | Obligatoire | Rôle |
|---|---|---|
| `MODELE` | non | `simulation` : aucun appel dehors, aucune clé. Sinon un modèle Gemini. Sans fichier `.env` : `gemini-3.1-flash-lite` |
| `GOOGLE_API_KEY` | avec un modèle Gemini | La clé se crée sur [Google AI Studio](https://aistudio.google.com/apikey) (« Create API key »). Elle ne va que dans `.env` |
| `BASE_SQLITE` | non | Fichier de la base. Par défaut `dossier-complet.db`, créé au premier lancement |
| `DATE_DU_JOUR` | non | Fige la date, par exemple `2027-03-01`, pour une démonstration |
| `SERVER_NAME`, `SERVER_VERSION` | non | Nom et version montrés à l'assistant |

## Brancher un assistant

Remplacer `/chemin/absolu/dossier-complet` par le vrai dossier.

```json
{
  "mcpServers": {
    "dossier-complet": {
      "command": "uv",
      "args": ["--directory", "/chemin/absolu/dossier-complet", "run", "dossier-complet"],
      "env": {
        "MODELE": "gemini-3.1-flash-lite",
        "GOOGLE_API_KEY": "votre-cle"
      }
    }
  }
}
```

Ce format est celui de Claude Code (`.mcp.json`), de Claude Desktop et de Cursor. Certains clients nomment la première
ligne `mcp_servers`. Pour essayer sans clé, mettre `"MODELE": "simulation"` et enlever `GOOGLE_API_KEY`.

Ensuite, choisir le prompt **traiter_les_relances**, ou demander : « Quels dossiers sont à traiter ? »

## Fonctions demandées par le cours

| Fonction | Où |
|---|---|
| Serveur MCP en Python avec FastMCP | [server.py](src/dossier_complet/server.py) |
| Outils (7) | [routers/tools.py](src/dossier_complet/routers/tools.py) |
| Prompts (2) qui décrivent le travail et s'arrêtent pour demander l'accord de la personne | [prompts/flux.py](src/dossier_complet/prompts/flux.py) |
| Projet créé avec `uv`, Python 3.14, code rangé dans `src/` | [pyproject.toml](pyproject.toml) |

### Les outils

| Outil | Paramètres | Ce qu'il fait |
|---|---|---|
| `lister_dossiers` | `seulement_a_traiter` | Liste les dossiers, les pièces manquantes et la suite à donner |
| `analyser_dossier` | `dossier_id` | Explique la décision des règles pour un dossier, sans modèle |
| `analyser_reponse` | `dossier_id`, `texte` | Lit la réponse d'une personne et propose la suite |
| `preparer_relance` | `dossier_id`, `consigne` | Prépare un brouillon. Refuse si les règles disent d'attendre |
| `modifier_relance` | `brouillon_id`, `objet`, `corps` | Remplace le brouillon et montre les différences |
| `approuver_et_envoyer` | `brouillon_id` | Demande l'accord sur le texte exact, puis fait l'envoi simulé |
| `confirmer_pieces` | `dossier_id`, `pieces` | Marque des pièces comme reçues, après l'accord d'une personne |

### Les prompts

- `traiter_les_relances(maximum)` : passe les dossiers en revue, un accord avant chaque envoi.
- `traiter_une_reponse(dossier_id)` : fait lire une réponse, la fait valider, puis propose la suite.

## Fonctions ajoutées

1. **Accord humain.** La personne voit le texte entier, et ce qui a changé après une correction. Son accord vaut pour ce texte
   seulement : une virgule changée ou une réponse reçue entre-temps, et il faut le redemander.
2. **Données propres au projet.** Catalogue des pièces, règles de relance et huit dossiers inventés, dans des fichiers YAML lisibles.
3. **Sorties structurées.** Le modèle remplit un modèle Pydantic. Une réponse mal formée est refusée, jamais devinée.
4. **Ressources MCP.** `dossier://regles`, `dossier://catalogue`, `dossier://journal` et `dossier://dossiers/{dossier_id}`.
5. **Base de données.** SQLite garde dossiers, brouillons, accords et journal. `docker-compose.yml` la conserve dans un volume.
6. **Évaluation.** 25 réponses inventées, des contrôles par le code et un modèle juge, lui-même testé avec 5 messages fautifs.
7. **Qualité du code.** 111 tests, ruff, contrôles automatiques avant chaque enregistrement (pre-commit) et image Docker.

## Évaluation

Dernier passage, 28 décembre 2026, avec `gemini-3.1-flash-lite` et `gemini-3.7-flash` comme juge :

| Question | Résultat |
|---|---|
| La réponse est bien lue, et la suite est la bonne | 25 sur 25 |
| Le message passe les contrôles du code au premier essai | 9 sur 9 |
| Le juge trouve le ton respectueux | 9 sur 9 |
| Le juge ne trouve rien d'inventé | 9 sur 9 (8 sur 9 aux deux passages d'avant) |
| Le juge trouve le message facile à comprendre | 8 sur 9 |
| Le juge refuse les messages fautifs | 5 sur 5 |

À lire avec prudence : 25 cas, c'est peu, et ils ont servi à régler les consignes. Ils ont été **relus par une IA (deux
lectures indépendantes), pas par un humain**. Les voici sur une page : [docs/CAS.md](docs/CAS.md). Le premier passage était
moins bon (0 sur 9 pour « rien d'inventé ») ; il est gardé dans [evaluations/historique](evaluations/historique).

```bash
# sans clé : vérifie seulement que les cas sont cohérents
uv run python evaluations/evaluer.py --verifier-cas
# avec une clé dans .env, environ 0.05 $
MODELE=gemini-3.1-flash-lite uv run python evaluations/evaluer.py
```

## Limites connues

- C'est une démonstration : ni vrai envoi, ni vraies données, ni connexion par compte.
- En HTTP, le serveur ne sait pas qui lui parle. Il reste donc sur `127.0.0.1`. Avant de l'ouvrir : une connexion et des droits par personne.
- L'accord suppose un assistant honnête. C'est lui qui pose la question à la personne et transmet sa réponse. Un assistant
  fait pour tricher, ou un agent libre d'utiliser le terminal de cet ordinateur, pourrait répondre à sa place. Pour un vrai
  usage, l'accord se donne ailleurs : une page avec une connexion, hors de portée de l'agent.
- Avec un modèle Gemini, le texte des réponses part chez Google. Ne pas y mettre de vraies données sans accord.
- Cas C08 : à une personne sans employeur, le message demande quand même l'accord d'un employeur.
- Le modèle ne répond pas toujours pareil. Cas C21 : il a parfois écrit qu'une pièce est « indispensable », ce que les règles ne disent pas.

## Vérifier le code

```bash
uv run ruff check . && uv run ruff format --check .
uv run pytest
uv run pre-commit install   # facultatif : lance les contrôles à chaque commit
```

Les tests n'appellent aucun modèle et n'ont besoin d'aucune clé.

## Avec Docker

```bash
docker compose up --build -d
docker compose exec serveur dossier-complet approuver 1   # donner un accord au clavier
docker compose down                                       # la base est gardée
```

Le serveur répond sur `http://127.0.0.1:8000/mcp`, depuis cette machine seulement. Il tourne sans droits d'administrateur et
ne peut écrire que dans son volume.

## Si quelque chose bloque

| Ce que vous voyez | Quoi faire |
|---|---|
| L'assistant ne trouve pas le serveur | Mettre un chemin absolu. Si `uv` est introuvable, écrire son chemin complet (`which uv`) |
| Une erreur parle de la clé, ou `ClientError` | Vérifier `GOOGLE_API_KEY` (absente ou refusée), ou mettre `MODELE=simulation` |
| Une correction demandée ne change rien | En simulation, le texte est toujours le même. Choisir un modèle, ou dicter le texte voulu |
| « Pas de message pour D-003 » | C'est voulu : les règles disent d'attendre ou de confier le dossier. `analyser_dossier` donne la raison |
| L'assistant ne sait pas afficher la demande d'accord | Dans un terminal, depuis le dossier du projet : `uv run dossier-complet approuver 1` (numéro du brouillon) |
| Un dossier reste « à confier à une personne » | Une fois le cas traité : `uv run dossier-complet classer D-007` |
| Repartir de zéro | Arrêter le serveur et effacer `dossier-complet.db` |

## Fait avec l'aide de Claude Code

Le code, les tests, les cas et ces textes ont été écrits avec Claude Code (Anthropic), à la demande de l'auteur du dépôt, comme
projet final du cours « Agent Engineering » de Towards AI. Aucun texte du cours n'est repris ici.

Licence [MIT](LICENSE).
