# desktop-launch Specification

## Purpose

Permettre de démarrer et de vérifier l’application de bureau IntraCore dans une session Windows interactive.

## Requirements

### Requirement: Independent desktop launch
L’application SHALL ouvrir une fenêtre Windows native intitulée `IntraCore` indépendamment de la disponibilité du backend.

#### Scenario: Backend arrêté
- **GIVEN** le frontend est compilé, le backend est arrêté et une session graphique Windows est active
- **WHEN** le développeur exécute la commande de lancement documentée
- **THEN** une fenêtre native intitulée `IntraCore` s’affiche et répond aux interactions de la fenêtre sans attendre de connexion réseau.

### Requirement: Clean desktop exit
L’application SHALL fermer sa fenêtre et terminer son processus avec un code de sortie nul après une fermeture normale.

#### Scenario: Fermeture de la fenêtre
- **GIVEN** la fenêtre IntraCore est ouverte
- **WHEN** l’utilisateur ferme la fenêtre avec le contrôle Windows prévu
- **THEN** la fenêtre disparaît et le processus se termine avec le code `0`.
