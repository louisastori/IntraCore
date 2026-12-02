# Proposal

## Why

Les moteurs de mouvement et de navigation ont besoin d’un temps de simulation commun. Le backend doit pouvoir rejouer les mêmes commandes avec le même pas.

## What Changes

- Ajouter une horloge en pas entiers et un moteur qui calcule le prochain état de flotte.
- Exposer une session locale en mémoire qui peut être ouverte, consultée, avancée et fermée pour un site.
- Refuser un pas périmé ou une commande invalide avant de modifier la session. Laisser les plans et les poses enregistrées intacts.
- Reporter l’exécution automatique, les contrôles de trafic et la supervision interactive à leurs changements prévus.

## Capabilities

### New Capabilities

- `simulation-clock` pilote une session simulée par pas déterministes.

### Modified Capabilities

## Impact

- Réutilise les poses v1, les paramètres cinématiques et le catalogue des sites. Ajoute des routes de simulation séparées et sans écriture sur les fichiers.
