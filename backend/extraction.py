"""Proposals from the AI: decisions and open points found in a document, with their links to the journal.

The model sees the document and the elements still in force (decisions in force, open points) under short
references (D1, P1…). It answers in JSON; everything is checked here before reaching the user:
  - a type other than "decision" / "ouvert" is dropped;
  - a quote that is not in the document is dropped (no invented quotes);
  - a link to an unknown reference, or of the wrong kind, is dropped.
"""
from __future__ import annotations

import json
import re
import unicodedata
from typing import Any

import ia
import stockage

CONSIGNES = """Tu tiens le journal de bord d'un projet. On te donne un document (mail, compte rendu, notes…).
Repère uniquement :
- les DÉCISIONS : ce qui a été tranché, validé, choisi, adopté ou abandonné ;
- les POINTS OUVERTS : les questions encore sans réponse, les choix à trancher plus tard, les points de vigilance ou risques signalés.
Ignore les simples tâches (« X envoie le fichier »), les informations de contexte, les politesses et les signatures.
N'invente rien : chaque point doit s'appuyer sur un passage du document.

Pour chaque point :
- "type" : "decision" ou "ouvert" ;
- "texte" : une phrase courte, autonome et compréhensible hors du document, en français ;
- "extrait" : le passage du document qui le justifie, recopié mot pour mot (une ou deux phrases au plus) ;
- "remplace" : la référence (D1, D2…) d'une décision en vigueur que cette nouvelle décision contredit ou remplace, sinon null ;
- "tranche" : la référence (P1, P2…) d'un point ouvert auquel cette décision répond, sinon null.
Seule une décision peut remplacer ou trancher. Ne relie un point que si le lien est clair.

Donne aussi "date" : la date du document (réunion, envoi) au format AAAA-MM-JJ si elle y figure, sinon null.

Réponds uniquement avec un objet JSON, sans texte autour :
{"date": "AAAA-MM-JJ" | null, "points": [{"type": "...", "texte": "...", "extrait": "...", "remplace": null, "tranche": null}]}
Si le document ne contient ni décision ni point ouvert : {"date": null, "points": []}."""


def _norm(texte: str) -> str:
    texte = unicodedata.normalize("NFKC", texte).lower()
    texte = texte.replace("’", "'").replace("«", '"').replace("»", '"')
    return " ".join(texte.split())


def _limite_caracteres(context_tokens: int) -> int:
    # About 3 characters per token in French, keeping room for instructions, journal and answer
    return max(8_000, min(int(context_tokens * 3 * 0.6), 200_000))


def _references(en_vigueur: list[dict[str, Any]]) -> tuple[str, dict[str, dict[str, Any]]]:
    lignes, refs = [], {}
    d = p = 0
    for point in en_vigueur[:80]:
        if point["type"] == "decision":
            d += 1
            ref = f"D{d}"
        else:
            p += 1
            ref = f"P{p}"
        refs[ref] = point
        genre = "Décision en vigueur" if point["type"] == "decision" else "Point ouvert"
        lignes.append(f"{ref} · {genre} ({point['date']}) : {point['texte']}")
    return ("\n".join(lignes) or "(journal vide)"), refs


def extraire_json(reponse: str) -> dict[str, Any]:
    """Finds the JSON object in the answer (ignores reasoning blocks and ``` fences)."""
    texte = re.sub(r"<think>.*?</think>", "", reponse, flags=re.S | re.I)
    texte = re.sub(r"```(?:json)?", "", texte)
    debut, fin = texte.find("{"), texte.rfind("}")
    if debut == -1 or fin <= debut:
        raise ia.IAIndisponible("Le modèle d'IA n'a pas renvoyé de propositions lisibles. Réessayez.")
    try:
        donnees = json.loads(texte[debut:fin + 1])
    except json.JSONDecodeError as exc:
        raise ia.IAIndisponible("Le modèle d'IA n'a pas renvoyé de propositions lisibles. Réessayez.") from exc
    return donnees if isinstance(donnees, dict) else {}


def proposer(projet_id: str, document: dict[str, Any]) -> dict[str, Any]:
    """Asks the model for proposals; returns {"date", "propositions", "tronque"}."""
    r = ia.reglage()
    en_vigueur = stockage.points_en_vigueur(projet_id)
    journal, refs = _references(en_vigueur)
    texte = document["texte"]
    limite = _limite_caracteres(r.context_tokens if r else 32_000)
    tronque = len(texte) > limite
    extrait_doc = texte[:limite]

    messages = [
        {"role": "system", "content": CONSIGNES},
        {"role": "user", "content": (
            f"Éléments du journal encore en vigueur :\n{journal}\n\n"
            f"Document : {document.get('titre') or 'sans titre'}\n"
            f"--- DÉBUT DU DOCUMENT ---\n{extrait_doc}\n--- FIN DU DOCUMENT ---"
        )},
    ]
    donnees = extraire_json(ia.discuter(messages))

    texte_norm = _norm(texte)
    propositions = []
    for brut in donnees.get("points") or []:
        if not isinstance(brut, dict) or brut.get("type") not in stockage.TYPES:
            continue
        phrase = " ".join(str(brut.get("texte") or "").split())
        if not phrase:
            continue
        extrait = " ".join(str(brut.get("extrait") or "").split())
        if extrait and _norm(extrait) not in texte_norm:
            extrait = ""  # quote not found word for word in the document: not shown
        lien = None
        if brut["type"] == "decision":
            for cle, genre, attendu in (("remplace", "remplace", "decision"), ("tranche", "tranche", "ouvert")):
                cible = refs.get(str(brut.get(cle) or "").strip().upper())
                if cible and cible["type"] == attendu:
                    lien = {"type": genre, "cible": cible["id"], "texte": cible["texte"], "date": cible["date"]}
                    break
        propositions.append({"type": brut["type"], "texte": phrase, "extrait": extrait, "lien": lien})

    date_doc = donnees.get("date")
    date_doc = stockage.date_valide(date_doc) if isinstance(date_doc, str) and re.match(r"\d{4}-\d{2}-\d{2}", date_doc) else None
    return {"date": date_doc, "propositions": propositions, "tronque": tronque}
