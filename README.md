# LogBook

Le journal de bord de vos projets : déposez vos mails et comptes rendus, l'IA y repère les **décisions** et les
**points ouverts**, vous validez. Vous retrouvez ensuite ce qui a été décidé, quand et pourquoi, avec le passage du
document qui le dit.

App de la suite Studio Dock (design system Night Navy, contrat du portail, modèle d'IA réglé dans Studio Dock).
Usage personnel : les données restent sur le poste.

## Ce que fait l'app

- **Un écran, le journal du projet** : les points du plus récent au plus ancien, regroupés par jour. Une barre filtre
  le journal (mot, nom, document), un choix Tout / Décisions / Points ouverts, une case pour masquer les éléments clos.
- **Deux types de points** : *Décision* (ce qui a été tranché) et *Point ouvert* (question en suspens, point de
  vigilance).
- **Ajouter un document** (panneau à droite) : mail Outlook (.msg), mail (.eml), PDF, Word (.docx), Markdown, texte, ou
  un texte collé. L'IA propose des points déjà cochés ; on décoche ce qui est faux, on corrige le texte, on choisit le
  type. Sans modèle d'IA réglé, le document est lu et on ajoute les points à la main.
- **Liens entre points** : une nouvelle décision peut **remplacer** une décision en vigueur (l'ancienne est barrée) ou
  **trancher** un point ouvert (il passe en gris, avec une coche). L'IA les propose à l'ajout d'un document ; on peut
  aussi trancher un point à la main depuis sa fiche, ou le **clore sans décision** avec une raison.
- **Fiche d'un point** (panneau à droite) : texte, date, source, extrait surligné, liens vers ce qu'il remplace ou
  tranche, ouverture du document complet au bon endroit. Modifier ou supprimer un point saisi par erreur.
- **Plusieurs projets** : choix dans l'en-tête, « + Nouveau projet… » (un nom suffit).

Rien n'est jamais effacé quand une décision change : l'ancienne reste dans le journal, reliée à celle qui la remplace.

## Lancer en développement

Prérequis : Python 3.11 ou plus, Node.js 20 ou plus.

```
pip install -r requirements-dev.txt
cd frontend && npm install && cd ..
start_dev.bat
```

Sur Mac : `python backend/launcher.py --no-browser` dans un terminal, `cd frontend && npm run dev` dans un autre, puis
http://localhost:5173.

Tests : `python -m pytest` (le modèle d'IA n'est jamais appelé : il est remplacé par un faux modèle).
Interface : `cd frontend && npx tsc --noEmit -p . && npm run build`.

## Modèle d'IA

LogBook utilise le modèle réglé dans **Studio Dock › Réglages › Modèles d'IA** (pour l'app « logbook », sinon le modèle
par défaut). Sans Studio Dock, un fichier `.env` à côté de `LogBook.exe` (ou à la racine du dépôt en développement)
suffit :

```
API_BASE=https://…/v1
API_KEY=…
CA_BUNDLE=C:\chemin\vers\certificat-entreprise.crt
MODEL=nom-du-modele
```

Tout service compatible OpenAI convient. La clé n'est jamais renvoyée à l'interface. Le fichier `.env` est ignoré par
git.

Ce que l'IA reçoit : le texte du document et la liste des décisions en vigueur et des points ouverts du projet (pour
proposer « remplace » ou « tranche »). Une citation qu'elle donne mais qui n'est pas mot pour mot dans le document est
écartée.

## Où sont les données

Une base SQLite, sur ce poste uniquement :

| Système | Dossier |
|---|---|
| Windows | `%LOCALAPPDATA%\LogBook\logbook.sqlite3` |
| Mac | `~/Library/Application Support/LogBook/logbook.sqlite3` |
| Linux | `~/.local/share/logbook/logbook.sqlite3` |

La variable `LOGBOOK_DATA` permet de choisir un autre dossier. Le texte des documents importés y est enregistré (pas
les fichiers d'origine). Pour sauvegarder LogBook, copiez ce fichier.

## Contrat de Studio Dock

```
LogBook.exe [--port 8170] [--no-browser] [--version]
GET /health -> {"status": "ok", "app": "logbook", "name": "LogBook", "version": "x.y.z"}
```

Port réservé : **8170**. Port imposé déjà pris : sortie avec le code 2. Voir `tests/test_contrat.py`.

Pour l'ajouter au portail : Studio Dock › Préparer pour l'équipe › Applications, type « S'ouvre dans le navigateur »,
icône `icone/app.svg`.

## Fabriquer l'exe

```
build_exe.bat
```

L'exe est dans `dist\`. Chaque release GitHub contient aussi l'exe tout prêt (`LogBook-X.Y.Z.exe`, voir « Versions »).

## Versions

Le numéro vit uniquement dans `VERSION`. Pour publier :

1. `python scripts/bump_version.py patch|minor|major` (met à jour `VERSION`, `frontend/package.json` et date la
   section « Non publié » du CHANGELOG) ;
2. ouvrir une PR avec ces changements et la fusionner sur `main`.

Le workflow « Release » crée alors le tag **`vX.Y.Z`** et la release (notes tirées du CHANGELOG), puis le workflow
« Build Windows exe » y joint `LogBook-X.Y.Z.exe` et `LogBook-X.Y.Z-windows.zip`. Les PR qui ne changent pas `VERSION`
ne publient rien. Les tests (`pytest`, `tsc`, build de l'interface) tournent sur chaque PR.

## Structure

| Fichier | Rôle |
|---|---|
| `backend/main.py` | Routes `/api/…`, `/health`, interface compilée. |
| `backend/stockage.py` | Base SQLite : projets, documents, points et leurs liens. |
| `backend/lecture.py` | Lecture des fichiers importés (.msg, .eml, .pdf, .docx, .md, .txt). |
| `backend/extraction.py` | Consignes à l'IA et vérification de ses propositions. |
| `backend/ia.py` | Modèle d'IA : Studio Dock, sinon `.env`. |
| `backend/securite.py` | Protection de l'API locale (commune à la suite). |
| `backend/studiodock_ia.py`, `backend/launcher.py` | Copies du modèle de la suite : ne pas modifier ici. |
| `frontend/src/` | Interface : `App.tsx` (en-tête, projets), `Journal.tsx`, `Fiche.tsx`, `Ajout.tsx`. |
| `icone/` | Icône de l'app (marron), petite version, `.ico`, `.icns`. |

Sécurité : voir [SECURITY.md](SECURITY.md).
