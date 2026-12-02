## Context

Utiliser la pose validée du 1B arrêté pour effectuer un prélèvement depuis le bon côté de l’allée.

## Goals / Non-Goals

Ajouter une opération de prélèvement rattachée à une session sous contrôle de trafic. Elle calcule le point de prise à partir du rack et de la palette et valide la voie et le côté. Les collisions du bras pendant toute sa trajectoire restent hors périmètre.

## Decisions

- POST /api/v1/sites/{site_id}/orders/{order_id}/coordinated-picks reçoit pick_id, vehicle_id, bay_id, session_id, expected_tick, side, model et destination véhicule.
- Récupérer la dernière pose de supervision et vérifier que le véhicule est immobile. À partir du plan d’allées, prendre la voie interne du côté de la travée. Transformer le centre du dessus de la palette N0 du monde vers le repère du véhicule.
- Vérifier les préconditions et enregistrer dans la même boucle serveur que les pas de simulation. Le résultat d’une demande déjà effectuée reste disponible par le journal.

## Risks / Trade-offs

Les données et les opérations restent locales.
