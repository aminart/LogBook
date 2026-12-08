# Sécurité de LogBook

LogBook est un serveur local (FastAPI) qui écoute sur `127.0.0.1:8170` et sert son interface. « Local » ne veut pas dire
« à l'abri » : n'importe quel site ouvert dans le navigateur peut envoyer des requêtes à 127.0.0.1. Les garde-fous
ci-dessous sont communs à la suite Studio Dock.

| Risque | Protection |
|---|---|
| Un site fait pointer son domaine vers 127.0.0.1 et lit le journal (« DNS rebinding ») | Seuls les hôtes `127.0.0.1`, `localhost` et `::1` sont acceptés (`backend/securite.py`). |
| Une page piégée ajoute, modifie ou supprime des points à votre insu (requête envoyée depuis un autre site) | Toute requête qui modifie doit venir de l'interface de LogBook (en-tête Origin identique) ; une autre app locale est aussi refusée. Pas de CORS. |
| L'interface affichée dans une page tierce | En-têtes `X-Frame-Options: DENY`, `frame-ancestors 'none'`, `Cross-Origin-Resource-Policy: same-origin`. |
| Identifiant piégé dans une adresse (`../`) | Les identifiants sont vérifiés (16 caractères hexadécimaux) avant tout accès. |
| Fichier importé trop gros ou piégé | 25 Mo au plus ; seuls .msg, .eml, .pdf, .docx, .md et .txt sont lus, comme du texte. Les fichiers d'origine ne sont pas conservés ; aucun code n'est exécuté depuis un document. |
| Texte d'un document affiché dans l'interface | Affiché comme du texte (React l'échappe) ; aucune insertion de HTML. |
| Clé du modèle d'IA | Lue dans Studio Dock (chiffrée avec le compte Windows) ou dans `.env` ; jamais renvoyée à l'interface ni écrite dans un journal. |
| L'IA invente une citation | Un extrait qui ne figure pas mot pour mot dans le document est écarté. |

## À la charge de l'équipe

- **Données au repos** : la base (`%LOCALAPPDATA%\LogBook\logbook.sqlite3`) contient le texte des mails et comptes
  rendus importés, en clair dans votre profil. Pour des projets sensibles, gardez le chiffrement du disque (BitLocker)
  activé.
- **Contenu envoyé au modèle d'IA** : le texte des documents importés part vers le modèle réglé dans Studio Dock.
  N'utilisez qu'un modèle autorisé par l'entreprise pour ces contenus.
- **Dossier partagé** : qui peut écrire dans le dossier de l'équipe peut remplacer `LogBook.exe` sur tous les postes.
  Limitez l'écriture aux personnes qui préparent les versions.
- **Exe non signé** : Windows (SmartScreen) peut afficher une alerte ; une signature de code de l'entreprise prouverait
  l'origine.

## Signaler un problème

Ouvrez un *Security advisory* privé sur GitHub (onglet Security du dépôt), plutôt qu'une issue publique.
