# Design

## Context

Le contrat JSON v1 et les types Python et Rust existent. Le transport permet de les relier pendant l’exécution locale. [Spécification du transport](specs/warehouse-state-transport/spec.md)

## Goals / Non-Goals

Les deux voies lisent la même source d’état en mémoire. Le changement expose un transport de lecture et réserve la publication des nouveaux états aux moteurs internes du backend.

## Decisions

- `create_app` construit un stockage par instance FastAPI, avec un instantané initial optionnel. Les routes sont montées sous `/api/v1` et `GET /health` conserve son contrat.
- Le stockage conserve le dernier instantané et une révision croissante. Une condition asynchrone réveille les abonnés lors de la publication. Un client lent peut lire l’instantané le plus récent lorsque plusieurs publications ont eu lieu.
- Chaque abonnement attend à la fois le prochain état et la prochaine trame du client pour terminer rapidement lors d’une déconnexion. Le protocole applicatif WebSocket envoie des messages texte JSON du serveur vers le client. Le support de WebSocket dans Uvicorn utilise la dépendance `websockets`.
- Le frontend représente l’adresse serveur par un `SocketAddr`. Reqwest effectue la lecture REST et Tokio avec tokio-tungstenite gère le WebSocket local. Les tests utilisent des ports éphémères et vérifient le contrat sur des connexions réelles locales. [Connexion tokio-tungstenite](https://docs.rs/tokio-tungstenite/0.30.0/tokio_tungstenite/fn.connect_async.html)

## Risks / Trade-offs

- Conserver le dernier état donne la priorité à l’état courant pour le rendu. Le futur historique des événements aura un contrat et une persistance dédiés si la simulation les exige.
- Le stockage est propre à un processus et destiné au démarrage avec un seul processus backend. La diffusion entre processus relève d’une évolution ultérieure.
