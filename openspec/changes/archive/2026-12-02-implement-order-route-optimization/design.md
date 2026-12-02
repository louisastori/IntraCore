## Context

Préparer une séquence de prélèvement compatible avec le serpent et le placement de la commande.

## Goals / Non-Goals

Calculer un itinéraire local vers les quantités disponibles au N0 et un chargement stable dans cet ordre. Le trajet est une proposition et ne modifie aucun stock.

## Decisions

- POST /api/v1/sites/{site_id}/orders/{order_id}/plan reçoit serpentine, pallet, start et finish facultatif en mètres.
- Ajouter au graphe les points projetés sur les voies, dont les points de prise côté rack. Choisir à chaque étape la prochaine travée utile de plus faible distance admissible avec la politique 1B. Signaler les références non accessibles ou manquantes et l’arrivée éventuelle inaccessible.
- Le placement stable suit la séquence des prélèvements. Les commandes de plus de 256 unités restantes doivent être réparties entre plusieurs palettes avant le calcul.

## Risks / Trade-offs

Les données et les opérations restent locales.
