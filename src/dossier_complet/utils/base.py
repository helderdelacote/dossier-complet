"""Base SQLite : dossiers, pièces, brouillons et journal."""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import yaml

from dossier_complet.app.modeles import Brouillon, Dossier
from dossier_complet.config.settings import DONNEES
from dossier_complet.utils.textes import empreinte

SCHEMA = """
CREATE TABLE IF NOT EXISTS dossiers (
    id TEXT PRIMARY KEY, prenom TEXT NOT NULL, nom TEXT NOT NULL, formation TEXT NOT NULL, limite TEXT NOT NULL,
    relances INTEGER NOT NULL DEFAULT 0, derniere_relance TEXT, attendre_jusqu_au TEXT, motif_humain TEXT, question TEXT,
    pieces_annoncees INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS pieces (
    dossier_id TEXT NOT NULL REFERENCES dossiers(id), code TEXT NOT NULL, recue INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (dossier_id, code)
);
CREATE TABLE IF NOT EXISTS brouillons (
    id INTEGER PRIMARY KEY, dossier_id TEXT NOT NULL REFERENCES dossiers(id), version INTEGER NOT NULL,
    objet TEXT NOT NULL, corps TEXT NOT NULL, empreinte TEXT NOT NULL, etat TEXT NOT NULL DEFAULT 'propose',
    origine TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS un_seul_brouillon_ouvert ON brouillons(dossier_id) WHERE etat = 'propose';
CREATE TABLE IF NOT EXISTS journal (
    id INTEGER PRIMARY KEY, moment TEXT NOT NULL, dossier_id TEXT, evenement TEXT NOT NULL, detail TEXT NOT NULL
);
"""


class Introuvable(ValueError):
    """Le dossier ou le brouillon demandé n'existe pas."""


class Base:
    """Seul endroit du projet qui parle à SQLite."""

    def __init__(self, chemin: Path | str) -> None:
        self.chemin = str(chemin)

    @contextmanager
    def _connexion(self) -> Iterator[sqlite3.Connection]:
        cx = sqlite3.connect(self.chemin, timeout=10)
        cx.row_factory = sqlite3.Row
        cx.execute("PRAGMA foreign_keys = ON")
        try:
            with cx:
                yield cx
        finally:
            cx.close()

    def installer(self, aujourdhui: date) -> None:
        """Crée les tables et, si la base est vide, les dossiers inventés."""
        with self._connexion() as cx:
            cx.executescript(SCHEMA)
            if cx.execute("SELECT count(*) FROM dossiers").fetchone()[0]:
                return
            for d in yaml.safe_load((DONNEES / "dossiers.yaml").read_text(encoding="utf-8"))["dossiers"]:
                derniere = d["derniere_relance"]
                cx.execute(
                    "INSERT INTO dossiers (id, prenom, nom, formation, limite, relances, derniere_relance) VALUES (?,?,?,?,?,?,?)",
                    (
                        d["id"],
                        d["prenom"],
                        d["nom"],
                        d["formation"],
                        (aujourdhui + timedelta(days=d["limite"])).isoformat(),
                        d["relances"],
                        (aujourdhui - timedelta(days=derniere)).isoformat() if derniere is not None else None,
                    ),
                )
                pieces = [(d["id"], c, 0) for c in d["manquantes"]] + [(d["id"], c, 1) for c in d["recues"]]
                cx.executemany("INSERT INTO pieces VALUES (?,?,?)", pieces)

    @staticmethod
    def _noter(cx: sqlite3.Connection, dossier_id: str | None, evenement: str, **detail: object) -> None:
        cx.execute(
            "INSERT INTO journal (moment, dossier_id, evenement, detail) VALUES (?,?,?,?)",
            (datetime.now(UTC).isoformat(timespec="seconds"), dossier_id, evenement, json.dumps(detail, ensure_ascii=False)),
        )

    def noter(self, dossier_id: str | None, evenement: str, **detail: object) -> None:
        with self._connexion() as cx:
            self._noter(cx, dossier_id, evenement, **detail)

    def journal(self, limite: int = 30) -> list[dict]:
        with self._connexion() as cx:
            lignes = cx.execute("SELECT * FROM journal ORDER BY id DESC LIMIT ?", (limite,)).fetchall()
        return [{**dict(ligne), "detail": json.loads(ligne["detail"])} for ligne in lignes]

    def dossier(self, dossier_id: str) -> Dossier:
        with self._connexion() as cx:
            ligne = cx.execute("SELECT * FROM dossiers WHERE id = ?", (dossier_id,)).fetchone()
            if ligne is None:
                raise Introuvable(f"Dossier inconnu : {dossier_id}. Utiliser lister_dossiers pour voir les numéros.")
            pieces = cx.execute("SELECT code, recue FROM pieces WHERE dossier_id = ? ORDER BY rowid", (dossier_id,)).fetchall()
        return Dossier(
            **dict(ligne),
            manquantes=[p["code"] for p in pieces if not p["recue"]],
            recues=[p["code"] for p in pieces if p["recue"]],
        )

    def dossiers(self) -> list[Dossier]:
        with self._connexion() as cx:
            numeros = [ligne["id"] for ligne in cx.execute("SELECT id FROM dossiers ORDER BY limite")]
        return [self.dossier(n) for n in numeros]

    @staticmethod
    def _fermer_brouillon(cx: sqlite3.Connection, dossier_id: str) -> None:
        """Le dossier a changé : le texte préparé avant ne doit plus pouvoir partir."""
        cx.execute("UPDATE brouillons SET etat = 'remplace' WHERE dossier_id = ? AND etat = 'propose'", (dossier_id,))

    def noter_reponse(
        self, dossier_id: str, *, attendre: date | None, question: str | None, humain: str | None, annoncees: bool, **detail: object
    ) -> None:
        """Garde ce que la réponse change pour la suite. Un motif humain déjà posé n'est jamais effacé ici."""
        with self._connexion() as cx:
            cx.execute(
                "UPDATE dossiers SET attendre_jusqu_au = ?, question = ?, motif_humain = coalesce(motif_humain, ?), "
                "pieces_annoncees = max(pieces_annoncees, ?) WHERE id = ?",
                (attendre.isoformat() if attendre else None, question, humain, annoncees, dossier_id),
            )
            self._fermer_brouillon(cx, dossier_id)
            self._noter(cx, dossier_id, "reponse_analysee", **detail)

    def confirmer_pieces(self, dossier_id: str, codes: list[str]) -> None:
        with self._connexion() as cx:
            cx.executemany("UPDATE pieces SET recue = 1 WHERE dossier_id = ? AND code = ?", [(dossier_id, c) for c in codes])
            cx.execute("UPDATE dossiers SET pieces_annoncees = 0 WHERE id = ?", (dossier_id,))
            self._fermer_brouillon(cx, dossier_id)
            self._noter(cx, dossier_id, "pieces_confirmees", pieces=codes)

    def ecarter_pieces(self, dossier_id: str, codes: list[str]) -> None:
        """La personne a regardé et ce ne sont pas les bonnes pièces : le dossier peut de nouveau être relancé."""
        with self._connexion() as cx:
            cx.execute("UPDATE dossiers SET pieces_annoncees = 0 WHERE id = ?", (dossier_id,))
            self._noter(cx, dossier_id, "pieces_ecartees", pieces=codes)

    def rendre_aux_regles(self, dossier_id: str) -> None:
        """Une personne a traité le cas : les règles décident de nouveau de la suite."""
        with self._connexion() as cx:
            cx.execute("UPDATE dossiers SET motif_humain = NULL WHERE id = ?", (dossier_id,))
            self._noter(cx, dossier_id, "cas_traite")

    def version_precedente(self, brouillon: Brouillon) -> Brouillon | None:
        """La version que ce brouillon remplace, sauf si elle est déjà partie ou refusée."""
        with self._connexion() as cx:
            ligne = cx.execute(
                "SELECT * FROM brouillons WHERE dossier_id = ? AND version = ? AND etat = 'remplace'",
                (brouillon.dossier_id, brouillon.version - 1),
            ).fetchone()
        return Brouillon(**dict(ligne)) if ligne else None

    def brouillon(self, brouillon_id: int) -> Brouillon:
        with self._connexion() as cx:
            ligne = cx.execute("SELECT * FROM brouillons WHERE id = ?", (brouillon_id,)).fetchone()
        if ligne is None:
            raise Introuvable(f"Brouillon inconnu : {brouillon_id}.")
        return Brouillon(**dict(ligne))

    def proposer(self, dossier: Dossier, objet: str, corps: str, origine: str) -> Brouillon:
        """Enregistre une nouvelle version. La version ouverte précédente ne peut plus être envoyée."""
        with self._connexion() as cx:
            self._fermer_brouillon(cx, dossier.id)
            version = cx.execute("SELECT count(*) + 1 FROM brouillons WHERE dossier_id = ?", (dossier.id,)).fetchone()[0]
            marque = empreinte(dossier.id, objet, corps)
            curseur = cx.execute(
                "INSERT INTO brouillons (dossier_id, version, objet, corps, empreinte, origine) VALUES (?,?,?,?,?,?)",
                (dossier.id, version, objet, corps, marque, origine),
            )
            self._noter(cx, dossier.id, "brouillon_propose", brouillon=curseur.lastrowid, version=version, origine=origine)
            numero = curseur.lastrowid
        return self.brouillon(numero)

    def refuser(self, brouillon: Brouillon) -> None:
        with self._connexion() as cx:
            cx.execute("UPDATE brouillons SET etat = 'refuse' WHERE id = ? AND etat = 'propose'", (brouillon.id,))
            self._noter(cx, brouillon.dossier_id, "envoi_refuse", brouillon=brouillon.id)

    def envoyer_simulation(self, brouillon_id: int, empreinte_vue: str, aujourdhui: date) -> bool:
        """Note l'envoi, une seule fois, et seulement pour le texte exact qui a été montré."""
        with self._connexion() as cx:
            fait = cx.execute(
                "UPDATE brouillons SET etat = 'envoye' WHERE id = ? AND empreinte = ? AND etat = 'propose' RETURNING dossier_id",
                (brouillon_id, empreinte_vue),
            ).fetchone()
            if fait is None:
                return False
            cx.execute(
                # Répondre à une question ne compte pas comme une relance.
                "UPDATE dossiers SET relances = relances + (question IS NULL), derniere_relance = ?, "
                "attendre_jusqu_au = NULL, question = NULL WHERE id = ?",
                (aujourdhui.isoformat(), fait["dossier_id"]),
            )
            self._noter(cx, fait["dossier_id"], "envoye_simulation", brouillon=brouillon_id, empreinte=empreinte_vue)
        return True
