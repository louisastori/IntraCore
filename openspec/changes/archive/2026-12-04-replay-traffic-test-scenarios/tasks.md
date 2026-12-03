# Tasks

## 1. Calcul des rejeux de trafic

- [x] 1.1 Écrire les tests pytest de découverte et de rejeu avant le code. Couvrir les quatre mouvements à chaque pas, l’approche et la pose conservée au refus, les scénarios absents ou invalides, la reproductibilité, les fichiers préservés et la supervision active intacte. Vérifier que les nouveaux tests échouent avant l’implémentation.
- [x] 1.2 Ajouter le document versionné de scénarios et les routes de liste et de rejeu. Réutiliser le calcul de trafic du pilotage sans enregistrer le rejeu dans les sessions. Exécuter les nouveaux tests et `uv run --locked pytest tests/test_fleet_supervision.py tests/test_digital_twin.py` depuis `backend/`.
- [x] 1.3 Documenter les requêtes, les réponses et leurs erreurs dans `contracts/README.md`. Vérifier les exemples de réponse avec les tests d’intégration de l’API.

## 2. Sélecteur et lecture dans le bureau

- [x] 2.1 Écrire des tests Rust qui échouent avant l’ajout de l’option. Couvrir la sélection par défaut sur un site de trafic, le lancement explicite, la réponse périmée après un changement, la conservation de la dernière trame bloquée et la sélection d’une commande existante.
- [x] 2.2 Brancher la liste et le rejeu sur le transport asynchrone du bureau, puis afficher la lecture de trafic sous le menu de la page actuelle avec la légende de supervision et les contrôles de rejeu. Vérifier avec `cargo test --locked` depuis `frontend/`.

## 3. Jeux d’essai et distribution locale

- [x] 3.1 Versionner la préparation additive du profil de test et mettre à jour `docs/environnements-test.md`. Exécuter la préparation sur une copie de l’espace de test et vérifier que les deux scénarios et les huit sites d’origine sont accessibles avec leurs données.
- [x] 3.2 Exécuter `uv run --locked pytest`, `uv run --locked ruff format --check .`, `uv run --locked ruff check .` et `uv run --locked mypy --strict intracore tests` dans `backend/`, puis `cargo fmt --all -- --check` et `cargo clippy --locked --all-targets -- -D warnings` dans `frontend/`. Valider avec `openspec validate replay-traffic-test-scenarios --strict`.
- [x] 3.3 Construire le paquet Windows avec `scripts/build-windows.ps1` et ouvrir **Sites de test** depuis le raccourci unique. Vérifier dans **Simuler une commande** le lancement et la relecture des deux essais, le maintien de l’alerte, le changement de site et le rejeu d’une commande de test existante. Vérifier que le raccourci ouvre le paquet validé.

## Workflow follow-up

- Soumettre les résultats et obtenir l’accord de l’utilisateur avant l’archivage OpenSpec. Créer un commit Git circonscrit au changement après archivage.
