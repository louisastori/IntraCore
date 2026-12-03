# Environnements de test IntraCore

Ce document décrit le générateur déterministe d’environnements de test fictifs pour **IntraCore** (backend Python + application de bureau Rust + base MySQL 8.4).

> **Données fictives de simulation** : tous les sites, dimensions, articles, palettes, commandes et mouvements produits par ce générateur sont purement fictifs et destinés uniquement aux essais et validations en simulation.

## Objectif

Le générateur `tests.environments` (graine fixe `20261203`) crée de façon reproductible :

- un dossier backend autonome (`sites-v1.json`, `products-v1.json`, plans, racks, allées, inventaires de palettes et commandes magasins) prêt à être ouvert dans `IntraCore.exe` ou sur un serveur Uvicorn local sans toucher à l’état réel (`%LOCALAPPDATA%\IntraCore\sites-v1.json`) ;
- des rapports de simulation de commandes pré-calculés (`simulations/*.json`, dont un cycle complet 6 phases avec bras robotisé et réapprovisionnement chariot 5) et un pilote de trafic temps réel (`simuler-trafic`) pour faire bouger les chariots `1B` et `5` ;
- un export SQL MySQL 8.4 complet (`IntraCore-Environnements-Test.sql`) destiné à un schéma isolé `intracore_essais` (sans jamais toucher à `intracore_travail`) ;
- un manifeste `environnement-test.json`, un résumé `LISEZMOI.md` et deux lanceurs Windows (`Lancer-IntraCore-Test.cmd` pointant vers le build le plus récent sous `dist/*/IntraCore.exe`, et `Lancer-Trafic-Test.cmd`).

## Catalogue des scénarios

Le catalogue global contient **400 références fictives** (`TST-00001` à `TST-00400`) réparties sur 8 familles.

| Site | Modèle | Dimensions L×l×H (m) | Flotte (1B / 5) | Travées | Emplacements | Palettes (rack / réc. / vidées) | Commandes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `test-mini` | `complet` | 47×23,2×4,5 | 1 / 1 | 14 | 28 | 23 / 3 / 0 | 3 |
| `test-standard` | `complet` | 72×41×8 | 2 / 1 | 238 | 714 | 501 / 2 / 0 | 20 |
| `test-grand` | `complet` | 156×92×10 | 6 / 3 | 1 748 | 6 992 | 4 111 / 5 / 19 | 300 |
| `test-stock` | `complet` | 72×29×8 | 1 / 1 | 136 | 408 | 249 / 6 / 0 | 6 |
| `test-commandes` | `complet` | 72×29×8 | 2 / 1 | 136 | 408 | 250 / 5 / 0 | 60 |
| `test-vierge` | `vierge` | 40×20×6 | 1 / 0 | 0 | 0 | 0 / 0 / 0 | 1 |
| `test-incomplet` | `incomplet` | 60×20×8 | 1 / 1 | 136 | 272 | 6 / 2 / 0 | 2 |
| `test-erreurs` | `erreurs` *(backend seul)* | 40×20×6 | 1 / 0 | 0 | 0 | 0 / 0 / 0 | 0 |

Tous les sites complets (`test-mini`, `test-standard`, `test-grand`, `test-stock`, `test-commandes`) ainsi que les sites de trafic (`test-flotte-simultanee`, `test-arret-preventif`) et le site d’atelier (`site-scenario`) partagent la même mise en page opérationnelle : files parallèles marquées au sol en réception (`←`) et en expédition (`→`) allant jusqu’aux axes de circulation, ligne dédiée de filmeuse alignée sur le quai d’expédition, deux axes principaux, **deux rangées de racks dos-à-dos de chaque côté de chaque allée interne** (`-bas` et `-haut` en nombre égal de travées, prélèvement bilatéral possible), allées grises à deux voies espacées pour la circulation en serpentin des `1B`, zone de recharge avec places dédiées pour **Fin de journée** (et **départ systématique de tous les chariots `1B` et `5` depuis leur place de charge** dans toutes les simulations de commandes et de trafic), ainsi qu’un scénario de trafic rejouable dans **Simuler une commande**.

### Cas limites couverts

- **Montée en charge (`test-grand`)** : 19 allées internes double face, 1 748 travées, 6 992 emplacements sur 4 niveaux, 400 SKU, 300 commandes (tous états), 19 palettes vidées en cours de prélèvement et flotte étendue (`6×1B`, `3×5`).
- **Limites de stock (`test-stock`)** :
  - `TST-00041` : N0 vide avec palette disponible en réserve (`GET /replenishment` → `ready`) ;
  - `TST-00042` : travée affectée sans aucune palette (`shortage`) ;
  - `TST-00043` et `TST-00044` : N0 presque vides (quantités `1` et `2`) ;
  - `TST-00045` : réserve saturée (3 travées pleines sur tous les niveaux + 4 palettes en attente en réception) ;
  - `TST-00046` : N0 vide avec stock uniquement en réception (`shortage`) ;
  - dernier quart des travées de `stock-4-haut` laissé non affecté (`sku = null`).
- **Limites de commandes (`test-commandes`)** :
  - 1 commande massive couvrant les 30 SKU du site (quantités 500 à 2 000) ;
  - 10 commandes monolignes de contention sur `TST-00053` ;
  - `Magasin Hyper 01` concentrant 15 commandes, le reste réparti sur 20 autres magasins ;
  - états mixtes dans MySQL (`a_preparer`, `en_preparation` partielle, `expediee`, `annulee`) ;
  - rejets API vérifiés à la génération sans altérer les fichiers : SKU inconnu (`TST-99999` → `409`), ligne en doublon (`422`), quantité `0` (`422`), lignes vides (`422`) et identifiant dupliqué (`409`).
- **Validation du plan (`test-vierge`, `test-incomplet`, `test-erreurs`)** :
  - `test-vierge` : 4 avertissements (`missing_receiving`, `missing_dispatch`, `missing_racks`, `missing_main_aisle`) ;
  - `test-incomplet` : 4 avertissements (`missing_dispatch`, `missing_main_aisle`, `disconnected_aisles`, `unlinked_zone`), aucune erreur ;
  - `test-erreurs` : erreurs géométriques volontaires (`overlapping_zones`, `zone_outside_site`) écrites directement hors API.

## Commandes d’utilisation

Toutes les commandes Python s’exécutent depuis `backend/`.

### 1. Générer les environnements

```powershell
cd backend
uv run --locked python -m tests.environments generer
```

Sortie par défaut : `dist/Simulations/`.
Organisation locale sous `dist/` :
- `dist/IntraCore/` : build Windows autonome actif (`IntraCore.exe` + `backend/`) ;
- `dist/Simulations/` : environnements de test, rejeux de trafic, simulations pré-calculées (`simulations/`) et export SQL de test (`mysql/`) ;
- `dist/IntraCore-BDD-Travail/` : scripts MySQL de l’atelier de travail ;
- `dist/IntraCore-Lancement/` : script `Ouvrir.ps1` du raccourci **Lancer IntraCore**.
Pour régénérer dans un dossier déjà généré (protégé par le marqueur `environnement-test.json`) :

```powershell
uv run --locked python -m tests.environments generer --remplacer
```

Options disponibles :
- `--sortie <dossier>` : choisir un autre dossier de sortie ;
- `--intracore-exe <chemin>` : cibler un exécutable `IntraCore.exe` spécifique dans `Lancer-IntraCore-Test.cmd` ;
- `--schema-mysql <schema>` : nom du schéma MySQL (doit commencer par `intracore_essais`).

### 2. Ouvrir dans l’application IntraCore

Pour ajouter les deux essais de trafic à une copie du jeu Windows, exécuter depuis `backend/` :

```powershell
uv run --locked python -m tests.environments.traffic_fixtures ../dist/Simulations/backend ../dist/Simulations/backend-rejeux
uv run --locked python -m tests.environments.traffic_fixtures --avec-manoeuvres ../dist/Simulations/backend ../dist/Simulations/backend-manoeuvres
```

Le raccourci **Lancer IntraCore** charge cette copie via **Sites de test**. Sélectionner **Test · Flotte simultanée** ou **Test · Arrêt avant collision**, puis **Simuler une commande** → **Lancer**. Dans le premier essai, quatre chariots évoluent ensemble pendant 12 s simulées. Dans le second, le 1B avance jusqu’au premier mouvement refusé et l’alerte reste à l’écran. **Rejouer** repart du début et **Étape suivante** avance de 250 ms.

Pour préparer aussi **Test · Recharge et quais**, ajouter `--avec-manoeuvres` à cette commande et choisir un nouveau dossier de destination. La version Windows locale charge ce site avec les deux essais de trafic et les huit sites d’origine.

Le plan de ce site montre cinq files parallèles à la réception et cinq à l’expédition. Les lignes au sol et les flèches indiquent de quel côté entrer. L’espace dégagé devant les files d’expédition permet au chariot de s’aligner avant son recul.

- **Superviser la simulation** → **Démarrer les robots** → **Fin de journée** trace le retour des deux chariots vers leurs places. Les caps changent progressivement dans les virages, puis les places affichent la recharge simulée. Sélectionner un chariot chargé pour libérer sa place.
- **Simuler une commande** → **Lancer** ouvre la commande `commande-demo`. L’étape **Expédition** montre le 1B s’aligner puis reculer jusqu’à `depot-a`. Le marquage dessiné sur le sol et la palette déposée restent visibles au terme du rejeu.
- **Modifier le plan** permet de dessiner une **Zone de recharge** et une **Place de recharge**, ou un **Emplacement de quai** dans une zone bleue, puis de choisir le côté d’accès. Les cotes d’essai et les profils 1B/5 sont fictifs.

- **Mode autonome (Windows)** : double-cliquer sur `dist/Simulations/Lancer-IntraCore-Test.cmd` (ou **Lancer IntraCore → Sites de test**). Le script charge `backend-manoeuvres/sites-v1.json` (ou `backend/sites-v1.json` à défaut) puis lance automatiquement `dist/IntraCore/IntraCore.exe`.
  - Dans **Données du backend**, toutes les formes délimitant les espaces (réception, expédition, zones de stockage, travées de racks, filmage, allées principales et internes, obstacles) sont affichées.
  - Cliquer sur **Simuler une commande** pour sélectionner et rejouer une commande du site actif (`test-mini`, `test-stock`, `test-standard`, `test-commandes`, `test-grand`…) ou la **Démonstration embarquée**.
  - Cliquer sur **Superviser la simulation** puis **Démarrer les robots** pour voir les chariots `1B` et `5` se déplacer en direct avec **Lecture / Pause**, **Pas suivant** et **Arrêter la session**.
- **Mode développement avec pilote externe** :
  - Lancer `dist/Simulations/Lancer-Trafic-Test.cmd` (démarre Uvicorn sur `127.0.0.1:8000` avec les sites de simulation et anime les chariots `1B` et `5` sur tous les sites complets) ;
  - ou manuellement dans deux terminaux :

```powershell
# Terminal 1 : backend
$env:INTRACORE_STATE_FILE = (Resolve-Path 'dist/Simulations/backend-manoeuvres/sites-v1.json').Path
cd backend
uv run --locked uvicorn intracore.main:app --host 127.0.0.1 --port 8000

# Terminal 2 : pilote de mouvement des chariots 1B et 5
cd backend
uv run --locked python -m tests.environments simuler-trafic --tous-les-sites --boucle --url http://127.0.0.1:8000
```

Dans un troisième terminal, lancer le bureau (`cd frontend; cargo run --locked`), choisir **Données du backend**, sélectionner un site complet (`test-mini`, `test-standard`, `test-grand`, `test-stock`, `test-commandes`) puis cliquer sur **Superviser la simulation** pour observer les déplacements, réservations et trajectoires en direct.

### 3. Simulations de commandes pré-calculées (`simulations/`)

À chaque génération, le générateur exécute `POST /api/v1/sites/{site_id}/orders/{order_id}/simulation` et enregistre 7 rapports JSON sous `dist/Simulations/simulations/` (indexés dans `simulations/index.json`) :

- `test-mini-complet` (`cmd-000001`) : prélèvement bras robotisé, filmage, expédition ;
- `test-stock-reappro-chariot-5` (`cmd-000324`, `TST-00041`) : réapprovisionnement N0 par chariot 5 puis prélèvement 1B et expédition ;
- `test-stock-cycle-6-phases` (`cmd-000329`, `TST-00046`) : cycle complet des 6 phases (`receiving` → `storage` → `replenishment` → `picking` → `wrapping` → `dispatch`) ;
- `test-stock-rupture-bloquee` (`cmd-000325`, `TST-00042`) : blocage propre sans expédition en cas de rupture ;
- `test-standard-multi-allees` (`cmd-000009`) : tournée multi-allées en serpentin ;
- `test-commandes-contention` (`cmd-000331`) : commande monoligne simulée ;
- `test-commandes-massive-rejetee` (`cmd-000330`) : rejet HTTP `409` pour dépassement de capacité palette.

### 3. Importer et vérifier dans MySQL 8.4

Démarrer d’abord le serveur MySQL local si nécessaire :

```powershell
powershell.exe -NoProfile -File "$env:LOCALAPPDATA\IntraCore\mysql-atelier\Demarrer-Serveur.ps1"
```

Importer puis vérifier le schéma isolé `intracore_essais` avec un profil MySQL autorisé à créer un schéma (le profil `connexion.ini` de l’atelier n’a de droits que sur `intracore_travail.*` ; utiliser `administration.ini` pour créer `intracore_essais` et, si souhaité, accorder les droits à `intracore@localhost`) :

```powershell
cd backend
uv run --locked python -m tests.environments importer-mysql `
  --client "$env:LOCALAPPDATA\IntraCore\mysql-atelier\mysql-8.4.13-winx64\bin\mysql.exe" `
  --profil "$env:LOCALAPPDATA\IntraCore\mysql-atelier\administration.ini" `
  --schema intracore_essais

uv run --locked python -m tests.environments verifier-mysql `
  --client "$env:LOCALAPPDATA\IntraCore\mysql-atelier\mysql-8.4.13-winx64\bin\mysql.exe" `
  --profil "$env:LOCALAPPDATA\IntraCore\mysql-atelier\administration.ini" `
  --schema intracore_essais
```

Pour consulter ensuite `intracore_essais` depuis `Ouvrir-MySQL.cmd` (utilisateur `intracore@localhost`), accorder les droits sur ce schéma uniquement :

```sql
GRANT ALL PRIVILEGES ON `intracore_essais`.* TO 'intracore'@'localhost';
FLUSH PRIVILEGES;
```

### Exemples de requêtes SQL sur `intracore_essais`

```sql
USE intracore_essais;

-- Vue d'ensemble des sites et de l'occupation des allées
SELECT site_id, COUNT(*) AS nb_allees, SUM(emplacements) AS emplacements, SUM(emplacements_occupes) AS occupes
FROM v_occupation_allees
GROUP BY site_id
ORDER BY site_id;

-- Cas limites de stock : N0 vides avec réserve disponible ou en rupture
SELECT site_id, sku, unites_n0, unites_reserve, unites_reception
FROM v_stock_site_article
WHERE site_id = 'test-stock' AND sku BETWEEN 'TST-00041' AND 'TST-00046'
ORDER BY sku;

-- Répartition des commandes par site et par état
SELECT site_id, etat, COUNT(*) AS nb_commandes, SUM(unites_demandees) AS demandees, SUM(unites_prelevees) AS prelevees
FROM v_suivi_commandes
GROUP BY site_id, etat
ORDER BY site_id, etat;

-- Audit de cohérence entre le solde des palettes et mouvements_stock (doit retourner 0 ligne)
SELECT p.id, p.quantite_actuelle, COALESCE(SUM(m.delta_unites), 0) AS solde_mouvements
FROM palettes p
LEFT JOIN mouvements_stock m ON m.palette_id = p.id
GROUP BY p.id, p.quantite_actuelle
HAVING p.quantite_actuelle <> solde_mouvements;
```

## Limites connues

- **États de commandes et historique des prélèvements** : le modèle JSON du backend (`StoreOrder`) ne stocke ni l’état de cycle de vie (`a_preparer`, `en_preparation`, `expediee`, `annulee`) ni les mouvements de stock ; ces informations sont présentes dans l’export MySQL, tandis que les quantités restantes sur palettes sont cohérentes entre les deux sorties.
- **Travées non affectées** : le schéma MySQL impose un `sku NOT NULL` sur `travees` ; les travées laissées sans référence affectée dans le backend (dernier quart de `stock-4` sur `test-stock` et travées non affectées de `test-incomplet`) n’apparaissent donc pas dans `travees` côté MySQL.
- **Site `test-erreurs`** : volontairement corrompu pour tester la validation géométrique du backend (`overlapping_zones`, `zone_outside_site`), il est présent uniquement dans le backend et exclu de l’export MySQL.
- **Dépendance à l’atelier MySQL** : la génération SQL réutilise en lecture seule les fichiers versionnés sous `database/mysql/` (`demo/import-vierge.sql`, `demo/schema-v1.sql`, `migrations/001-localisations-articles.sql` et `migrations/002-integrite-atelier.sql`) introduits par le changement en cours `harden-mysql-workshop`.
