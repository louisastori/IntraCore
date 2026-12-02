# Tasks

## 1. Profils et sources constructeur

- [x] 1.1 Écrire les tests pytest du catalogue. Couvrir les identifiants uniques, les alias historiques, les mesures en unités SI, les champs facultatifs et les échecs de validation des extensions.
- [x] 1.2 Ajouter les modèles et les deux profils provisoires. Relire les colonnes, les unités et les notes de configuration dans les fiches constructeur avant d’enregistrer chaque valeur.
- [x] 1.3 Implémenter les lectures REST et les tests d’intégration de la liste, des détails et des erreurs de chargement.

## 2. Application Windows

- [x] 2.1 Écrire les tests Rust de lecture d’une fiche et de gestion d’une fiche indisponible. Connecter le catalogue et afficher la provenance et le statut des profils.
- [x] 2.2 Inclure le catalogue de référence dans le paquet autonome. Vérifier la consultation d’ECE 225 et d’ETV 216 dans une copie extraite du ZIP.

## 3. Validation

- [x] 3.1 Documenter le fichier d’extension, les champs facultatifs et le contrat du catalogue. Exécuter `uv run --locked pytest`, Ruff, Mypy, `cargo test --locked`, Rustfmt, Clippy et `openspec validate implement-vehicle-catalog --strict`.
