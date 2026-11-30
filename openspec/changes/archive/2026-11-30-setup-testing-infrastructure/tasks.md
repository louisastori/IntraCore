# Tasks — setup-testing-infrastructure

## 1. Vérifications de départ

- [x] 1.1 Préparer les cas de validation avant d’écrire le workflow. Exécuter les contrôles existants de chaque application et constater, dans une copie de validation, qu’un test volontairement en échec et un verrouillage périmé produisent des codes de sortie non nuls. Relever les diagnostics attendus pour comparer les résultats du workflow.

## 2. GitHub Actions

- [x] 2.1 Créer `.github/workflows/quality.yml` avec les déclencheurs vers et sur `main`, les permissions de lecture et le job `Backend Python` sur Windows x64. Valider la syntaxe avec `actionlint .github/workflows/quality.yml` et vérifier depuis `backend/` les étapes `uv sync --locked`, `uv run --locked pytest`, `uv run --locked ruff format --check .`, `uv run --locked ruff check .` et `uv run --locked mypy --strict intracore tests`. Relier les étapes aux commandes du README.
- [x] 2.2 Ajouter le job indépendant `Frontend Rust` sur Windows x64 avec la chaîne fixée par `rust-toolchain.toml`. Valider la syntaxe du workflow et vérifier depuis `frontend/` `cargo build --locked`, `cargo test --locked`, `cargo fmt --all -- --check` et `cargo clippy --locked --all-targets -- -D warnings`. Relier les étapes aux commandes du README.

## 3. Validation du workflow

- [x] 3.1 Vérifier que chaque contrôle a une étape nommée, que le workflow propage les codes d’échec et que les deux jobs sont indépendants. Rejouer les commandes documentées dans un environnement Windows propre et vérifier que les deux fichiers de verrouillage restent identiques. Documenter dans le README la consultation des résultats GitHub et la vérification locale d’une étape en échec.
- [x] 3.2 Exécuter `actionlint .github/workflows/quality.yml` et `openspec validate setup-testing-infrastructure --strict`. Consigner les vérifications exécutées localement et le statut du premier lancement GitHub.

## Résultats de validation

- Copie Windows propre. Installation Python, compilation Rust, 2 tests Python, 1 test Rust, Ruff, Mypy, Rustfmt et Clippy exécutés avec succès. Les empreintes des deux fichiers de verrouillage sont identiques avant et après.
- Dans une copie dédiée aux échecs, pytest a signalé le test volontairement défaillant. uv et Cargo ont refusé les manifestes modifiés et conservé les fichiers de verrouillage.
- Première exécution GitHub en attente de la publication du workflow.

## Workflow follow-up

- Soumettre le changement à la revue avant archivage et commit.
- Une fois le workflow publié sur GitHub avec l’autorisation de l’utilisateur, vérifier les déclenchements prévus et relever les résultats distincts des deux jobs pour la première exécution.
