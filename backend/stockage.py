"""Local storage: one SQLite file on this computer (projects, documents, points).

Location: LOGBOOK_DATA environment variable (tests), otherwise
%LOCALAPPDATA%\\LogBook (Windows), ~/Library/Application Support/LogBook (Mac), ~/.local/share/logbook (Linux).

Point types: "decision" or "ouvert" (open point). Links between points:
  - a decision can replace an older decision   (remplace / remplace_par)
  - a decision can settle an open point        (tranche / tranche_par)
  - an open point can be closed without a decision (clos_raison, clos_le)
A closed element is never deleted: it stays in the journal, greyed out.
"""
from __future__ import annotations

import os
import sqlite3
import sys
import uuid
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterator

TYPES = ("decision", "ouvert")
TYPES_DOCUMENT = ("mail", "compte-rendu", "document", "texte")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS projets (
    id TEXT PRIMARY KEY,
    nom TEXT NOT NULL,
    cree_le TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    projet_id TEXT NOT NULL REFERENCES projets(id),
    titre TEXT NOT NULL,
    type TEXT NOT NULL,
    date TEXT NOT NULL,
    nom_fichier TEXT NOT NULL DEFAULT '',
    texte TEXT NOT NULL,
    cree_le TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS points (
    id TEXT PRIMARY KEY,
    projet_id TEXT NOT NULL REFERENCES projets(id),
    document_id TEXT REFERENCES documents(id),
    type TEXT NOT NULL,
    texte TEXT NOT NULL,
    date TEXT NOT NULL,
    extrait TEXT NOT NULL DEFAULT '',
    remplace TEXT,
    remplace_par TEXT,
    tranche TEXT,
    tranche_par TEXT,
    clos_raison TEXT,
    clos_le TEXT,
    cree_le TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS points_projet ON points(projet_id, date);
CREATE INDEX IF NOT EXISTS documents_projet ON documents(projet_id);
"""


class Introuvable(LookupError):
    """Unknown project, document or point (HTTP 404)."""


class Refus(ValueError):
    """Operation not allowed in the current state (HTTP 409 / 422). The message is shown to the user."""


def dossier_donnees() -> Path:
    if autre := os.environ.get("LOGBOOK_DATA", "").strip():
        return Path(autre).expanduser()
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "LogBook"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "LogBook"
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "logbook"


def chemin_base() -> Path:
    return dossier_donnees() / "logbook.sqlite3"


@contextmanager
def connexion() -> Iterator[sqlite3.Connection]:
    chemin = chemin_base()
    chemin.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(chemin)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    try:
        con.executescript(_SCHEMA)
        yield con
        con.commit()
    except BaseException:
        con.rollback()
        raise
    finally:
        con.close()


def _id() -> str:
    return uuid.uuid4().hex[:16]


def _maintenant() -> str:
    return datetime.now().isoformat(timespec="seconds")


def date_valide(valeur: str | None) -> str:
    """ISO date (YYYY-MM-DD); today when empty or invalid."""
    try:
        return date.fromisoformat((valeur or "").strip()[:10]).isoformat()
    except ValueError:
        return date.today().isoformat()


def est_ouvert(point: dict[str, Any] | sqlite3.Row) -> bool:
    """A point still in force: decision not replaced, open point not settled nor closed."""
    return not (point["remplace_par"] or point["tranche_par"] or point["clos_raison"])


# --- Projects -----------------------------------------------------------------------------------------------

def projets() -> list[dict[str, Any]]:
    with connexion() as con:
        lignes = con.execute(
            """SELECT p.id, p.nom, p.cree_le,
                      (SELECT COUNT(*) FROM points WHERE projet_id = p.id) AS nb_points,
                      (SELECT COUNT(*) FROM documents WHERE projet_id = p.id) AS nb_documents,
                      MAX(p.cree_le, COALESCE((SELECT MAX(cree_le) FROM points WHERE projet_id = p.id), '')) AS derniere_activite
               FROM projets p ORDER BY p.nom COLLATE NOCASE"""
        ).fetchall()
    return [dict(l) for l in lignes]


def creer_projet(nom: str) -> dict[str, Any]:
    nom = " ".join(nom.split())
    if not nom:
        raise Refus("Donnez un nom au projet.")
    if len(nom) > 120:
        raise Refus("Le nom du projet est trop long (120 caractères au plus).")
    projet = {"id": _id(), "nom": nom, "cree_le": _maintenant()}
    with connexion() as con:
        if con.execute("SELECT 1 FROM projets WHERE nom = ? COLLATE NOCASE", (nom,)).fetchone():
            raise Refus(f"Un projet s'appelle déjà « {nom} ».")
        con.execute("INSERT INTO projets (id, nom, cree_le) VALUES (:id, :nom, :cree_le)", projet)
    return {**projet, "nb_points": 0, "nb_documents": 0, "derniere_activite": projet["cree_le"]}


def renommer_projet(projet_id: str, nom: str) -> dict[str, Any]:
    nom = " ".join(nom.split())
    if not nom:
        raise Refus("Donnez un nom au projet.")
    with connexion() as con:
        _projet(con, projet_id)
        if con.execute("SELECT 1 FROM projets WHERE nom = ? COLLATE NOCASE AND id != ?", (nom, projet_id)).fetchone():
            raise Refus(f"Un projet s'appelle déjà « {nom} ».")
        con.execute("UPDATE projets SET nom = ? WHERE id = ?", (nom, projet_id))
    return next(p for p in projets() if p["id"] == projet_id)


def _projet(con: sqlite3.Connection, projet_id: str) -> sqlite3.Row:
    ligne = con.execute("SELECT * FROM projets WHERE id = ?", (projet_id,)).fetchone()
    if ligne is None:
        raise Introuvable("Projet introuvable.")
    return ligne


# --- Journal ------------------------------------------------------------------------------------------------

def journal(projet_id: str) -> dict[str, Any]:
    """Every point of the project, newest first, with the title of its source document."""
    with connexion() as con:
        projet = dict(_projet(con, projet_id))
        points = [dict(l) for l in con.execute(
            """SELECT pt.*, d.titre AS document_titre, d.type AS document_type
               FROM points pt LEFT JOIN documents d ON d.id = pt.document_id
               WHERE pt.projet_id = ? ORDER BY pt.date DESC, pt.cree_le DESC""",
            (projet_id,),
        ).fetchall()]
        documents = [dict(l) for l in con.execute(
            "SELECT id, titre, type, date, nom_fichier FROM documents WHERE projet_id = ? ORDER BY date DESC, cree_le DESC",
            (projet_id,),
        ).fetchall()]
    return {"projet": projet, "points": points, "documents": documents}


def points_en_vigueur(projet_id: str) -> list[dict[str, Any]]:
    """Decisions in force and open points still open: what a new document may replace or settle."""
    with connexion() as con:
        _projet(con, projet_id)
        lignes = con.execute(
            "SELECT * FROM points WHERE projet_id = ? ORDER BY date DESC, cree_le DESC", (projet_id,)
        ).fetchall()
    return [dict(l) for l in lignes if est_ouvert(l)]


def _point(con: sqlite3.Connection, point_id: str) -> sqlite3.Row:
    ligne = con.execute("SELECT * FROM points WHERE id = ?", (point_id,)).fetchone()
    if ligne is None:
        raise Introuvable("Point introuvable.")
    return ligne


def _inserer_point(con: sqlite3.Connection, **valeurs: Any) -> str:
    point = {
        "id": _id(), "document_id": None, "extrait": "", "remplace": None, "tranche": None, "cree_le": _maintenant(),
        **valeurs,
    }
    if point["type"] not in TYPES:
        raise Refus("Type de point inconnu.")
    point["texte"] = " ".join(str(point["texte"]).split())
    if not point["texte"]:
        raise Refus("Un point doit avoir un texte.")
    con.execute(
        """INSERT INTO points (id, projet_id, document_id, type, texte, date, extrait, remplace, tranche, cree_le)
           VALUES (:id, :projet_id, :document_id, :type, :texte, :date, :extrait, :remplace, :tranche, :cree_le)""",
        point,
    )
    return point["id"]


def _verifier_lien(con: sqlite3.Connection, projet_id: str, type_nouveau: str, lien: dict[str, Any] | None
                   ) -> tuple[str | None, str | None]:
    """Returns (remplace, tranche) after checking the link is allowed; an invalid link is ignored."""
    if not lien or type_nouveau != "decision":
        return None, None
    cible = con.execute("SELECT * FROM points WHERE id = ? AND projet_id = ?", (lien.get("cible"), projet_id)).fetchone()
    if cible is None or not est_ouvert(cible):
        return None, None
    if lien.get("type") == "remplace" and cible["type"] == "decision":
        return cible["id"], None
    if lien.get("type") == "tranche" and cible["type"] == "ouvert":
        return None, cible["id"]
    return None, None


def _appliquer_liens(con: sqlite3.Connection, nouveau: str, remplace: str | None, tranche: str | None) -> None:
    if remplace:
        con.execute("UPDATE points SET remplace_par = ? WHERE id = ?", (nouveau, remplace))
    if tranche:
        con.execute("UPDATE points SET tranche_par = ? WHERE id = ?", (nouveau, tranche))


# --- Documents ----------------------------------------------------------------------------------------------

def ajouter_document(projet_id: str, document: dict[str, Any], points: list[dict[str, Any]]) -> dict[str, Any]:
    """Saves a document and the points the user validated, with their links (replaces / settles)."""
    texte = str(document.get("texte") or "").strip()
    if not texte:
        raise Refus("Le document est vide.")
    type_doc = document.get("type") if document.get("type") in TYPES_DOCUMENT else "document"
    date_doc = date_valide(document.get("date"))
    titre = " ".join(str(document.get("titre") or "").split()) or "Document sans titre"
    with connexion() as con:
        _projet(con, projet_id)
        doc_id = _id()
        con.execute(
            """INSERT INTO documents (id, projet_id, titre, type, date, nom_fichier, texte, cree_le)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (doc_id, projet_id, titre, type_doc, date_doc, str(document.get("nom_fichier") or ""), texte, _maintenant()),
        )
        crees, lies = [], 0
        cibles_prises: set[str] = set()
        for p in points:
            type_point = p.get("type")
            lien = p.get("lien") if isinstance(p.get("lien"), dict) else None
            if lien and lien.get("cible") in cibles_prises:
                lien = None  # two new points cannot close the same element
            remplace, tranche = _verifier_lien(con, projet_id, str(type_point), lien)
            nouveau = _inserer_point(
                con, projet_id=projet_id, document_id=doc_id, type=type_point, texte=p.get("texte", ""),
                date=date_doc, extrait=str(p.get("extrait") or "").strip(), remplace=remplace, tranche=tranche,
            )
            _appliquer_liens(con, nouveau, remplace, tranche)
            if remplace or tranche:
                lies += 1
                cibles_prises.add(remplace or tranche)
            crees.append(nouveau)
    return {"document_id": doc_id, "points": crees, "liens": lies}


def document(document_id: str) -> dict[str, Any]:
    with connexion() as con:
        ligne = con.execute("SELECT * FROM documents WHERE id = ?", (document_id,)).fetchone()
    if ligne is None:
        raise Introuvable("Document introuvable.")
    return dict(ligne)


# --- Point actions ------------------------------------------------------------------------------------------

def modifier_point(point_id: str, texte: str) -> dict[str, Any]:
    texte = " ".join(texte.split())
    if not texte:
        raise Refus("Un point doit avoir un texte.")
    with connexion() as con:
        _point(con, point_id)
        con.execute("UPDATE points SET texte = ? WHERE id = ?", (texte, point_id))
        return dict(_point(con, point_id))


def trancher(point_id: str, texte: str, date_decision: str | None, document_id: str | None, contexte: str) -> str:
    """Settles an open point with a new decision; returns the decision's id."""
    with connexion() as con:
        point = _point(con, point_id)
        if point["type"] != "ouvert":
            raise Refus("Seul un point ouvert peut être tranché.")
        if not est_ouvert(point):
            raise Refus("Ce point est déjà clos.")
        if document_id:
            doc = con.execute("SELECT projet_id FROM documents WHERE id = ?", (document_id,)).fetchone()
            if doc is None or doc["projet_id"] != point["projet_id"]:
                raise Refus("Ce document n'appartient pas au projet.")
        nouveau = _inserer_point(
            con, projet_id=point["projet_id"], document_id=document_id or None, type="decision", texte=texte,
            date=date_valide(date_decision), extrait=" ".join(contexte.split()), tranche=point_id,
        )
        _appliquer_liens(con, nouveau, None, point_id)
    return nouveau


def clore(point_id: str, raison: str) -> None:
    raison = " ".join(raison.split())
    if not raison:
        raise Refus("Indiquez pourquoi ce point n'est plus d'actualité.")
    with connexion() as con:
        point = _point(con, point_id)
        if point["type"] != "ouvert":
            raise Refus("Seul un point ouvert peut être clos sans décision.")
        if not est_ouvert(point):
            raise Refus("Ce point est déjà clos.")
        con.execute("UPDATE points SET clos_raison = ?, clos_le = ? WHERE id = ?",
                    (raison, date.today().isoformat(), point_id))


def rouvrir(point_id: str) -> None:
    """Undoes a closing without decision."""
    with connexion() as con:
        point = _point(con, point_id)
        if not point["clos_raison"]:
            raise Refus("Ce point n'a pas été clos sans décision.")
        con.execute("UPDATE points SET clos_raison = NULL, clos_le = NULL WHERE id = ?", (point_id,))


def supprimer_point(point_id: str) -> None:
    """Deletes a point entered by mistake; what it had replaced or settled comes back into force."""
    with connexion() as con:
        point = _point(con, point_id)
        if point["remplace_par"] or point["tranche_par"]:
            raise Refus("Ce point a été remplacé ou tranché : supprimez d'abord le point qui le suit.")
        con.execute("UPDATE points SET remplace_par = NULL WHERE remplace_par = ?", (point_id,))
        con.execute("UPDATE points SET tranche_par = NULL WHERE tranche_par = ?", (point_id,))
        con.execute("DELETE FROM points WHERE id = ?", (point_id,))
