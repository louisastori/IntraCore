# robotic-picking Specification

## Purpose
Simuler le prélèvement d’une unité au N0 d’une commande magasin et garder le stock cohérent.

## Requirements

### Requirement: Deduct exactly one eligible picking unit
Un prélèvement SHALL retirer exactement une unité du N0 si le SKU figure dans la commande, si le chariot 1B appartient au site, et si les cibles et la charge sont admissibles. L’enregistrement et le décompte SHALL rester atomiques.

#### Scenario: Fin d’une palette et reprise d’appel
- **GIVEN** une palette contenant la dernière unité et une demande accessible
- **WHEN** la demande est exécutée puis répétée après redémarrage
- **THEN** une seule unité est servie, le N0 est libre et le même résultat est retourné.

### Requirement: Preserve the stock on failed picks
Un prélèvement SHALL être refusé avec les quantités d’origine si la ligne est dépassée, si le N0 est vide ou si la prise ou le dépôt n’est pas accessible.

#### Scenario: Point de dépôt inaccessible
- **GIVEN** une unité disponible et un endroit de dépôt hors portée
- **WHEN** le prélèvement est demandé
- **THEN** la quantité disponible reste identique et aucune unité ne rejoint la commande.
