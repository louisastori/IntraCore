# Tasks

## 1. Emprises et jonctions

- [x] 1.1 Écrire les tests pytest du générateur avant son implémentation. Couvrir les deux orientations, l’inversion des extrémités, les deux voies, les jonctions par croisement et débouché, ainsi que l’absence de jonction en cas de contact par un coin.
- [x] 1.2 Implémenter les modèles et le calcul Python, puis vérifier les résultats et le refus des cotes invalides.

## 2. Contrat et cohérence des écritures

- [x] 2.1 Écrire les tests API avant les routes. Couvrir la prévisualisation, la sauvegarde, le retrait, l’isolation des sites et le refus des changements de plan, de bâtiment et de racks incompatibles avec une allée.
- [x] 2.2 Enregistrer les définitions d’allées par site. Réutiliser les contrôles géométriques avant les écritures et permettre de sauvegarder une station de filmage dans le plan.

## 3. Éditeur Windows

- [x] 3.1 Écrire les tests Rust du contrat et de l’état asynchrone du formulaire. Couvrir le changement de site pendant une requête et l’invalidation d’un aperçu après édition.
- [x] 3.2 Ajouter l’éditeur et la prévisualisation des allées. Afficher les axes, les allées, les travées et les zones logistiques selon le plan, ainsi que la croix de filmage.

## 4. Validation

- [x] 4.1 Documenter le nouveau contrat et vérifier la compatibilité des plans existants. Exécuter `uv run --locked pytest`, Ruff, Mypy, `cargo test --locked`, Rustfmt, Clippy et `openspec validate implement-aisle-generation --strict`.
- [x] 4.2 Générer un assemblage autonome Windows et vérifier l’enregistrement et la réouverture d’un plan de test avec réception, deux axes principaux, une allée interne, des racks, expédition et filmage. Mettre à jour l’archive de développement après validation.
