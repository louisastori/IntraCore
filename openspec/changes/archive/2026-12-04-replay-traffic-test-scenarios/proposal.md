# Proposal

## Why

Les sites **Flotte simultanée** et **Arrêt avant collision** permettent déjà de piloter les chariots depuis la supervision. Dans **Simuler une commande**, leur sélecteur n’affiche que la démonstration embarquée, ce qui empêche de lancer les essais depuis la page où l’utilisateur les cherche.

## What Changes

- Afficher le scénario de trafic du site actif dans le menu **Scénario** de la page **Simuler une commande**. Le bouton **Lancer** ouvre le rejeu sous le menu, dans la même page et la même fenêtre.
- Montrer deux chariots 1B et deux chariots 5 avançant pendant les mêmes pas sur le site **Test · Flotte simultanée**. Sur **Test · Arrêt avant collision**, montrer le 1B en mouvement puis conserver à l’écran le dernier pas avec le trajet refusé et l’alerte rouge.
- Permettre de relancer les deux essais depuis la pose de départ, de mettre la lecture en pause et d’avancer d’un pas. Préparer les jeux d’essai de manière reproductible et les ouvrir depuis **Sites de test** du raccourci unique.
- Hors périmètre, la gestion du stock ou des commandes pendant ces deux essais, le réglage de la circulation et la connexion de MySQL à l’application. Les commandes et la démonstration existantes restent disponibles.

## Capabilities

### New Capabilities

Aucune.

### Modified Capabilities

- `fleet-supervision` couvre désormais le calcul d’un rejeu de trafic isolé avec les décisions de refus du moteur.
- `warehouse-digital-twin` couvre désormais la découverte et la lecture de ces essais dans le sélecteur de scénarios du bureau Windows.

## Impact

Le changement s’appuie sur le pilotage simulé et le sélecteur fournis par `desktop-site-simulations`, ainsi que sur les pages intégrées de `unify-site-action-pages`. Il touche le backend Python, le bureau Windows et les jeux d’essai locaux. Aucune nouvelle dépendance prévue ni décision produit ouverte.
