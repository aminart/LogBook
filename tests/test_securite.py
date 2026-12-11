"""Garde-fous de l'API locale : hôte, origine des requêtes qui modifient, en-têtes."""
from __future__ import annotations


def test_hote_inconnu_refuse_dns_rebinding(client, projet):
    assert client.get("/api/projets", headers={"host": "piege.example.com"}).status_code == 403
    assert client.get(f"/api/projets/{projet['id']}/journal", headers={"host": "piege.example.com:8170"}).status_code == 403
    assert client.get("/health", headers={"host": "localhost:8170"}).status_code == 200


def test_modification_depuis_un_autre_site_refusee(client, projet):
    piege = {"origin": "https://piege.example.com"}
    for chemin, corps in (
        ("/api/projets", {"nom": "Piège"}),
        (f"/api/projets/{projet['id']}/documents", {"texte": "x", "points": []}),
    ):
        assert client.post(chemin, json=corps, headers=piege).status_code == 403
    assert client.post(f"/api/projets/{projet['id']}/analyser", data={"texte": "x"}, headers=piege).status_code == 403
    assert client.post("/api/projets", json={"nom": "A"}, headers={"origin": "http://127.0.0.1:8020"}).status_code == 403
    assert client.post("/api/projets", json={"nom": "B"}, headers={"sec-fetch-site": "cross-site"}).status_code == 403
    assert client.post("/api/projets", json={"nom": "C"}, headers={"origin": "http://127.0.0.1"}).status_code == 201
    assert client.post("/api/projets", json={"nom": "D"}).status_code == 201


def test_identifiants_valides(client):
    assert client.get("/api/documents/..%2F..%2Fetc").status_code in (404, 422)
    assert client.get("/api/documents/ABC").status_code == 422
    assert client.post("/api/points/0123456789abcdef/clore", json={"raison": "x"}).status_code == 404


def test_entetes_de_protection(client):
    r = client.get("/health")
    assert r.headers["x-frame-options"] == "DENY" and r.headers["cross-origin-resource-policy"] == "same-origin"
