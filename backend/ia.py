"""Access to the AI model: the one set in Studio Dock (Réglages › Modèles d'IA), otherwise a .env file.

.env (next to LogBook.exe, or at the repository root in development), names are case-insensitive:
    API_BASE=https://…/v1
    API_KEY=…
    CA_BUNDLE=C:\\…\\entreprise.crt     (optional)
    MODEL=…
The key is never returned to the interface nor written in a log.
"""
from __future__ import annotations

import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import httpx

import studiodock_ia
from app_info import APP_ID


class IAIndisponible(RuntimeError):
    """No model configured, or the model did not answer; the message is shown to the user."""


@dataclass(frozen=True)
class Reglage:
    source: str  # "studiodock" or "env"
    nom: str  # connection name shown to the user
    api_base: str
    api_key: str
    ca_bundle: str
    model: str
    context_tokens: int = 32_000
    max_output_tokens: int = 0


def _dossier_env() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def _lire_env() -> dict[str, str]:
    valeurs: dict[str, str] = {}
    fichier = _dossier_env() / ".env"
    try:
        lignes = fichier.read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        lignes = []
    for ligne in lignes:
        if m := re.match(r"^\s*([A-Za-z_][A-Za-z0-9_ ]*?)\s*=\s*(.*?)\s*$", ligne):
            if not ligne.lstrip().startswith("#"):
                valeurs[m.group(1).upper().replace(" ", "_")] = m.group(2).strip().strip('"').strip("'")
    for nom in ("LOGBOOK_API_BASE", "LOGBOOK_API_KEY", "LOGBOOK_CA_BUNDLE", "LOGBOOK_MODEL"):
        if os.environ.get(nom):
            valeurs[nom.removeprefix("LOGBOOK_")] = os.environ[nom]
    return valeurs


def reglage() -> Reglage | None:
    """Model to use, or None when nothing is configured."""
    choix = studiodock_ia.pour_app(APP_ID)
    if choix is not None:
        c = choix.connexion
        return Reglage("studiodock", c.name, c.api_base, c.api_key, c.ca_bundle, choix.model,
                       c.context_tokens, c.max_output_tokens)
    env = _lire_env()
    base = env.get("API_BASE", "").rstrip("/")
    model = env.get("MODEL") or env.get("MODELE") or env.get("API_MODEL") or ""
    if base and model:
        return Reglage("env", "Fichier .env", base, env.get("API_KEY", ""),
                       env.get("CA_BUNDLE") or env.get("CA_BUNDLE_PATH") or "", model)
    return None


def etat() -> dict[str, object]:
    r = reglage()
    if r is None:
        return {"configure": False}
    return {"configure": True, "source": r.source, "connexion": r.nom, "modele": r.model}


def discuter(messages: list[dict[str, str]], *, temperature: float = 0.1) -> str:
    """Sends a chat request to the OpenAI-compatible endpoint and returns the answer text."""
    r = reglage()
    if r is None:
        raise IAIndisponible("Aucun modèle d'IA n'est réglé : choisissez-en un dans Studio Dock, Réglages › Modèles d'IA.")
    corps: dict[str, object] = {"model": r.model, "messages": messages, "temperature": temperature}
    if r.max_output_tokens:
        corps["max_tokens"] = r.max_output_tokens
    entetes = {"Authorization": f"Bearer {r.api_key}"} if r.api_key else {}
    verification: str | bool = r.ca_bundle if r.ca_bundle and Path(r.ca_bundle).is_file() else True
    try:
        with httpx.Client(timeout=httpx.Timeout(300, connect=15), verify=verification) as client:
            reponse = client.post(f"{r.api_base}/chat/completions", json=corps, headers=entetes)
    except httpx.ConnectError as exc:
        raise IAIndisponible("Le modèle d'IA ne répond pas : vérifiez la connexion réseau et le certificat de "
                             "l'entreprise.") from exc
    except httpx.TimeoutException as exc:
        raise IAIndisponible("Le modèle d'IA a mis trop de temps à répondre. Réessayez.") from exc
    except httpx.HTTPError as exc:
        raise IAIndisponible("Le modèle d'IA ne répond pas.") from exc
    if reponse.status_code in (401, 403):
        raise IAIndisponible("Le modèle d'IA refuse la clé : vérifiez-la dans Studio Dock.")
    if reponse.status_code >= 400:
        raise IAIndisponible(f"Le modèle d'IA a renvoyé une erreur ({reponse.status_code}).")
    try:
        return str(reponse.json()["choices"][0]["message"]["content"] or "")
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise IAIndisponible("Réponse du modèle d'IA illisible.") from exc
