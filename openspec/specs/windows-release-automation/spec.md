# windows-release-automation Specification

## Purpose

Livrer une archive Windows autonome, vérifiée et identifiable pour chaque version stable d’IntraCore.

## Requirements

### Requirement: Build and verify the Windows release bundle
GitHub Actions SHALL construire le ZIP Windows x64 après réussite des contrôles. Il SHALL vérifier la présence de l’exécutable et le démarrage du backend depuis l’archive extraite, puis produire le ZIP et son SHA-256. Un lancement manuel SHALL fournir ces fichiers comme artefact GitHub Actions.

#### Scenario: Construire un ZIP d’essai
- **GIVEN** le workflow est lancé manuellement et les contrôles réussissent
- **WHEN** le backend extrait répond sur la boucle locale avec la configuration de démonstration
- **THEN** un ZIP et son SHA-256 sont téléchargeables depuis l’exécution GitHub Actions.

#### Scenario: Le backend embarqué est indisponible
- **GIVEN** le ZIP a été construit et le backend extrait ne répond pas
- **WHEN** la vérification s’exécute
- **THEN** elle signale l’échec et aucune release n’est publiée.

### Requirement: Publish only eligible version tags
GitHub Actions SHALL publier les deux fichiers sur GitHub Releases pour un nouveau tag `vX.Y.Z` rattaché à un commit de `main` qui a réussi ses contrôles. La relance d’une version déjà livrée SHALL conserver les fichiers publiés et signaler toute divergence.

#### Scenario: Publier une version stable
- **GIVEN** un tag stable a été envoyé et les contrôles et la vérification du ZIP réussissent
- **WHEN** le job de publication s’exécute
- **THEN** la release comporte le même ZIP et le même SHA-256 que ceux validés par le job d’assemblage.

#### Scenario: Un tag porte un autre format
- **GIVEN** le tag ne correspond pas à `vX.Y.Z`
- **WHEN** le workflow examine la livraison
- **THEN** le job de publication n’est pas déclenché.
