# IntraCore — Feuille de route

**35/36 changements terminés.** Le suivi est manuel. Cochez chaque changement après sa validation et son archivage. [Dernier changement archivé](openspec/changes/archive/2026-12-02-implement-order-route-optimization/tasks.md)

## Phase 01 — Fondations techniques (5/5)

- [x] Initialisation de l’architecture Python et Rust — `initialize-project`
- [x] Infrastructure de tests et qualité du code — `setup-testing-infrastructure`
- [x] Modèles de données communs — `define-domain-models`
- [x] API REST et WebSocket — `implement-api-communication`
- [x] Structure graphique principale — `create-desktop-ui-shell`

## Phase 02 — Configuration multisite (5/5)

- [x] Création et gestion des sites — `implement-site-management`
- [x] Éditeur graphique d’entrepôt — `implement-warehouse-editor`
- [x] Génération paramétrique des racks — `implement-rack-generation`
- [x] Génération des allées et intersections — `implement-aisle-generation`
- [x] Validation géométrique des sites — `implement-site-validation`

## Phase 03 — Navigation et simulation (8/8)

- [x] Catalogue des chariots Jungheinrich — `implement-vehicle-catalog`
- [x] Cinématique des véhicules — `implement-vehicle-kinematics`
- [x] Graphe de navigation — `implement-navigation-graph`
- [x] Navigation en serpent des 1B — `implement-serpentine-navigation`
- [x] Navigation bidirectionnelle des 5 — `implement-bidirectional-navigation`
- [x] Changement de voie et positionnement latéral — `implement-lane-changing`
- [x] Calcul des enveloppes de manœuvre — `implement-swept-envelope`
- [x] Horloge et moteur de simulation — `implement-simulation-clock`

## Phase 04 — Gestion du trafic (5/5)

- [x] Détection des collisions simulées — `implement-collision-detection`
- [x] Réservation dynamique des espaces — `implement-traffic-reservations`
- [x] Priorité des chariots 5 — `implement-forklift-priority`
- [x] Gestion des blocages — `implement-deadlock-management`
- [x] Supervision graphique de la flotte — `implement-fleet-supervision`

## Phase 05 — Stockage et commandes (5/5)

- [x] Catalogue des articles — `implement-product-catalog`
- [x] Gestion des palettes monoproduit — `implement-pallet-inventory`
- [x] Stockage et déstockage — `implement-rack-storage`
- [x] Réapprovisionnement du niveau N0 — `implement-replenishment`
- [x] Gestion des commandes magasins — `implement-store-orders`

## Phase 06 — Robotique embarquée (4/4)

- [x] Modèle 3D du bras robotisé — `implement-robotic-arm-model`
- [x] Cinématique directe et inverse — `implement-arm-kinematics`
- [x] Prélèvement individuel des articles — `implement-robotic-picking`
- [x] Coordination du bras et du chariot 1B — `implement-mobile-arm-coordination`

## Phase 07 — Palettisation intelligente (3/3)

- [x] Placement tridimensionnel des articles — `implement-3d-pallet-packing`
- [x] Évaluation de la stabilité des charges — `implement-pallet-stability`
- [x] Optimisation du parcours et du chargement — `implement-order-route-optimization`

## Phase 08 — Intégration globale (0/1)

- [ ] Simulation complète et statistiques — `implement-warehouse-digital-twin`

## Premier MVP

- Ouvrir au premier lancement un entrepôt fictif de démonstration et enregistrer les modifications directement dans ce site.
- Créer un entrepôt de dimensions personnalisées et générer ses racks et ses allées.
- Ajouter des chariots Jungheinrich, simuler leurs déplacements et afficher leur position et leur orientation en temps réel.
- Appliquer la navigation en serpent aux 1B et autoriser la circulation bidirectionnelle des 5.
- Permettre les changements de voie et les croisements lorsque le dégagement est suffisant.
- Appliquer la priorité des chariots 5 sous réserve des contrôles de collision.
- Détecter les collisions et les blocages simulés.

Le bras robotisé fonctionnel et la palettisation intelligente sont prévus après ce MVP.

## Livraison Windows

La version livrée doit démarrer depuis un exécutable IntraCore sur un PC Windows x64 sans installation préalable de Python, uv ou Rust. Le package inclut le runtime Python et les dépendances du backend. L’assemblage de développement est disponible localement et la recette finale se fait sur un second poste. [Assemblage Windows autonome](openspec/changes/archive/2026-11-30-package-windows-desktop/tasks.md)
