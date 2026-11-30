# Tasks — implement-site-management

## 1. Catalogue local

- [x] 1.1 Écrire des tests d’édition directe, de redémarrage, de doublon, de dimension invalide et d’erreur d’écriture. Ajouter un test Rust qui constate la mise à jour attendue de la démonstration. Vérifier l’échec initial des deux suites.
- [x] 1.2 Implémenter le fichier local et les routes de gestion. Vérifier avec pytest que les écritures se reflètent dans l’instantané, persistent au redémarrage et rejettent les erreurs sans modifier l’état précédent.
- [x] 1.3 Relier le formulaire du bureau aux routes avec le client asynchrone. Vérifier la sélection, l’affichage de la démonstration sauvegardée et la remontée des erreurs.

## 2. Validation

- [x] 2.1 Vérifier le lancement et l’enregistrement local sur une instance Uvicorn de test. Documenter le fichier de configuration, exécuter les contrôles Python, Rust et OpenSpec, puis actualiser `IntraCore.exe`.
