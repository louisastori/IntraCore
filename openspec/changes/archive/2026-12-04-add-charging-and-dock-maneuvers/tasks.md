# Tasks

## 1. Plan de recharge et repères des quais

- [x] 1.1 Écrire les tests pytest du plan avant le code, puis étendre le modèle et les validations du backend. Couvrir un plan existant, la sauvegarde et relecture, les parents incompatibles et le recouvrement avec d’autres places, zones ou filmage. Vérifier depuis `backend/` avec `uv run --locked pytest tests/test_layout.py` et les tests de validation du site.
- [x] 1.2 Écrire les tests Rust de dessin et d’orientation dans `layout_editor`, puis ajouter la zone de recharge, ses places et les lignes de quai dans **Modifier le plan** et sur la carte. Vérifier les gestes, la prévisualisation et `cargo test --locked`. Documenter le nouveau format de plan et les règles de placement dans `contracts/README.md`.

## 2. Trajets et changements de cap

- [x] 2.1 Écrire les tests backend de liaison des voies, de passage par des caps intermédiaires, de vitesse signée continue au changement de direction et de refus lors d’un contact intermédiaire. Implémenter les segments horodatés avec les profils, les emprises et le contrôle de trafic existants. Exécuter `uv run --locked pytest tests/test_vehicle_kinematics.py tests/test_fleet_supervision.py` et les tests des manœuvres.
- [x] 2.2 Écrire les tests Rust des poses et des destinations, y compris le passage de −π à π, le refus et une réponse tardive lors d’un changement de site. Afficher la pose orientée, le cap, le sens de mouvement, le chemin prévu et la destination dans la supervision et le rejeu. Vérifier avec `cargo test --locked`. Documenter les trames de télémétrie et les valeurs des profils de démonstration.

## 3. Retour à la recharge

- [x] 3.1 Écrire des tests backend couvrant les places distinctes, la zone pleine, l’accès bloqué, la libération d’une place et la charge mesurée par le temps simulé. Implémenter **Fin de journée**, l’affectation des places et les transitions de charge. Vérifier par des tests de session qu’un chariot commence sa charge uniquement à l’arrêt sur sa place. Documenter la commande de session et ses états.
- [x] 3.2 Écrire et exécuter des tests Rust sur le choix du chariot et l’affichage de la cible, de l’attente et de la charge. Brancher **Fin de journée** et le rendu des places dans **Superviser la simulation**. Vérifier la réaction pour un plan sans recharge.

## 4. Dépôt en marche arrière sur un quai

- [x] 4.1 Écrire les tests d’un dépôt avec recul aligné, d’un quai plein, d’un passage trop étroit et d’une commande sur ancien plan. Ajouter au rejeu de commande le choix de l’emplacement, l’approche et le recul chargé jusqu’à la pose de service. Vérifier par `uv run --locked pytest tests/test_digital_twin.py` et par les tests de dépôt que seuls les dépôts arrivés à l’arrêt sont comptabilisés.
- [x] 4.2 Écrire les tests de lecture des nouvelles trames et d’un rapport antérieur. Afficher les guides et la palette déposée sur le quai dans le rapport. Vérifier avec `cargo test --locked` et documenter le scénario de dépôt et la compatibilité des rapports.

## 5. Intégration Windows

- [x] 5.1 Préparer un site d’essai modifiable avec places de recharge, guides de quai et trajet tournant, puis documenter les trois essais dans `docs/environnements-test.md`. Vérifier que le site s’ouvre via **Sites de test** du raccourci unique dans le paquet Windows et que la recharge, le recul et le virage progressif sont visibles.
- [x] 5.2 Exécuter `uv run --locked pytest`, `uv run --locked ruff format --check .`, `uv run --locked ruff check .` et `uv run --locked mypy --strict intracore tests` dans `backend/`. Depuis `frontend/`, exécuter `cargo test --locked`, `cargo fmt --all -- --check` et `cargo clippy --locked --all-targets -- -D warnings`. Exécuter `openspec validate add-charging-and-dock-maneuvers --strict` et reconstruire le paquet Windows avec `scripts/build-windows.ps1`.

## Workflow follow-up

- Soumettre les résultats et obtenir l’accord de l’utilisateur avant l’archivage OpenSpec. Créer un commit dédié après l’archivage.
