# Historique des versions

## [Non publié]

### Ajouté

- Journal du projet : décisions et points ouverts du plus récent au plus ancien, regroupés par jour, avec filtre par mot,
  par type et choix d'afficher ou non les éléments clos.
- Ajout d'un document (mail .msg ou .eml, PDF, Word, Markdown, texte ou texte collé) : l'IA propose les décisions et
  points ouverts, à cocher, corriger et typer avant de les ajouter. Sans modèle d'IA, ajout des points à la main.
- Une nouvelle décision peut remplacer une décision en vigueur (l'ancienne reste, barrée) ou trancher un point ouvert ;
  l'IA le propose à l'ajout d'un document.
- Fiche d'un point : extrait surligné, liens vers ce qu'il remplace ou tranche, document complet ouvert au bon endroit,
  modification et suppression.
- Trancher un point ouvert à la main (avec ou sans document source), ou le clore sans décision, puis le rouvrir.
- Plusieurs projets, création en donnant seulement un nom ; le dernier projet ouvert est retenu.
- Modèle d'IA réglé dans Studio Dock, sinon fichier `.env` (API_BASE, API_KEY, CA_BUNDLE, MODEL).
- Icône marron dans le style de la suite.

### Sécurité

- Une page web ouverte dans le navigateur ne peut ni lire le journal (adresse autre que 127.0.0.1 refusée) ni y écrire
  (requêtes qui modifient acceptées seulement depuis l'interface de LogBook). Voir SECURITY.md.

## [0.1.0]

- Première version, créée depuis le modèle d'app de la suite Studio Dock.
