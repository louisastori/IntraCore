# Proposal

## Why

Le graphe relie les voies aux jonctions. Les chariots doivent aussi pouvoir se positionner du côté d’une travée ou changer de voie à l’intérieur d’une allée.

## What Changes

- Déterminer le côté gauche ou droit par rapport au sens de déplacement.
- Générer une trajectoire candidate de changement de voie, tangentielle à l’allée aux deux extrémités.
- Vérifier les marges latérales et les limites de braquage configurées. Reporter le contrôle de l’emprise balayée et du trafic aux étapes suivantes.

## Capabilities

### New Capabilities

- `lane-changing` calcule le côté de voie et un changement latéral de référence.

### Modified Capabilities

## Impact

- Réutilise les deux voies du réseau et les paramètres cinématiques. Ajoute un module Python utilisé par le futur moteur de déplacement.
