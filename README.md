# IntraCore

IntraCore simule des entrepôts multisites, les déplacements des chariots et la préparation des commandes magasins. Il réunit un backend Python et une application de bureau native en Rust.

## Lancer IntraCore

Sur Windows x64, extraire `IntraCore-Windows-x64.zip` et ouvrir **IntraCore.exe** à la racine du dossier extrait. Le backend embarqué démarre avec la fenêtre. Une fois **Backend connecté** affiché, choisir **Simuler une commande** dans le panneau **Sites**.

Le scénario fictif déroule la réception, le stockage, le réapprovisionnement N0, le prélèvement, le filmage et l’expédition. Dans **Simuler une commande**, le sélecteur permet de rejouer soit une commande enregistrée du site sélectionné (source **Données du backend**), soit la **Démonstration embarquée**. **Rejouer**, **Pause** et **Étape suivante** permettent d’inspecter le plan, l’occupation, le bras simulé et les mesures. Les réglages du site de démonstration ouvert dans l’éditeur s’enregistrent dans ce même site.

Le catalogue des articles, l’inventaire et les commandes des sites se configurent via l’API documentée. La simulation de commande utilise des événements séquentiels et des trajets sur le graphe. La supervision de la flotte couvre les vérifications d’emprise et de réservations à chaque pas. Les cotes du plan et du bras de démonstration sont fictives. [Contrats de données et de transport](contracts/README.md)

## Arborescence

| Répertoire | Rôle |
| --- | --- |
| `backend/` | Service Python, moteurs métier et simulation |
| `frontend/` | Application de bureau Rust, état d’interface et rendu |
| `contracts/` | Emplacements des schémas et événements de communication |
| `configuration/` | Emplacements des données métier configurables |
| `docs/` | Architecture, conception et décisions techniques |
| `openspec/` | Spécifications et changements en cours |
| `scripts/` et `.github/workflows/` | Emplacements de l’automatisation |

## Développement sous Windows

Utiliser PowerShell depuis le dossier du projet. Les deux applications ont chacune leur environnement, leur fichier de verrouillage et leurs commandes de développement.

### Backend Python

Installer uv, puis ouvrir un nouveau terminal pour actualiser le `PATH`. La version d’uv utilisée pour la validation est 0.13.10. [Installation d’uv](https://docs.astral.sh/uv/getting-started/installation/)

```powershell
winget install --exact --id astral-sh.uv
```

Depuis `backend/`, installer Python 3.12 et synchroniser l’environnement à partir de `uv.lock`.

```powershell
uv python install 3.12
uv sync --locked
```

FastAPI fournit l’API HTTP, Pydantic valide le modèle de réponse et Uvicorn exécute le service ASGI. uv_build installe le package `intracore`. pytest et HTTPX2, utilisé par le client de test de Starlette via FastAPI, couvrent le contrat HTTP. Ruff vérifie le style et Mypy vérifie le typage. [Client de test Starlette](https://starlette.dev/testclient/)

Lancer le backend depuis `backend/`.

```powershell
uv run --locked uvicorn intracore.main:app --host 127.0.0.1 --port 8000
```

Dans un second terminal, vérifier que le service renvoie HTTP `200` et `{"status":"ok"}`. Arrêter le serveur avec `Ctrl+C` dans son terminal.

```powershell
Invoke-WebRequest -UseBasicParsing http://127.0.0.1:8000/health
```

Depuis `backend/`, exécuter les tests et les vérifications.

```powershell
uv run --locked pytest
uv run --locked ruff format --check .
uv run --locked ruff check .
uv run --locked mypy --strict intracore tests
```

Pour appliquer le formatage, utiliser `uv run --locked ruff format .`.

### Frontend Rust

Installer rustup avec la cible hôte Windows MSVC, ainsi que les outils C++ MSVC et le SDK Windows. La charge de travail Visual Studio « Développement Desktop en C++ » installe ces composants. Depuis `frontend/`, rustup utilise Rust 1.100.0, Rustfmt et Clippy d’après `rust-toolchain.toml`. [Prérequis Windows MSVC](https://rust-lang.github.io/rustup/installation/windows-msvc.html)

Compiler l’application et ses dépendances à partir de `Cargo.lock`.

```powershell
cargo build --locked
```

Pour placer l’exécutable de développement à la racine du dépôt, utiliser cette commande depuis `frontend/` après la compilation. Ensuite, ouvrir `IntraCore.exe` depuis l’Explorateur Windows.

```powershell
Copy-Item -LiteralPath 'target/debug/intracore-desktop.exe' -Destination '../IntraCore.exe'
```

eframe ouvre la fenêtre native, fournit egui pour le rendu de l’interface et utilise le moteur Glow. La fonctionnalité AccessKit expose l’interface aux outils d’accessibilité du système.

Dans une session graphique Windows, lancer l’application depuis `frontend/` avec le backend arrêté. Vérifier que la fenêtre « IntraCore » affiche le plan de démonstration, puis la fermer et vérifier que `$LASTEXITCODE` vaut `0`.

```powershell
cargo run --locked
```

Depuis `frontend/`, exécuter les tests et les vérifications.

```powershell
cargo test --locked
cargo fmt --all -- --check
cargo clippy --locked --all-targets -- -D warnings
```

Pour appliquer le formatage, utiliser `cargo fmt --all`.

### Distribution Windows autonome

Extraire `IntraCore-Windows-x64.zip` dans un nouveau dossier et ouvrir son `IntraCore.exe`. Le dossier `backend/` situé à côté fournit le runtime et les dépendances du serveur. L’application le démarre automatiquement et le termine lorsque la fenêtre se ferme.

Depuis un poste de développement Windows x64 avec les prérequis Python et Rust ci-dessus, construire le dossier et son archive ZIP depuis la racine du dépôt. La sortie par défaut est dans `dist/`. Pour créer une autre copie, indiquer un nouveau chemin avec `-OutputDirectory`. [Construction du backend avec PyInstaller](https://www.pyinstaller.org/en/stable/usage.html)

```powershell
./scripts/build-windows.ps1
```

## Contrôles GitHub Actions

Le [workflow Quality checks](.github/workflows/quality.yml) se déclenche sur les pull requests vers `main` et les pushes sur `main`. Dans l’onglet **Checks** d’une pull request ou **Actions** du dépôt, ouvrir le job en échec et sélectionner l’étape signalée pour voir son journal.

**Backend Python** exécute les commandes de la section Backend Python depuis `backend/`. **Frontend Rust** exécute la compilation et les commandes de contrôle de la section Frontend Rust depuis `frontend/`. **OpenSpec validation** vérifie les spécifications et les changements avec `npx --yes --package @fission-ai/openspec@2.2.0 openspec validate --all --strict` à la racine du dépôt. Pour reproduire un échec, exécuter la commande du journal depuis le dossier indiqué. Si `--locked` signale un décalage, vérifier que la modification du manifeste est accompagnée du fichier de verrouillage correspondant.

Pour vérifier la syntaxe du workflow, installer actionlint et lancer la commande suivante depuis la racine du dépôt. [Installation d’actionlint](https://github.com/rhysd/actionlint/blob/main/docs/install.md#winget)

```powershell
actionlint
```

### Livraison Windows sur GitHub

Dans **Actions → Windows release → Run workflow**, choisir la branche et lancer l’assemblage d’essai. Après réussite des contrôles, télécharger l’artefact dont le nom commence par **IntraCore-Windows-x64** et extraire son contenu pour obtenir `IntraCore-Windows-x64.zip` et le fichier `.sha256` associé. [Workflow Windows release](.github/workflows/windows-release.yml)

Pour livrer une version, créer un nouveau tag stable sur la révision voulue de `main` et pousser ce tag. Remplacer `vX.Y.Z` par le numéro de version retenu.

```powershell
git fetch origin main
git tag -a vX.Y.Z origin/main -m "IntraCore vX.Y.Z"
git push origin refs/tags/vX.Y.Z
```

GitHub publie le ZIP vérifié et son empreinte dans **Releases**. En cas d’échec de la publication, relancer le job de publication depuis la même exécution pour réutiliser l’artefact testé. Si un fichier déjà publié diffère, le job signale la divergence et conserve le fichier existant.

Pour vérifier l’archive téléchargée, placer les deux fichiers dans le même dossier puis exécuter la commande PowerShell suivante depuis ce dossier. Le script s’arrête si les empreintes diffèrent.

```powershell
$attendue = (Get-Content -Raw -LiteralPath 'IntraCore-Windows-x64.zip.sha256').Trim().Split()[0]
$obtenue = (Get-FileHash -Algorithm SHA256 -LiteralPath 'IntraCore-Windows-x64.zip').Hash
if ($attendue -ne $obtenue) { throw 'Empreinte SHA-256 différente.' }
```

## Périmètre actuel

Le bureau ouvre une démonstration avec un plan, un sélecteur de sites et une liste de chariots. La source **Données du backend** affiche l’instantané reçu du serveur local. **Démonstration** revient aux données fictives, disponibles hors connexion. [Contrats de données et de transport](contracts/README.md)

Les actions de la colonne **Sites** ouvrent chacune une page au centre de la fenêtre. **Vue d’ensemble** revient au plan et à la flotte. Lorsqu’un formulaire contient des modifications, le bureau propose **Enregistrer et continuer**, **Abandonner** ou **Rester** avant de changer de page, de site ou de source.

Quand le backend est connecté, choisir **Créer un site** dans le panneau **Sites**. Entrer le nom, la longueur, la largeur et la hauteur en mètres. Avec **Plan type**, ouvrir **Aperçu** puis créer le site avec la réception, les racks, les allées, le filmage et l’expédition déjà placés. **Plan vierge** crée un bâtiment à dessiner. Le modèle fictif utilise des cotes de départ et demande un bâtiment d’au moins 20 m de long, 8 m de large et 3 m de haut.

Sélectionner un site puis **Modifier le plan**. Choisir le type de zone et tracer son rectangle à la souris. Pour la déplacer, la sélectionner puis la faire glisser ou utiliser les touches fléchées quand le plan a le focus. Tirer le coin supérieur droit pour la redimensionner. Les bords peuvent se toucher. Si une zone entre dans une autre, le bureau conserve sa dernière position valide. Le filmage peut être placé entièrement à l’intérieur de l’expédition. Les dimensions sont en mètres et les coordonnées se trouvent dans **Réglages avancés**. **Enregistrer le plan** conserve les modifications pour le site.

Le backend enregistre les sites dans `%LOCALAPPDATA%\IntraCore\sites-v1.json`. Pour utiliser un autre fichier, définir `INTRACORE_STATE_FILE` avant de démarrer Uvicorn.

Après avoir enregistré une **Zone de stockage** dans le plan, choisir **Configurer les racks** et sélectionner la zone. Renseigner les dimensions des travées, les écarts et les décalages en mètres, puis choisir l’orientation X ou Y. Le niveau N0 est à 0 m et les hauteurs de réserve, si renseignées, se séparent par des espaces. Utiliser **Prévisualiser** pour vérifier l’implantation sur le plan, puis **Enregistrer les racks** pour la retrouver après redémarrage. Le retrait d’une zone configurée nécessite de retirer ses racks depuis ce même formulaire.

Utiliser **Configurer les allées** pour tracer les axes principaux et les allées internes. Renseigner deux extrémités horizontales ou verticales et la largeur du couloir en mètres. **Prévisualiser les allées** montre le réseau et ses jonctions. **Enregistrer les allées** le conserve pour le site. Pour placer une croix de filmage, ajouter une zone de catégorie **Filmage** dans **Modifier le plan**.

Le calcul des travées et des allées suit les axes du plan. Les deux voies virtuelles et les jonctions décrivent la géométrie utilisée par la navigation.

Utiliser **Vérifier le plan** dans le panneau **Sites** pour analyser la configuration enregistrée. Le rapport identifie les erreurs d’emprise, les zones qui se chevauchent, les éléments manquants et les groupes d’allées isolés. La vérification se fait en lecture seule et porte sur la géométrie du site.

Depuis **Flotte**, ouvrir **Catalogue des chariots** ou **Fiche du modèle** pour le véhicule sélectionné. Les fiches Jungheinrich provisoires précisent la configuration et la source de chaque mesure. Les champs **À préciser** restent disponibles pour renseigner les cotes du véhicule réel dans un profil local documenté. [Contrat du catalogue](contracts/README.md#catalogue-des-chariots)

Le moteur Python `vehicle_kinematics` calcule le déplacement et l’emprise rectangulaire d’un chariot simulé. La pose est au centre de l’essieu fixe, le cap est en radians et les longueurs en mètres. Chaque état de charge fournit des limites de vitesse et de braquage. La conversion d’un profil requiert les deux porte-à-faux en plus de l’empattement et de la largeur. Les sessions simulées appliquent ces profils à chaque pas.

Le module Python `navigation_graph` construit un graphe métrique à partir des allées. Il relie les voies aux jonctions compatibles et recherche un chemin de moindre distance avec un filtre d’arcs facultatif. Les chemins décrivent des liaisons géométriques avant application des règles de circulation et de gabarit.

Le module `serpentine_navigation` affecte aux allées internes des sens alternés pour les 1B. Il reçoit un ordre de visite et un premier sens, puis vérifie que les axes principaux relient les passages successifs. Le résultat sert à préparer le parcours de simulation.

Le module `bidirectional_navigation` permet aux chariots 5 d’emprunter une voie dans les deux sens et choisit l’accès ouvert de moindre distance. Le moteur de trafic pourra exclure une allée ou des arcs pendant la simulation.

Le module `lane_changing` repère le côté de prélèvement selon le sens de déplacement et calcule une trajectoire candidate entre les voies. Il utilise la largeur, la marge et la limite de braquage configurées. La simulation vérifiera ensuite l’emprise balayée et l’occupation de l’espace.

Le module `swept_envelope` conserve un polygone convexe et des bornes par segment de poses. Il interpole la translation linéairement et utilise la rotation la plus courte. Un chemin courbe doit fournir les poses intermédiaires qui le décrivent.

Le module `collision_detection` compare les enveloppes des véhicules aux mêmes sous-pas, aux emprises fixes et aux limites du bâtiment. Un événement indique les identifiants impliqués. Les enveloppes conservatives peuvent signaler un contact potentiel à l’intérieur d’un sous-pas.

Le module `traffic_reservations` conserve les engagements d’emprise dans des fenêtres simulées dont la borne de fin est exclue. Un conflit désigne les chariots qui occupent déjà la zone et laisse la réservation précédente intacte.

Le module `forklift_priority` examine les demandes 5 avant les 1B. Il écarte les mouvements qui présentent un contact détecté et conserve les engagements précédents des autres véhicules.

Le module `deadlock_management` repère les attentes circulaires et libère seulement des engagements futurs, en choisissant d’abord un 1B quand il peut céder. Une reprise demande une nouvelle proposition vérifiée.

Utiliser **Superviser la simulation** dans **Sites** pour suivre une session locale ouverte sur le site sélectionné. Lorsqu’aucune session n’est ouverte, **Démarrer les robots** ouvre une session contrôlée de simulation directement depuis le bureau avec **Lecture / Pause**, **Pas suivant** et **Arrêter la session**. Le bureau affiche les 1B en jaune, les 5 en violet et les réservations en orange. Les trajets en pointillés, les cercles d’emprise et les alertes suivent le dernier pas reçu. La session contrôlée conserve l’état des emprises fixes au moment de son ouverture.

## Workflow OpenSpec

Consulter la [feuille de route](ROADMAP.md) pour suivre les changements et les [règles du dépôt](AGENTS.md) pour le processus de revue. Chaque changement commence par une proposition OpenSpec et une validation humaine. L’implémentation suit le cycle TDD, puis les validations technique et fonctionnelle. L’accord de l’utilisateur précède l’archivage.

Avec Node.js et npm installés, configurer les workflows Codex depuis la racine du dépôt. [Installation d’OpenSpec](https://github.com/Fission-AI/OpenSpec/blob/main/docs/installation.md)

```powershell
npm install -g '@fission-ai/openspec@2.2.0'
openspec init --tools codex --profile core
openspec validate --specs --strict
```
