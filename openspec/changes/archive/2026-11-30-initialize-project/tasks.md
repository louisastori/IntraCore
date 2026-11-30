# Tasks — initialize-project

## 1. Initialisation du dépôt

- [x] 1.1 Créer l’arborescence du monorepo et vérifier les emplacements réservés aux sources, aux tests, aux ressources, à la documentation, aux scripts et aux workflows selon le design. Les manifestes et répertoires partagés sont complétés dans les sections suivantes.
- [x] 1.2 Initialiser Git et créer `.gitignore`. Configurer [le dépôt GitHub IntraCore](https://github.com/louisastori/IntraCore.git) comme distant `origin` et vérifier son URL avec `git remote get-url origin`. Vérifier avec `git rev-parse --show-toplevel` que la racine est IntraCore et avec `git check-ignore` que les environnements, caches et sorties de compilation sont ignorés et que les fichiers de verrouillage restent versionnables.
- [x] 1.3 Créer le README principal. Vérifier qu’il décrit l’objectif, l’arborescence et le workflow OpenSpec, et qu’il pointe vers la feuille de route et les instructions de développement.

## 2. Backend Python

- [x] 2.1 Initialiser `backend/pyproject.toml` et uv avec la version Python de référence, les dépendances d’exécution et de développement et `uv.lock`. Vérifier l’installation avec `uv sync --locked` depuis `backend/` et documenter les prérequis et l’installation dans le README.
- [x] 2.2 Configurer le package `intracore`. Vérifier son import depuis `backend/` avec `uv run --locked python -c "import intracore"`.
- [x] 2.3 Écrire les tests de `GET /health` et de la méthode non autorisée `POST /health`. Avec `uv run --locked pytest`, constater que le test du contrat de santé échoue avant l’implémentation, avec les dépendances et le point d’entrée de test disponibles.
- [x] 2.4 Implémenter FastAPI et `GET /health`. Relancer `uv run --locked pytest`, vérifier que les tests passent, puis les relancer après toute refactorisation. Ajouter la commande de lancement et la réponse de santé attendue au README.

## 3. Frontend Rust

- [x] 3.1 Initialiser le projet Cargo. Fixer la version stable retenue dans `frontend/rust-toolchain.toml`, vérifier le manifeste avec `cargo metadata --no-deps --format-version 1` et documenter rustup et les prérequis MSVC dans le README.
- [x] 3.2 Configurer egui/eframe, générer `Cargo.lock` et vérifier la compilation depuis `frontend/` avec `cargo build --locked`. Documenter cette commande dans le README.
- [x] 3.3 Écrire le premier test Rust de l’état de démarrage utilisé par la fenêtre, dont le titre `IntraCore`. Vérifier avec `cargo test --locked` que le test échoue avant l’initialisation de cet état, sans exiger de session graphique pour ce test.
- [x] 3.4 Créer la fenêtre native initiale et relier son lancement à l’état testé. Vérifier que `cargo test --locked` passe, puis relancer les tests après toute refactorisation. Documenter `cargo run --locked` et la fermeture de la fenêtre dans le README.

## 4. Contrats et configuration

- [x] 4.1 Créer `contracts/schemas/`, `contracts/events/` et les sous-répertoires de `configuration/` prévus dans le design. Vérifier que Git peut suivre les répertoires réservés grâce à leurs fichiers de suivi.
- [x] 4.2 Documenter les frontières entre backend, frontend, contrats et configuration sous `docs/architecture/`. Vérifier que le README pointe vers ce document et que le périmètre HTTP, les futurs échanges et les responsabilités de chaque module y sont décrits.
- [x] 4.3 Préparer les réglages de lancement local. Vérifier que les commandes du README démarrent le backend sur `127.0.0.1:8000` et le frontend sans configuration métier installée.

## 5. Qualité et validation

- [x] 5.1 Configurer pytest, Ruff et Mypy pour `backend/`. Documenter et exécuter `uv run --locked pytest`, `uv run --locked ruff format --check .`, `uv run --locked ruff check .` et `uv run --locked mypy --strict intracore tests`.
- [x] 5.2 Configurer Rustfmt et Clippy pour `frontend/`. Documenter et exécuter `cargo fmt --all -- --check` et `cargo clippy --locked --all-targets -- -D warnings`.
- [x] 5.3 Exécuter la suite Python finale avec `uv run --locked pytest` depuis `backend/`. Confirmer qu’au moins un test a été exécuté, que le contrat JSON et le cas HTTP `405` sont couverts et que la commande termine avec le code `0`.
- [x] 5.4 Exécuter la suite Rust finale avec `cargo test --locked` depuis `frontend/`. Confirmer qu’au moins un test a été exécuté, que la suite fonctionne avec le backend arrêté et que la commande termine avec le code `0`.
- [x] 5.5 Vérifier le démarrage des deux applications sous Windows. Depuis `backend/`, lancer `uv run --locked uvicorn intracore.main:app --host 127.0.0.1 --port 8000` et vérifier le statut et le JSON via `Invoke-WebRequest -UseBasicParsing http://127.0.0.1:8000/health` dans un second terminal. Arrêter le backend, puis exécuter `cargo run --locked` depuis `frontend/` en session graphique. Vérifier le titre, la réactivité et la sortie `0` après fermeture. Contrôler les interfaces et dépendances pour confirmer le périmètre de simulation.
- [x] 5.6 Finaliser et vérifier les commandes de développement et les limites dans le README. Rejouer l’installation à partir d’une copie propre sous Windows, vérifier que les fichiers de verrouillage restent identiques, puis contrôler dans une copie de validation que chaque commande verrouillée refuse son manifeste modifié lorsqu’il exige une nouvelle résolution. Exécuter `openspec validate initialize-project --strict` depuis la racine.

## Workflow follow-up

- Après la validation fonctionnelle, demander l’accord de l’utilisateur pour l’archivage.
- Après accord, archiver le changement avec `$openspec-archive-change initialize-project`, vérifier les spécifications de référence, mettre à jour la feuille de route et créer le commit Git.
