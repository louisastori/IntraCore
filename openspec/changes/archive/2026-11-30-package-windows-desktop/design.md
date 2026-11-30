# Design

## Context

Le bureau de développement s’exécute directement et l’API locale fonctionne avec Uvicorn. Le dossier autonome assemble les deux.

## Decisions

- PyInstaller 6.22.3 construit un dossier backend contenant CPython et les dépendances. La configuration de démonstration est copiée à côté de son exécutable. PyInstaller reste dans un groupe de dépendances de construction. [Utilisation de PyInstaller](https://www.pyinstaller.org/en/stable/usage.html)
- Le backend embarqué réserve un socket IPv4 sur `127.0.0.1` avec un port attribué par Windows et écrit ce port sur sa sortie standard. Uvicorn utilise le même socket. Le bureau lit ce message sur son thread réseau.
- Le bureau cherche `backend/IntraCoreBackend.exe` à côté de son propre exécutable. Dans le dossier de développement, il continue à consulter le backend local sur le port `8000`. Dans le dossier autonome, il conserve la référence de son processus enfant et libère ce processus à la fermeture.
- Le script PowerShell produit un dossier neuf et une ZIP. Le fichier utilisateur reste dans le dossier local IntraCore, selon la convention de gestion des sites.

## Risks / Trade-offs

- L’exécutable principal et son dossier backend doivent être distribués ensemble. Une ZIP conserve cette structure.
- Une validation locale avec un environnement sans chemins d’outils vérifie le démarrage de la distribution. La recette finale doit aussi passer sur un poste Windows distinct.
