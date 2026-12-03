## 1. Préparation et enregistrement

- [x] 1.1 Écrire les tests de l’aperçu en lecture seule, du plan type, du plan vierge, du réessai, de la persistance et des erreurs d’écriture.
- [x] 1.2 Calculer le plan type dans le backend et l’enregistrer en réutilisant les modèles et les validateurs du site, des racks et des allées.
- [x] 1.3 Remplacer l’identifiant manuel du formulaire bureau par la création guidée. Afficher l’aperçu et ouvrir le site créé.

## 2. Édition du plan

- [x] 2.1 Écrire les tests de projection, de suivi de sélection et de déplacement aux bords.
- [x] 2.2 Brancher le dessin, la sélection, le déplacement et le redimensionnement dans le canevas. Placer les champs de coordonnées dans les réglages avancés.
- [x] 2.3 Vérifier l’ajout, la modification et l’annulation des zones, y compris un refus du backend qui garde le brouillon ouvert.

## 3. Livraison

- [x] 3.1 Mettre à jour le mode d’emploi. Exécuter `pytest`, Ruff et Mypy pour le backend, `cargo test`, Rustfmt et Clippy pour le bureau, puis `openspec validate simplify-site-creation --strict`.
- [x] 3.2 Reconstruire le ZIP Windows autonome et vérifier la création, l’édition sans X ni Y et l’ouverture du site après redémarrage depuis le ZIP extrait.

## 4. Chevauchement des zones

- [x] 4.1 Ajouter des essais pour le dessin, le déplacement, le redimensionnement, les bords communs et la station de filmage.
- [x] 4.2 Refuser les chevauchements dans le canevas et à l’enregistrement.
- [x] 4.3 Exécuter les contrôles et vérifier le comportement dans le ZIP Windows autonome.
