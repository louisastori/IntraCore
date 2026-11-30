# Tasks — package-windows-desktop

## 1. Lanceur autonome

- [x] 1.1 Écrire les tests de réservation d’un port local et de lecture du port avant les adaptateurs. Vérifier l’échec initial des tests Python et Rust.
- [x] 1.2 Implémenter le point d’entrée du backend embarqué et la gestion du processus enfant par le bureau. Exécuter les tests de transport et les contrôles qualité.

## 2. Assemblage Windows

- [x] 2.1 Verrouiller les outils de construction et ajouter le script d’assemblage. Produire le dossier autonome et son archive ZIP, puis documenter le lancement.
- [x] 2.2 Extraire l’archive en dehors du dépôt et vérifier sur Windows le lancement avec un `PATH` sans outils de développement, l’API locale, le port distinct du backend de développement et la fermeture du seul processus enfant. Exécuter `openspec validate package-windows-desktop --strict`.

## Résultats de validation

- Démarrage de l’archive extraite hors du dépôt avec un `PATH` limité à Windows. Vérification du chargement de la DLL Python incluse, de REST, du WebSocket et de la démonstration visible.
- Fermeture du backend embarqué vérifiée avec un serveur de développement actif sur le port 8000. La démonstration reste accessible après un échec du backend embarqué.
- La recette sur un second poste Windows reste prévue pour la livraison.
