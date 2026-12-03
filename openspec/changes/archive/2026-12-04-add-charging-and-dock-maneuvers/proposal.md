# Proposal

## Why

Le plan doit montrer la zone où les chariots se rechargent et les repères qui guident les dépôts de palettes en marche arrière. Le moteur sait déjà calculer des arcs, mais le pilotage des essais utilise des trajets droits et le rejeu de commande dessine des segments sans décrire le changement de cap entre eux.

## What Changes

- Ajouter une **Zone de recharge** modifiable à la souris dans le plan, avec des places visibles. Dans la supervision simulée, **Fin de journée** affecte les chariots aux places libres et affiche leur retour et leur état de charge simulé. Les chariots en attente restent visibles lorsqu’aucune place compatible n’est libre.
- Ajouter des emplacements de palette marqués au sol dans les quais, avec deux lignes de guidage et une flèche de marche arrière. L’éditeur permet de placer ces emplacements et de choisir leur orientation. Le rejeu d’une commande montre le dépôt à l’expédition sur un emplacement aménagé.
- Afficher la destination et le trajet prévu des chariots pendant la supervision et les rejeux concernés. Les changements de cap se déroulent sur plusieurs instants suivant la géométrie du chariot. Le moteur vérifie l’emprise pendant toute la manœuvre et affiche le motif si le mouvement est refusé.
- Utiliser un plan de démonstration modifiable pour montrer les trois comportements. L’utilisateur choisit les emplacements et les dimensions de ses propres sites. Le bouton **Fin de journée** déclenche une fin de service simulée à la demande.

## Capabilities

### New Capabilities

Aucune.

### Modified Capabilities

- `warehouse-layout` couvre l’édition de la recharge et des marquages de quais.
- `fleet-supervision` couvre les destinations, les virages progressifs contrôlés et le retour aux places de recharge.
- `warehouse-digital-twin` couvre le rejeu des changements de cap et du dépôt en marche arrière.

## Impact

Le changement réutilise la géométrie de manœuvre des chariots, le graphe d’allées, la supervision et le rejeu de commande. Les cas de trafic de `replay-traffic-test-scenarios` pourront utiliser les mêmes règles et le même rendu lors de leur intégration. Le cycle de charge électrique détaillé, les horaires automatiques, MySQL et le matériel réel sont hors périmètre. Aucun changement de cotes réelles ni nouvelle dépendance n’est requis pour la démonstration.
