# Design

## Context

La [proposition](proposal.md) décrit le premier changement d’un projet en cours de création. La cible de validation est un poste Windows avec PowerShell et une session graphique interactive. Les exigences sont définies dans [la santé du backend](specs/backend-health/spec.md), [le lancement du bureau](specs/desktop-launch/spec.md) et [l’environnement de développement](specs/developer-bootstrap/spec.md).

## Goals / Non-Goals

### Objectifs

- Tester et lancer les deux applications avec leurs propres outils et cycles de démarrage.
- Donner au backend la responsabilité des futures règles métier et au frontend la responsabilité de l’état d’interface et du rendu.
- Fixer une procédure Windows reproductible à partir de la racine du projet et des manifestes de chaque application.

### Limites de conception

- Le seul contrat fonctionnel de ce changement est la réponse de santé HTTP. La connexion du frontend, les contrats métier et le WebSocket relèvent de `implement-api-communication`.
- La fenêtre initiale sert à vérifier le démarrage et la fermeture. La structure graphique principale relève de `create-desktop-ui-shell`.
- L’automatisation de l’intégration continue relève de `setup-testing-infrastructure`.

## Decisions

### Monorepo et frontières

```text
IntraCore/
├── backend/
│   ├── intracore/
│   ├── tests/
│   ├── pyproject.toml
│   └── uv.lock
├── frontend/
│   ├── src/
│   ├── assets/
│   ├── tests/
│   ├── Cargo.toml
│   ├── Cargo.lock
│   └── rust-toolchain.toml
├── contracts/
│   ├── schemas/
│   └── events/
├── configuration/
│   ├── sites/
│   ├── standards/
│   ├── vehicles/jungheinrich/
│   └── products/
├── openspec/
│   ├── config.yaml
│   ├── specs/
│   └── changes/
├── docs/
│   ├── architecture/
│   ├── design/
│   └── adr/
├── scripts/
├── .github/workflows/
├── AGENTS.md
├── README.md
├── ROADMAP.md
└── .gitignore
```

Un seul dépôt permet de relire les spécifications et, à terme, de mettre à jour les deux applications et leurs contrats dans un même changement. Les manifestes et verrouillages séparés permettent de compiler ou tester une application seule. Les répertoires réservés seront matérialisés dans Git par un fichier de suivi quand ils sont vides. Les futurs schémas et événements versionnés seront publiés dans `contracts/`. Les données métier configurables seront placées dans `configuration/`.

### Processus backend

- Python 3.12 est la version de référence proposée. `pyproject.toml` déclare les dépendances et la compatibilité Python. uv installe l’environnement à partir de `uv.lock` et utilise la version de référence déclarée dans `backend/.python-version`. [Documentation du verrouillage uv](https://docs.astral.sh/uv/concepts/projects/sync/)
- `intracore.main:app` est le point d’entrée ASGI. FastAPI définit l’adaptateur HTTP, Pydantic décrit le modèle de réponse et Uvicorn gère le serveur. Le test d’API utilise le client de test FastAPI avec pytest et HTTPX2, pris en charge par la version installée de Starlette. Ruff assure le formatage et l’analyse, et Mypy vérifie les annotations en mode strict. [Documentation du client de test Starlette](https://starlette.dev/testclient/)
- `GET /health` renvoie HTTP `200` et le JSON `{"status":"ok"}`. Il mesure la capacité du processus à répondre. La route renvoie une valeur fixe sans charger les données métier. Le lancement documenté passe explicitement `--host 127.0.0.1 --port 8000` à Uvicorn. Le port peut être ajusté dans ces arguments en cas de conflit local.

### Processus frontend

- Une version stable précise de Rust, validée avec egui/eframe, sera fixée dans `frontend/rust-toolchain.toml`, avec Rustfmt et Clippy. `Cargo.lock` fige les dépendances. Cibler MSVC sous Windows implique une chaîne C++ et un SDK Windows. [Prérequis MSVC de rustup](https://rust-lang.github.io/rustup/installation/windows-msvc.html)
- Le binaire lance la fenêtre `IntraCore` via le point d’entrée natif d’eframe. L’initialisation de l’état de l’application est distincte du code de rendu, afin de pouvoir la tester avec `cargo test` dans un terminal. L’ouverture et la fermeture de la fenêtre se vérifient en session graphique. [API de lancement natif d’eframe](https://docs.rs/eframe/latest/eframe/fn.run_native.html)
- Tokio, Serde et Reqwest sont des choix proposés pour les futurs échanges. Leur ajout comme dépendances directes sera évalué lors de la conception du transport. Le socle lance la fenêtre immédiatement, y compris lorsque le backend est arrêté.

## Risks / Trade-offs

- Le lancement natif dépend de l’environnement graphique Windows. Les tests Rust s’exécutent sans fenêtre et le démarrage réel fait l’objet d’une vérification interactive distincte.
- Les mises à jour des dépendances peuvent modifier les prérequis de compilation. Les fichiers de verrouillage, la version Rust fixée et les commandes en mode verrouillé permettent de reproduire et de vérifier les versions retenues.

## Open Questions

- Versions exactes des dépendances et de la chaîne Rust à retenir après la première résolution et les vérifications sous Windows.
