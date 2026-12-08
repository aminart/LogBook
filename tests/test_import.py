"""Reading imported files and AI proposals (fake model only)."""
from __future__ import annotations

import io
from email.message import EmailMessage

import ia
import lecture


def _eml() -> bytes:
    m = EmailMessage()
    m["Subject"] = "Re: accès au dossier partagé"
    m["From"] = "dsi@exemple.fr"
    m["To"] = "moi@exemple.fr"
    m["Date"] = "Sat, 07 Nov 2026 10:12:00 +0100"
    m.set_content("Bonjour,\nLes dossiers ne seront pas synchronisés sur les postes.\nCordialement")
    return m.as_bytes()


def _docx() -> bytes:
    from docx import Document

    doc = Document()
    doc.core_properties.title = "Point release 0.5"
    doc.add_paragraph("Décision : la 0.5 sort sur Windows seulement.")
    tableau = doc.add_table(rows=1, cols=2)
    tableau.rows[0].cells[0].text = "Qui"
    tableau.rows[0].cells[1].text = "Moi"
    tampon = io.BytesIO()
    doc.save(tampon)
    return tampon.getvalue()


def _pdf_vide() -> bytes:
    from pypdf import PdfWriter

    w = PdfWriter()
    w.add_blank_page(width=200, height=200)
    tampon = io.BytesIO()
    w.write(tampon)
    return tampon.getvalue()


def test_lire_un_mail_eml():
    b = lecture.lire_fichier("mail.eml", _eml())
    assert b.type == "mail" and b.titre == "Re: accès au dossier partagé" and b.date == "2026-11-07"
    assert "ne seront pas synchronisés" in b.texte and "De : dsi@exemple.fr" in b.texte


def test_lire_un_word():
    b = lecture.lire_fichier("CR_point_release.docx", _docx())
    assert b.titre == "Point release 0.5" and b.type == "compte-rendu"
    assert "Windows seulement" in b.texte and "Qui | Moi" in b.texte


def test_lire_markdown_et_texte_colle():
    b = lecture.lire_fichier("notes.md", "# Atelier Mac\n\nOn garde Mac.".encode())
    assert b.titre == "Atelier Mac"
    colle = lecture.lire_texte_colle("Objet : Release 0.5\n\nOn publie vendredi.")
    assert colle.type == "mail" and colle.titre == "Release 0.5"


def test_fichiers_refuses():
    for nom, contenu, message in (
        ("ancien.doc", b"x", ".docx"),
        ("image.png", b"x", "Format non pris en charge"),
        ("scan.pdf", _pdf_vide(), "pas de texte"),
        ("vide.txt", b"   ", "pas de texte"),
    ):
        try:
            lecture.lire_fichier(nom, contenu)
        except lecture.LectureImpossible as exc:
            assert message in str(exc)
        else:
            raise AssertionError(f"{nom} aurait dû être refusé")


def test_analyser_sans_ia_renvoie_le_document(client, projet):
    r = client.post(f"/api/projets/{projet['id']}/analyser", files={"fichier": ("mail.eml", _eml(), "message/rfc822")})
    assert r.status_code == 200
    donnees = r.json()
    assert donnees["document"]["titre"] == "Re: accès au dossier partagé"
    assert donnees["propositions"] == [] and "Studio Dock" in donnees["erreur_ia"]


def test_analyser_un_fichier_illisible(client, projet):
    r = client.post(f"/api/projets/{projet['id']}/analyser", files={"fichier": ("a.png", b"x", "image/png")})
    assert r.status_code == 422


def test_propositions_de_l_ia_avec_liens(client, projet, faux_modele):
    # Journal existant : une décision en vigueur et un point ouvert
    client.post(f"/api/projets/{projet['id']}/documents", json={"titre": "CR", "date": "2026-11-10", "texte": "t", "points": [
        {"type": "decision", "texte": "Studio Dock aussi sur Mac"},
        {"type": "ouvert", "texte": "Verrouiller le dossier partagé ?"},
    ]})
    texte = ("Point release 0.5 — 12 novembre 2026\n"
             "Décision : la 0.5 sort sur Windows seulement, la version Mac passe à la 0.6.\n"
             "La DSI a créé le dossier : le réglage du dossier partagé est verrouillé.\n"
             "Reste à voir qui relit le catalogue.")
    faux_modele.file("<think>je réfléchis</think>```json\n" + __import__("json").dumps({
        "date": "2026-11-12",
        "points": [
            {"type": "decision", "texte": "La 0.5 sort sur Windows seulement",
             "extrait": "la 0.5 sort sur Windows seulement, la version Mac passe à la 0.6.", "remplace": "D1", "tranche": None},
            {"type": "decision", "texte": "Le réglage du dossier partagé est verrouillé",
             "extrait": "le réglage du dossier partagé est verrouillé.", "remplace": None, "tranche": "p1"},
            {"type": "ouvert", "texte": "Qui relit le catalogue ?", "extrait": "Une citation inventée", "remplace": "D1"},
            {"type": "action", "texte": "Envoyer le lien"},
            {"type": "decision", "texte": "Lien inconnu", "remplace": "D9"},
        ],
    }, ensure_ascii=False) + "\n```")
    r = client.post(f"/api/projets/{projet['id']}/analyser", data={"texte": texte})
    assert r.status_code == 200, r.text
    donnees = r.json()
    assert donnees["erreur_ia"] is None and donnees["document"]["date"] == "2026-11-12"
    props = donnees["propositions"]
    assert [p["texte"] for p in props] == ["La 0.5 sort sur Windows seulement", "Le réglage du dossier partagé est verrouillé",
                                          "Qui relit le catalogue ?", "Lien inconnu"]
    assert props[0]["lien"]["type"] == "remplace" and props[0]["lien"]["texte"] == "Studio Dock aussi sur Mac"
    assert props[1]["lien"]["type"] == "tranche" and props[1]["lien"]["texte"] == "Verrouiller le dossier partagé ?"
    assert props[2]["extrait"] == "" and props[2]["lien"] is None  # citation inventée retirée, point ouvert sans lien
    assert props[3]["lien"] is None
    # Le prompt montre le journal en vigueur sous des références courtes
    prompt = faux_modele.requetes[0][1]["content"]
    assert "D1 · Décision en vigueur (2026-11-10) : Studio Dock aussi sur Mac" in prompt
    assert "P1 · Point ouvert" in prompt and "--- DÉBUT DU DOCUMENT ---" in prompt


def test_ia_qui_ne_repond_pas(client, projet, faux_modele):
    faux_modele.file(ia.IAIndisponible("Le modèle d'IA ne répond pas."))
    r = client.post(f"/api/projets/{projet['id']}/analyser", data={"texte": "Un compte rendu."})
    assert r.status_code == 200 and r.json()["erreur_ia"] == "Le modèle d'IA ne répond pas."


def test_reponse_illisible(client, projet, faux_modele):
    faux_modele.file("Désolé, je ne peux pas.")
    r = client.post(f"/api/projets/{projet['id']}/analyser", data={"texte": "Un compte rendu."})
    assert "lisibles" in r.json()["erreur_ia"]


def test_reglage_depuis_un_fichier_env(tmp_path, monkeypatch):
    dossier = tmp_path / "app"
    dossier.mkdir()
    (dossier / ".env").write_text("API_base=https://ia.exemple/v1/\nAPI_Key=secret\nCA bundle=C:/certs/ent.crt\nMODEL=qwen\n",
                                  encoding="utf-8")
    monkeypatch.setattr(ia, "_dossier_env", lambda: dossier)
    r = ia.reglage()
    assert r is not None and r.api_base == "https://ia.exemple/v1" and r.model == "qwen" and r.ca_bundle == "C:/certs/ent.crt"
    assert ia.etat() == {"configure": True, "source": "env", "connexion": "Fichier .env", "modele": "qwen"}
    assert "secret" not in str(ia.etat())
