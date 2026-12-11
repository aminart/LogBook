"""Reads the text of an imported file: Outlook mail (.msg), mail (.eml), PDF, Word (.docx), Markdown, text.

Returns a draft document: title, type, date (when the file gives one) and plain text. Nothing is stored here.
"""
from __future__ import annotations

import email
import email.policy
import io
import re
from dataclasses import dataclass
from datetime import date, datetime
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import PurePath

EXTENSIONS = (".msg", ".eml", ".pdf", ".docx", ".md", ".markdown", ".txt")
TAILLE_MAX = 25 * 1024 * 1024


class LectureImpossible(ValueError):
    """The file cannot be read; the message is shown to the user."""


@dataclass
class Brouillon:
    titre: str
    type: str  # mail | compte-rendu | document | texte
    date: str | None  # YYYY-MM-DD, None when unknown
    texte: str
    nom_fichier: str = ""

    def en_dict(self) -> dict[str, str | None]:
        return {"titre": self.titre, "type": self.type, "date": self.date, "texte": self.texte,
                "nom_fichier": self.nom_fichier}


class _Texte(HTMLParser):
    """HTML to plain text, for mails without a text part."""

    def __init__(self) -> None:
        super().__init__()
        self.morceaux: list[str] = []
        self._cache = 0

    def handle_starttag(self, tag: str, attrs: object) -> None:
        if tag in ("script", "style"):
            self._cache += 1
        elif tag in ("br", "p", "div", "tr", "li", "h1", "h2", "h3"):
            self.morceaux.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style") and self._cache:
            self._cache -= 1

    def handle_data(self, data: str) -> None:
        if not self._cache:
            self.morceaux.append(data)


def html_en_texte(html: str) -> str:
    lecteur = _Texte()
    lecteur.feed(html)
    return "".join(lecteur.morceaux)


def nettoyer(texte: str) -> str:
    texte = texte.replace("\r\n", "\n").replace("\r", "\n").replace("\xa0", " ")
    texte = re.sub(r"[ \t]+\n", "\n", texte)
    texte = re.sub(r"\n{3,}", "\n\n", texte)
    return texte.strip()


def _date(valeur: object) -> str | None:
    if isinstance(valeur, datetime):
        return valeur.date().isoformat()
    if isinstance(valeur, date):
        return valeur.isoformat()
    if isinstance(valeur, str) and valeur.strip():
        try:
            return parsedate_to_datetime(valeur).date().isoformat()
        except (TypeError, ValueError):
            return None
    return None


def _entete_mail(expediteur: str, destinataires: str, date_iso: str | None, objet: str) -> str:
    lignes = [f"Objet : {objet}" if objet else "", f"De : {expediteur}" if expediteur else "",
              f"À : {destinataires}" if destinataires else "", f"Date : {date_iso}" if date_iso else ""]
    return "\n".join(l for l in lignes if l)


def _eml(contenu: bytes, nom: str) -> Brouillon:
    message = email.message_from_bytes(contenu, policy=email.policy.default)
    corps = message.get_body(preferencelist=("plain", "html"))
    texte = ""
    if corps is not None:
        texte = corps.get_content()
        if corps.get_content_type() == "text/html":
            texte = html_en_texte(texte)
    objet = str(message.get("subject") or "").strip()
    date_iso = _date(str(message.get("date") or ""))
    entete = _entete_mail(str(message.get("from") or ""), str(message.get("to") or ""), date_iso, objet)
    return Brouillon(objet or PurePath(nom).stem, "mail", date_iso, nettoyer(f"{entete}\n\n{texte}"), nom)


def _msg(contenu: bytes, nom: str) -> Brouillon:
    try:
        import extract_msg
    except ImportError as exc:  # pragma: no cover - dependency is in requirements.txt
        raise LectureImpossible("La lecture des mails Outlook (.msg) n'est pas disponible.") from exc
    try:
        message = extract_msg.openMsg(io.BytesIO(contenu))
    except Exception as exc:  # extract_msg raises many exception types for damaged files
        raise LectureImpossible("Ce fichier .msg est illisible. Enregistrez le mail à nouveau depuis Outlook.") from exc
    try:
        texte = message.body or ""
        if not texte.strip() and getattr(message, "htmlBody", None):
            html = message.htmlBody
            texte = html_en_texte(html.decode("utf-8", "replace") if isinstance(html, bytes) else str(html))
        objet = str(message.subject or "").strip()
        date_iso = _date(message.date)
        entete = _entete_mail(str(message.sender or ""), str(message.to or ""), date_iso, objet)
    finally:
        message.close()
    return Brouillon(objet or PurePath(nom).stem, "mail", date_iso, nettoyer(f"{entete}\n\n{texte}"), nom)


def _pdf(contenu: bytes, nom: str) -> Brouillon:
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    try:
        lecteur = PdfReader(io.BytesIO(contenu))
        if lecteur.is_encrypted:
            raise LectureImpossible("Ce PDF est protégé par un mot de passe.")
        texte = "\n\n".join(page.extract_text() or "" for page in lecteur.pages)
        titre = str((lecteur.metadata or {}).get("/Title") or "").strip()
    except PdfReadError as exc:
        raise LectureImpossible("Ce PDF est illisible.") from exc
    if not texte.strip():
        raise LectureImpossible("Ce PDF ne contient pas de texte (document scanné ?) : copiez-collez le texte à la place.")
    return Brouillon(titre or PurePath(nom).stem, "document", None, nettoyer(texte), nom)


def _docx(contenu: bytes, nom: str) -> Brouillon:
    from docx import Document

    try:
        doc = Document(io.BytesIO(contenu))
    except Exception as exc:  # python-docx raises several types for invalid files
        raise LectureImpossible("Ce fichier Word est illisible (seul le format .docx est lu).") from exc
    morceaux = [p.text for p in doc.paragraphs]
    for tableau in doc.tables:
        for ligne in tableau.rows:
            morceaux.append(" | ".join(cellule.text.strip() for cellule in ligne.cells))
    titre = (doc.core_properties.title or "").strip()
    type_doc = "compte-rendu" if re.search(r"(?<![a-z])(cr|compte[ _-]?rendu|minutes?)(?![a-z])", nom, re.I) else "document"
    return Brouillon(titre or PurePath(nom).stem, type_doc, None, nettoyer("\n".join(morceaux)), nom)


def _texte_brut(contenu: bytes, nom: str) -> Brouillon:
    for encodage in ("utf-8-sig", "cp1252"):
        try:
            texte = contenu.decode(encodage)
            break
        except UnicodeDecodeError:
            continue
    else:  # pragma: no cover - cp1252 decodes almost anything
        raise LectureImpossible("Encodage du fichier non reconnu.")
    titre = next((l.lstrip("# ").strip() for l in texte.splitlines() if l.strip()), "")
    return Brouillon(titre[:120] or PurePath(nom).stem, "document", None, nettoyer(texte), nom)


def lire_fichier(nom: str, contenu: bytes) -> Brouillon:
    if len(contenu) > TAILLE_MAX:
        raise LectureImpossible("Fichier trop volumineux (25 Mo au plus).")
    extension = PurePath(nom).suffix.lower()
    lecteurs = {".msg": _msg, ".eml": _eml, ".pdf": _pdf, ".docx": _docx}
    if extension in lecteurs:
        brouillon = lecteurs[extension](contenu, nom)
    elif extension in (".md", ".markdown", ".txt"):
        brouillon = _texte_brut(contenu, nom)
    elif extension == ".doc":
        raise LectureImpossible("Les anciens fichiers Word (.doc) ne sont pas lus : enregistrez-le en .docx.")
    else:
        raise LectureImpossible("Format non pris en charge : mail (.msg, .eml), PDF, Word (.docx), Markdown ou texte.")
    if not brouillon.texte.strip():
        raise LectureImpossible("Ce fichier ne contient pas de texte.")
    return brouillon


def lire_texte_colle(texte: str) -> Brouillon:
    texte = nettoyer(texte)
    if not texte:
        raise LectureImpossible("Collez un texte.")
    premiere = next((l.strip() for l in texte.splitlines() if l.strip()), "")
    objet = re.match(r"(?i)^(objet|subject)\s*:\s*(.+)$", premiere)
    titre = objet.group(2) if objet else premiere
    return Brouillon(titre[:120], "mail" if objet else "texte", None, texte)
