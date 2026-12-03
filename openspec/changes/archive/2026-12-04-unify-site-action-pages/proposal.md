# Proposal

## Why

Plusieurs actions de la colonne **Sites** ouvrent des panneaux flottants au-dessus du plan. Leur position et leur fermeture varient selon l’action, ce qui gêne le passage de la configuration du site à sa vérification et à sa simulation.

## What Changes

- Afficher une seule page active dans la zone centrale de la fenêtre IntraCore. Conserver la colonne **Sites**, l’indicateur de connexion et la sélection de la source accessibles.
- Ouvrir les pages **Créer un site**, **Modifier le site**, **Modifier le plan**, **Configurer les racks**, **Configurer les allées**, **Vérifier le plan**, **Superviser la simulation** et **Simuler une commande** depuis les huit actions actuelles.
- Ajouter une entrée **Vue d’ensemble** pour retrouver le plan et la flotte du site sélectionné. Signaler l’action active dans la colonne de navigation.
- Demander dans la page quoi faire des modifications en cours avant de changer de page ou de site. Un échec d’enregistrement laisse le brouillon ouvert.

## Capabilities

### New Capabilities

Aucune nouvelle capacité indépendante.

### Modified Capabilities

- `desktop-workspace` définit la navigation des actions du site dans une fenêtre unique et la protection des brouillons pendant les transitions.

## Impact

Le changement porte sur l’interface Rust et son assemblage Windows. Il réutilise la création guidée, les éditeurs, la vérification, la supervision et la relecture déjà disponibles. Le catalogue des chariots et l’évolution des commandes et du pilotage du trafic relèvent de leurs propres parcours. `desktop-site-simulations` utilisera les pages centrales pour accueillir ses nouveaux contrôles lorsqu’il sera implémenté.
