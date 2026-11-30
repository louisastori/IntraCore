# Design

## Context

Le socle fournit un backend Python et une application Rust, chacun avec ses tests, ses commandes de contrôle et son propre fichier de verrouillage. GitHub est configuré comme distant du dépôt local. Les déclencheurs et les résultats attendus sont décrits dans la [spécification des contrôles du dépôt](specs/repository-quality-checks/spec.md).

## Goals / Non-Goals

- Rejouer les vérifications locales dans un environnement Windows propre pour chaque application et rendre chaque résultat identifiable dans GitHub.
- Garder la validation interactive de la fenêtre dans la procédure locale documentée par `initialize-project`.

## Decisions

### Workflow GitHub

Un fichier `.github/workflows/quality.yml` définira le workflow `Quality checks`. Les événements `pull_request` (ouverture, réouverture, nouveau commit) filtrent la branche cible `main`. L’événement `push` filtre également `main`. Le runner hébergé `windows-2025` reprend l’environnement Windows x64 visé par le socle et fournit MSVC, le SDK Windows et rustup. [Syntaxe GitHub Actions](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) · [Images des runners GitHub](https://github.com/actions/runner-images/blob/main/README.md)

Les tâches `Backend Python` et `Frontend Rust` ont des environnements séparés et s’exécutent indépendamment. Les commandes PowerShell ont une étape nommée par contrôle. Le résultat de l’étape reflète le code de sortie de sa commande. Le workflow dispose d’un accès en lecture au contenu du dépôt et récupère les sources avec `actions/checkout` sans conserver les identifiants Git dans la copie de travail. [Syntaxe GitHub Actions](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)

### Outils par application

| Tâche | Répertoire et installation | Commandes de contrôle |
| --- | --- | --- |
| Backend Python | `backend/`, `astral-sh/setup-uv` avec uv 0.13.10, sélection de Python par `.python-version`, puis `uv sync --locked` | `uv run --locked pytest` · `uv run --locked ruff format --check .` · `uv run --locked ruff check .` · `uv run --locked mypy --strict intracore tests` |
| Frontend Rust | `frontend/`, rustup lit `rust-toolchain.toml` pour la version Rust et ses composants, puis `cargo build --locked` | `cargo test --locked` · `cargo fmt --all -- --check` · `cargo clippy --locked --all-targets -- -D warnings` |

Les actions de récupération des sources et d’installation d’uv seront référencées par des SHA de versions publiées, confirmés lors de l’implémentation. Les commandes déjà documentées dans le README demeurent la référence pour reproduire chaque étape. [Documentation uv pour GitHub Actions](https://docs.astral.sh/uv/guides/integration/github/)

## Risks / Trade-offs

- Un runner Windows propre retélécharge et compile des dépendances. Les fichiers verrouillés et la version d’outillage documentée permettent de contrôler la résolution indépendamment des caches.
- Une réussite locale confirme les commandes. L’exécution sur GitHub confirmera séparément la configuration du runner, les déclencheurs et les résultats affichés après publication.
