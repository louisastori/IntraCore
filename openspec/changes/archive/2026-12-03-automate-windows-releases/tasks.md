## 1. Intégration continue

- [x] 1.1 Vérifier les déclencheurs actuels, rendre le workflow de qualité réutilisable et ajouter le contrôle OpenSpec avec une version verrouillée.
- [x] 1.2 Vérifier que les résultats Python, Rust et OpenSpec sont distincts et que le commit compilé correspond à celui testé.

## 2. Livraison Windows

- [x] 2.1 Écrire les essais du contrôle de l’archive, dont un ZIP valide et un backend indisponible ou dépourvu de son exemple.
- [x] 2.2 Brancher l’assemblage PowerShell, le contrôle du ZIP extrait, le SHA-256 et l’artefact téléchargeable.
- [x] 2.3 Vérifier l’éligibilité du tag et publier le ZIP et son empreinte dans une release GitHub. Vérifier les comportements de relance et de divergence d’artefacts.

## 3. Validation et utilisation

- [x] 3.1 Documenter le lancement d’un assemblage d’essai, la livraison par tag et la vérification du fichier téléchargé.
- [x] 3.2 Exécuter actionlint, les essais du ZIP et `openspec validate automate-windows-releases --strict`. Après envoi du workflow, vérifier le lancement manuel sur GitHub Actions et le contenu de son artefact.

## Vérification locale

- `actionlint`, OpenSpec 2.2.0 en mode strict, Ruff et Mypy passent.
- L’assemblage PowerShell, l’extraction du ZIP Windows, le démarrage du backend avec la démonstration et la comparaison de l’empreinte SHA-256 passent. Les neuf tests de l’archive et des scénarios de publication passent. Les écritures GitHub Releases sont simulées dans ces tests.

## Vérification GitHub Actions

- Les trois contrôles de qualité passent sur le commit `e33bf2c`. [Exécution sur main](https://github.com/louisastori/IntraCore/actions/runs/47037947078)
- Le lancement manuel a produit l’artefact `IntraCore-Windows-x64-1` avec le ZIP et son empreinte, et le job de publication a été ignoré comme prévu. Le SHA-256 du ZIP téléchargé correspond au fichier fourni, et le backend extrait répond avec la démonstration. [Exécution manuelle](https://github.com/louisastori/IntraCore/actions/runs/47037972387)
