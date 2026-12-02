# Tasks

## 1. Rapport géométrique

- [x] 1.1 Écrire les tests pytest du diagnostic. Couvrir les recouvrements, le filmage dans l’expédition, les contacts de bord, les composantes d’allées, les liaisons logistiques et le site vide.
- [x] 1.2 Implémenter les diagnostics typés et réutiliser les contrôles d’emprise. Vérifier la stabilité de l’ordre des diagnostics et des références.

## 2. Contrat et application Windows

- [x] 2.1 Écrire les tests REST et Rust avant l’implémentation. Vérifier l’isolation des sites, l’absence d’écriture et le rejet des réponses périmées lors d’un changement de site.
- [x] 2.2 Ajouter la lecture REST et la commande **Vérifier le plan** dans le bureau. Afficher les messages et les éléments concernés par chaque diagnostic.

## 3. Validation

- [x] 3.1 Documenter le rapport et exécuter `uv run --locked pytest`, Ruff, Mypy, `cargo test --locked`, Rustfmt, Clippy et `openspec validate implement-site-validation --strict`.
- [x] 3.2 Générer un assemblage autonome Windows et vérifier l’ouverture des rapports pour un site incomplet et un site configuré.
