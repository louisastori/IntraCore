## Context

`quality.yml` lance les contrôles Python et Rust sur Windows x64 lors des pull requests et des pushes sur `main`. `scripts/build-windows.ps1` assemble le bureau et le backend embarqué en un ZIP. Une exécution de la CI a réussi lors de la publication du commit de `v0.1.0`.

## Goals / Non-Goals

- Tester et valider les spécifications du commit qui sera livré.
- Obtenir un ZIP testable depuis GitHub Actions avant de créer un tag.
- Publier automatiquement le ZIP vérifié et son empreinte pour les tags stables envoyés depuis `main`.
- L’hébergement d’un backend de production et le déploiement d’une base de données restent des parcours distincts.

## Decisions

- Rendre `quality.yml` réutilisable avec `workflow_call`. Les contrôles Python et Rust restent des résultats distincts. Un troisième job exécute `openspec validate --all --strict` avec OpenSpec 2.2.0, déjà utilisé dans le dépôt. Le workflow de livraison appelle ce même fichier au commit en cours. [Workflows réutilisables](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows)
- Ajouter un workflow qui accepte un lancement manuel et les pushes de tags `v*`. Pour publier, vérifier le format stable `vX.Y.Z` et la présence du commit dans l’historique de `main`. Le lancement manuel construit un artefact d’essai.
- Après les contrôles, appeler le script d’assemblage existant. Extraire le ZIP dans un répertoire temporaire, vérifier la présence du bureau et démarrer le backend embarqué en utilisant un emplacement de données isolé et un PATH limité aux outils système. Attendre la réponse du service local et sa configuration de démonstration. Calculer le SHA-256 du ZIP testé et transférer les deux fichiers via un artefact GitHub Actions.
- Donner la permission de modifier les releases au seul job de publication. Vérifier l’empreinte après téléchargement de l’artefact. Utiliser le tag existant et rendre la release publique dans le dépôt une fois les deux fichiers présents. Les relances reconnaissent une livraison déjà complète et signalent toute divergence avec ses fichiers. [Publication par GitHub CLI](https://cli.github.com/manual/gh_release_create)

## Risks / Trade-offs

- La vérification automatique du ZIP couvre les fichiers distribués et le backend embarqué. La vérification de l’affichage du bureau demande une session graphique Windows.
- Seuls les nouveaux tags envoyés sur un commit qui contient le workflow le déclenchent. Le tag `v0.1.0` désigne la première version déjà publiée dans Git.
