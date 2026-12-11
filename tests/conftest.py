"""Common fixtures: a fresh database per test, no Studio Dock settings, and a fake model (never a real one)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "backend"))

import ia  # noqa: E402
from main import app  # noqa: E402


@pytest.fixture(autouse=True)
def isolement(tmp_path, monkeypatch):
    """Each test has its own database, no Studio Dock AI settings and no .env file."""
    monkeypatch.setenv("LOGBOOK_DATA", str(tmp_path / "donnees"))
    monkeypatch.setenv("STUDIODOCK_IA", str(tmp_path / "studiodock-ia"))
    monkeypatch.setattr(ia, "_dossier_env", lambda: tmp_path / "sans-env")
    for nom in ("LOGBOOK_API_BASE", "LOGBOOK_API_KEY", "LOGBOOK_CA_BUNDLE", "LOGBOOK_MODEL"):
        monkeypatch.delenv(nom, raising=False)


@pytest.fixture
def client():
    return TestClient(app, base_url="http://127.0.0.1")


class FauxModele:
    """Replaces the model: answers are queued, requests are kept to check the prompts."""

    def __init__(self) -> None:
        self.reponses: list[str | Exception] = []
        self.requetes: list[list[dict[str, str]]] = []

    def file(self, reponse: dict | str | Exception) -> None:
        self.reponses.append(json.dumps(reponse, ensure_ascii=False) if isinstance(reponse, dict) else reponse)

    def discuter(self, messages, **_):
        self.requetes.append(messages)
        if not self.reponses:
            raise AssertionError("Le faux modèle n'a plus de réponse en file.")
        reponse = self.reponses.pop(0)
        if isinstance(reponse, Exception):
            raise reponse
        return reponse


@pytest.fixture
def faux_modele(monkeypatch):
    faux = FauxModele()
    monkeypatch.setattr(ia, "discuter", faux.discuter)
    monkeypatch.setattr(ia, "reglage", lambda: ia.Reglage("env", "Test", "http://modele.test/v1", "", "", "test-model"))
    return faux


@pytest.fixture
def projet(client):
    return client.post("/api/projets", json={"nom": "Studio Dock"}).json()
