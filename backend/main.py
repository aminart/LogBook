"""Serveur de LogBook : l'API sous /api, /health pour Studio Dock, et l'interface compilée pour tout le reste."""
from __future__ import annotations

import re
from typing import Annotated, Any

from fastapi import FastAPI, File, Form, HTTPException, Path, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import extraction
import ia
import lecture
import securite
import stockage
from app_info import APP_ID, APP_NAME, VERSION, dossier_interface

app = FastAPI(title=APP_NAME, version=VERSION)
securite.proteger(app, APP_NAME)

IDENTIFIANT = r"^[0-9a-f]{16}$"
Ident = Annotated[str, Path(pattern=IDENTIFIANT)]


@app.exception_handler(stockage.Introuvable)
def _introuvable(_: Request, exc: stockage.Introuvable) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=404)


@app.exception_handler(stockage.Refus)
def _refus(_: Request, exc: stockage.Refus) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=409)


@app.exception_handler(lecture.LectureImpossible)
def _illisible(_: Request, exc: lecture.LectureImpossible) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=422)


@app.get("/health")
def sante() -> dict[str, str]:
    """Contrat de Studio Dock : répond dès que le serveur tourne, avec l'identifiant de l'app."""
    return {"status": "ok", "app": APP_ID, "name": APP_NAME, "version": VERSION}


@app.get("/api/ia")
def etat_ia() -> dict[str, object]:
    """Modèle d'IA utilisé (Studio Dock, sinon .env), sans jamais renvoyer la clé."""
    return ia.etat()


# --- Projets ------------------------------------------------------------------------------------------------

class NomProjet(BaseModel):
    nom: str = Field(max_length=500)


@app.get("/api/projets")
def liste_projets() -> list[dict[str, Any]]:
    return stockage.projets()


@app.post("/api/projets", status_code=201)
def nouveau_projet(demande: NomProjet) -> dict[str, Any]:
    return stockage.creer_projet(demande.nom)


@app.patch("/api/projets/{projet_id}")
def renommer_projet(projet_id: Ident, demande: NomProjet) -> dict[str, Any]:
    return stockage.renommer_projet(projet_id, demande.nom)


@app.get("/api/projets/{projet_id}/journal")
def journal(projet_id: Ident) -> dict[str, Any]:
    return stockage.journal(projet_id)


# --- Ajout d'un document ------------------------------------------------------------------------------------

@app.post("/api/projets/{projet_id}/analyser")
async def analyser(
    projet_id: Ident,
    fichier: UploadFile | None = File(default=None),
    texte: str = Form(default=""),
    avec_ia: bool = Form(default=True),
) -> dict[str, Any]:
    """Lit le fichier (ou le texte collé) et demande à l'IA ses propositions. Rien n'est enregistré ici.

    Si l'IA n'est pas réglée ou ne répond pas, le document est quand même renvoyé, sans propositions, avec la raison :
    on peut alors ajouter les points à la main.
    """
    stockage.journal(projet_id)  # projet inconnu : 404 avant toute lecture
    if fichier is not None and fichier.filename:
        contenu = await fichier.read(lecture.TAILLE_MAX + 1)
        brouillon = lecture.lire_fichier(fichier.filename, contenu)
    else:
        brouillon = lecture.lire_texte_colle(texte)

    document = brouillon.en_dict()
    reponse: dict[str, Any] = {"document": document, "propositions": [], "erreur_ia": None, "tronque": False}
    if not avec_ia:
        return reponse
    try:
        resultat = extraction.proposer(projet_id, document)
    except ia.IAIndisponible as exc:
        reponse["erreur_ia"] = str(exc)
        return reponse
    if resultat["date"] and not document["date"]:
        document["date"] = resultat["date"]
    reponse["propositions"] = resultat["propositions"]
    reponse["tronque"] = resultat["tronque"]
    return reponse


class Lien(BaseModel):
    type: str = Field(pattern="^(remplace|tranche)$")
    cible: str = Field(pattern=IDENTIFIANT)


class PointValide(BaseModel):
    type: str = Field(pattern="^(decision|ouvert)$")
    texte: str = Field(max_length=2000)
    extrait: str = Field(default="", max_length=5000)
    lien: Lien | None = None


class DocumentValide(BaseModel):
    titre: str = Field(default="", max_length=300)
    type: str = Field(default="document", max_length=20)
    date: str | None = Field(default=None, max_length=20)
    nom_fichier: str = Field(default="", max_length=300)
    texte: str = Field(max_length=5_000_000)
    points: list[PointValide] = Field(default_factory=list, max_length=200)


@app.post("/api/projets/{projet_id}/documents", status_code=201)
def enregistrer_document(projet_id: Ident, demande: DocumentValide) -> dict[str, Any]:
    """Enregistre le document et les points validés par l'utilisatrice, avec leurs liens."""
    document = demande.model_dump(exclude={"points"})
    document["nom_fichier"] = re.sub(r"[\\/:*?\"<>|\x00-\x1f]", "_", document["nom_fichier"])
    points = [p.model_dump() for p in demande.points]
    return stockage.ajouter_document(projet_id, document, points)


@app.get("/api/documents/{document_id}")
def lire_document(document_id: Ident) -> dict[str, Any]:
    return stockage.document(document_id)


# --- Actions sur un point -----------------------------------------------------------------------------------

class TextePoint(BaseModel):
    texte: str = Field(max_length=2000)


class Tranchage(BaseModel):
    texte: str = Field(max_length=2000)
    date: str | None = Field(default=None, max_length=20)
    document_id: str | None = Field(default=None, pattern=IDENTIFIANT)
    contexte: str = Field(default="", max_length=5000)


class Cloture(BaseModel):
    raison: str = Field(max_length=1000)


@app.patch("/api/points/{point_id}")
def modifier_point(point_id: Ident, demande: TextePoint) -> dict[str, Any]:
    return stockage.modifier_point(point_id, demande.texte)


@app.post("/api/points/{point_id}/trancher", status_code=201)
def trancher(point_id: Ident, demande: Tranchage) -> dict[str, str]:
    return {"decision_id": stockage.trancher(point_id, demande.texte, demande.date, demande.document_id, demande.contexte)}


@app.post("/api/points/{point_id}/clore")
def clore(point_id: Ident, demande: Cloture) -> dict[str, bool]:
    stockage.clore(point_id, demande.raison)
    return {"ok": True}


@app.post("/api/points/{point_id}/rouvrir")
def rouvrir(point_id: Ident) -> dict[str, bool]:
    stockage.rouvrir(point_id)
    return {"ok": True}


@app.delete("/api/points/{point_id}")
def supprimer(point_id: Ident) -> dict[str, bool]:
    stockage.supprimer_point(point_id)
    return {"ok": True}


@app.api_route("/api/{reste:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"], include_in_schema=False)
def api_inconnue(reste: str) -> None:
    raise HTTPException(status_code=404, detail="Adresse d'API inconnue.")


# --- Interface compilée -------------------------------------------------------------------------------------

_INTERFACE = dossier_interface()
if (_INTERFACE / "index.html").is_file():
    if (_INTERFACE / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=_INTERFACE / "assets"), name="assets")

    @app.get("/{chemin:path}", include_in_schema=False)
    def interface(chemin: str) -> FileResponse:
        fichier = (_INTERFACE / chemin).resolve()
        if chemin and fichier.is_file() and _INTERFACE.resolve() in fichier.parents:
            return FileResponse(fichier)
        return FileResponse(_INTERFACE / "index.html")
