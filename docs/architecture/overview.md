# Architecture initiale

## Backend Python

`backend/intracore/` héberge le service HTTP et accueillera les moteurs métier et de simulation. Le point d’entrée ASGI `intracore.main:app` définit aujourd’hui `GET /health`. Une réponse HTTP `200` et le JSON `{"status":"ok"}` indiquent que le processus local répond. Le service démarre sur l’adresse de boucle locale avec les arguments documentés dans le [README](../../README.md).

## Frontend Rust

`frontend/src/` héberge le démarrage, le rendu natif et les données propres à l’interface. La fenêtre initiale s’ouvre avec le backend arrêté. Le changement `implement-api-communication` précisera le client REST et WebSocket et gardera les entrées-sorties réseau hors du thread de rendu.

## Contrats et configuration

`contracts/schemas/` et `contracts/events/` recevront les schémas et événements versionnés des futurs échanges. Les règles métier s’exécuteront dans le backend. Le frontend interprétera les contrats pour afficher l’état.

`configuration/` réserve les données de référence des sites, des standards, des véhicules Jungheinrich et des produits. Les réglages de lancement actuels se limitent aux arguments du serveur HTTP. Le backend et l’application de bureau fonctionnent sur un poste de développement sans matériel industriel.
