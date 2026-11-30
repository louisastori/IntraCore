# Tasks — define-domain-models

## 1. Contrat commun

- [x] 1.1 Ajouter une fixture multisite commune et écrire les tests Python et Rust avant les modèles. Vérifier la lecture de la fixture, les références invalides, les dimensions limites et le rejet d’une version incompatible. Exécuter `uv run --locked pytest` et `cargo test --locked` et constater l’absence des types attendus.
- [x] 1.2 Implémenter les modèles et la validation de référence dans `intracore.domain`, puis générer le document JSON Schema v1. Confirmer le passage des tests Python, dont la comparaison du schéma avec sa source.
- [x] 1.3 Implémenter la représentation Rust et déclarer Serde et Serde JSON dans Cargo. Rejouer `cargo test --locked` et vérifier la lecture de la même fixture et le rejet d’une version incompatible.

## 2. Validation

- [x] 2.1 Documenter les champs, les unités, le versionnage et le rôle de chaque application dans `contracts/`. Exécuter les suites Python et Rust, leurs contrôles qualité et `openspec validate define-domain-models --strict`.
