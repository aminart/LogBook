"""Projects, documents, points and their links (replaces / settles / closed without decision)."""
from __future__ import annotations


def _ajouter(client, projet_id, points, date="2026-11-09", titre="CR point", texte="Texte du compte rendu."):
    r = client.post(f"/api/projets/{projet_id}/documents",
                    json={"titre": titre, "type": "compte-rendu", "date": date, "texte": texte, "points": points})
    assert r.status_code == 201, r.text
    return r.json()


def _points(client, projet_id):
    return {p["texte"]: p for p in client.get(f"/api/projets/{projet_id}/journal").json()["points"]}


def test_creer_et_lister_des_projets(client):
    assert client.get("/api/projets").json() == []
    r = client.post("/api/projets", json={"nom": "  Studio   Dock "})
    assert r.status_code == 201 and r.json()["nom"] == "Studio Dock"
    assert client.post("/api/projets", json={"nom": "studio dock"}).status_code == 409  # doublon
    assert client.post("/api/projets", json={"nom": "   "}).status_code == 409
    assert [p["nom"] for p in client.get("/api/projets").json()] == ["Studio Dock"]


def test_renommer_un_projet(client, projet):
    r = client.patch(f"/api/projets/{projet['id']}", json={"nom": "Studio Dock 2"})
    assert r.status_code == 200 and r.json()["nom"] == "Studio Dock 2"


def test_journal_d_un_projet_inconnu(client):
    assert client.get("/api/projets/0123456789abcdef/journal").status_code == 404
    assert client.get("/api/projets/../journal").status_code == 404


def test_document_et_points_dans_le_journal(client, projet):
    resultat = _ajouter(client, projet["id"], [
        {"type": "decision", "texte": "Installer depuis Téléchargements", "extrait": "Décision : installer…"},
        {"type": "ouvert", "texte": "Verrouiller le dossier partagé ?"},
    ])
    journal = client.get(f"/api/projets/{projet['id']}/journal").json()
    assert len(journal["points"]) == 2 and len(journal["documents"]) == 1
    point = journal["points"][0]
    assert point["date"] == "2026-11-09" and point["document_titre"] == "CR point"
    doc = client.get(f"/api/documents/{resultat['document_id']}").json()
    assert doc["texte"] == "Texte du compte rendu."


def test_document_vide_refuse(client, projet):
    r = client.post(f"/api/projets/{projet['id']}/documents", json={"titre": "x", "texte": "  ", "points": []})
    assert r.status_code == 409


def test_une_decision_remplace_une_autre(client, projet):
    _ajouter(client, projet["id"], [{"type": "decision", "texte": "Connexion directe à SharePoint"}], date="2026-11-04")
    ancienne = _points(client, projet["id"])["Connexion directe à SharePoint"]
    _ajouter(client, projet["id"], [{"type": "decision", "texte": "Téléchargement par le navigateur",
                                     "lien": {"type": "remplace", "cible": ancienne["id"]}}])
    points = _points(client, projet["id"])
    nouvelle = points["Téléchargement par le navigateur"]
    assert points["Connexion directe à SharePoint"]["remplace_par"] == nouvelle["id"]
    assert nouvelle["remplace"] == ancienne["id"]


def test_une_decision_tranche_un_point_ouvert(client, projet):
    _ajouter(client, projet["id"], [{"type": "ouvert", "texte": "Versions Mac ?"}])
    question = _points(client, projet["id"])["Versions Mac ?"]
    resultat = _ajouter(client, projet["id"], [{"type": "decision", "texte": "Seul Studio Dock sur Mac",
                                                "lien": {"type": "tranche", "cible": question["id"]}}],
                        date="2026-11-12")
    assert resultat["liens"] == 1
    assert _points(client, projet["id"])["Versions Mac ?"]["tranche_par"] == resultat["points"][0]


def test_liens_invalides_ignores(client, projet):
    _ajouter(client, projet["id"], [{"type": "ouvert", "texte": "Question"}, {"type": "decision", "texte": "Décision"}])
    points = _points(client, projet["id"])
    resultat = _ajouter(client, projet["id"], [
        {"type": "decision", "texte": "Remplace une question", "lien": {"type": "remplace", "cible": points["Question"]["id"]}},
        {"type": "ouvert", "texte": "Un point ouvert ne tranche rien", "lien": {"type": "tranche", "cible": points["Question"]["id"]}},
        {"type": "decision", "texte": "Tranche une décision", "lien": {"type": "tranche", "cible": points["Décision"]["id"]}},
    ])
    assert resultat["liens"] == 0
    points = _points(client, projet["id"])
    assert points["Question"]["tranche_par"] is None and points["Décision"]["remplace_par"] is None


def test_deux_points_ne_ferment_pas_le_meme_element(client, projet):
    _ajouter(client, projet["id"], [{"type": "ouvert", "texte": "Question"}])
    cible = _points(client, projet["id"])["Question"]["id"]
    resultat = _ajouter(client, projet["id"], [
        {"type": "decision", "texte": "Réponse 1", "lien": {"type": "tranche", "cible": cible}},
        {"type": "decision", "texte": "Réponse 2", "lien": {"type": "tranche", "cible": cible}},
    ])
    assert resultat["liens"] == 1


def test_lien_vers_un_autre_projet_ignore(client, projet):
    autre = client.post("/api/projets", json={"nom": "Autre"}).json()
    _ajouter(client, autre["id"], [{"type": "ouvert", "texte": "Question ailleurs"}])
    cible = _points(client, autre["id"])["Question ailleurs"]["id"]
    resultat = _ajouter(client, projet["id"], [{"type": "decision", "texte": "D", "lien": {"type": "tranche", "cible": cible}}])
    assert resultat["liens"] == 0


def test_trancher_un_point_a_la_main(client, projet):
    resultat = _ajouter(client, projet["id"], [{"type": "ouvert", "texte": "Versions Mac ?"}])
    question = _points(client, projet["id"])["Versions Mac ?"]
    r = client.post(f"/api/points/{question['id']}/trancher",
                    json={"texte": "Seul Studio Dock sur Mac", "date": "2026-12-03", "contexte": "Décidé à l'oral."})
    assert r.status_code == 201
    points = _points(client, projet["id"])
    decision = points["Seul Studio Dock sur Mac"]
    assert decision["type"] == "decision" and decision["tranche"] == question["id"]
    assert decision["date"] == "2026-12-03" and decision["extrait"] == "Décidé à l'oral." and decision["document_id"] is None
    assert points["Versions Mac ?"]["tranche_par"] == decision["id"]
    # Déjà tranché : refusé
    assert client.post(f"/api/points/{question['id']}/trancher", json={"texte": "Encore"}).status_code == 409
    # Avec un document du projet
    _ajouter(client, projet["id"], [{"type": "ouvert", "texte": "Autre question"}])
    autre = _points(client, projet["id"])["Autre question"]
    r = client.post(f"/api/points/{autre['id']}/trancher",
                    json={"texte": "Réponse", "document_id": resultat["document_id"]})
    assert r.status_code == 201


def test_on_ne_tranche_pas_une_decision(client, projet):
    _ajouter(client, projet["id"], [{"type": "decision", "texte": "D"}])
    point = _points(client, projet["id"])["D"]
    assert client.post(f"/api/points/{point['id']}/trancher", json={"texte": "x"}).status_code == 409


def test_clore_sans_decision_puis_rouvrir(client, projet):
    _ajouter(client, projet["id"], [{"type": "ouvert", "texte": "Question"}])
    point = _points(client, projet["id"])["Question"]
    assert client.post(f"/api/points/{point['id']}/clore", json={"raison": " "}).status_code == 409
    assert client.post(f"/api/points/{point['id']}/clore", json={"raison": "Plus d'actualité"}).status_code == 200
    assert _points(client, projet["id"])["Question"]["clos_raison"] == "Plus d'actualité"
    assert client.post(f"/api/points/{point['id']}/rouvrir").status_code == 200
    assert _points(client, projet["id"])["Question"]["clos_raison"] is None


def test_modifier_et_supprimer_un_point(client, projet):
    _ajouter(client, projet["id"], [{"type": "ouvert", "texte": "Question"}])
    question = _points(client, projet["id"])["Question"]
    assert client.patch(f"/api/points/{question['id']}", json={"texte": "Question reformulée"}).status_code == 200
    r = client.post(f"/api/points/{question['id']}/trancher", json={"texte": "Réponse"})
    decision_id = r.json()["decision_id"]
    # Le point tranché ne se supprime pas tant que sa décision existe
    assert client.delete(f"/api/points/{question['id']}").status_code == 409
    # Supprimer la décision : la question redevient ouverte
    assert client.delete(f"/api/points/{decision_id}").status_code == 200
    assert _points(client, projet["id"])["Question reformulée"]["tranche_par"] is None
