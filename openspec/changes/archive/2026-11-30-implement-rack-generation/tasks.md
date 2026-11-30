# Tasks

## 1. Calcul des emplacements

- [x] 1.1 Écrire les tests pytest du générateur avant son implémentation. Vérifier les coordonnées dans les deux orientations, les identifiants, les niveaux, les limites géométriques, les recouvrements et le nombre maximal d’emplacements.
- [x] 1.2 Implémenter les paramètres typés et le générateur déterministe en Python, puis vérifier que les tests passent.

## 2. Contrat et stockage

- [x] 2.1 Écrire les tests API avant les routes. Couvrir la prévisualisation sans écriture, la persistance, le retrait, l’isolation des sites et le refus des modifications incompatibles de plan ou de bâtiment.
- [x] 2.2 Relier le générateur aux routes et au stockage atomique par site. Vérifier les configurations enregistrées avant d’écrire un nouveau plan ou de nouvelles dimensions.

## 3. Application Windows

- [x] 3.1 Écrire les tests du contrat Rust et du changement de site avant de connecter le client. Vérifier que les résultats tardifs et les prévisualisations périmées ne modifient pas le site affiché.
- [x] 3.2 Ajouter le formulaire des racks et afficher les empreintes calculées sur le plan. Vérifier que l’utilisateur peut reprendre ses saisies après un refus et retrouver l’implantation après un redémarrage.

## 4. Validation

- [x] 4.1 Documenter le contrat et les limites de l’éditeur. Exécuter `uv run --locked pytest`, Ruff, Mypy, `cargo test --locked`, Rustfmt, Clippy et `openspec validate implement-rack-generation --strict`.
- [x] 4.2 Générer un assemblage autonome Windows, vérifier la prévisualisation et la réouverture d’une implantation dans une copie de validation, puis mettre à jour l’archive de développement.
