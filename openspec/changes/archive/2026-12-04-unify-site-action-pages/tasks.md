# Tasks

## 1. Cadre et transitions

- [x] 1.1 Écrire les essais Rust des transitions page, site et source. Reproduire les cas d’un brouillon modifié, d’un échec d’enregistrement et d’une réponse backend arrivée après le départ de sa page.
- [x] 1.2 Ajouter la page active et la vue d’ensemble au cadre commun. Vérifier la navigation entre deux pages, le site sélectionné et l’accès à la vue d’ensemble hors connexion.
- [x] 1.3 Raccorder le traitement des brouillons au changement de page, de site et de source. Vérifier qu’un enregistrement réussi ouvre la destination, qu’un refus conserve les champs et que l’abandon est explicite.

## 2. Pages des actions

- [x] 2.1 Intégrer la création, la modification du site et l’édition du plan au panneau central. Vérifier l’aperçu guidé, le dessin direct, l’enregistrement et l’annulation sur un site isolé.
- [x] 2.2 Intégrer les racks, les allées et la vérification du plan. Vérifier le chargement, l’édition, l’aperçu et le rapport, y compris les réponses arrivant après un changement de page ou de site.
- [x] 2.3 Intégrer la supervision et la simulation à leurs pages en conservant la carte, le statut de la session et les commandes de relecture existantes. Vérifier leur ouverture et le retour à la vue d’ensemble.

## 3. Validation et version Windows

- [x] 3.1 Documenter le nouveau parcours et exécuter `cargo fmt --all -- --check`, `cargo test --locked`, `cargo clippy --locked --all-targets -- -D warnings`, `git diff --check` et `openspec validate unify-site-action-pages --strict`.
- [x] 3.2 Assembler la version Windows autonome et vérifier les huit actions dans la fenêtre réelle, à sa taille minimale et en grand format. Vérifier que le raccourci unique ouvre la version testée avec ses deux espaces existants.

## Vérification locale

- Les huit actions et le retour à la vue d’ensemble sont vérifiés dans la même fenêtre à deux tailles, dont la taille minimale. Des essais sur une copie ont couvert un refus d’enregistrement, un changement de page après enregistrement, l’aperçu guidé, le dessin d’une zone, les aperçus des racks et des allées, et le rapport de vérification.
- Le raccourci unique ouvre la version `dist/IntraCore-Interface` et affiche les trois sites habituels ou les huit sites de test selon le choix. L’archive Windows autonome répond à la vérification du backend extrait.
- Les 42 tests Rust, Rustfmt, Clippy, la validation stricte OpenSpec et le contrôle Git des espaces passent. Les 168 tests Python passent à la relance après un échec intermittent à la fermeture d’un WebSocket.

## Workflow follow-up

- Archiver après validation de l’utilisateur, puis créer le commit avec la spécification de référence mise à jour.
