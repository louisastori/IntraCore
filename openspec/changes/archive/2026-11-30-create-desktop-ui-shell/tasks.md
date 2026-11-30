# Tasks — create-desktop-ui-shell

## 1. Bureau

- [x] 1.1 Écrire les tests de sélection et de changement de source avant l’état d’interface. Exécuter `cargo test --locked` et constater l’absence du module.
- [x] 1.2 Implémenter l’état d’interface, le démarrage en démonstration, le plan et les sélecteurs. Exécuter les tests de navigation et ouvrir la fenêtre hors connexion.
- [x] 1.3 Relier la source backend au client asynchrone depuis un thread séparé. Vérifier la réception et l’affichage d’un état vide, ainsi que le retour à la démonstration.

## 2. Exécutable Windows

- [x] 2.1 Documenter la vue, compiler avec `cargo build --locked` et remplacer la copie de développement `IntraCore.exe`. Vérifier l’ouverture et la fermeture de cette copie, les contrôles qualité Rust et `openspec validate create-desktop-ui-shell --strict`.
