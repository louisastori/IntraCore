# Contrats de données IntraCore

## Création guidée d’un site

`POST /api/v1/sites/guided/preview` reçoit le `name`, les `dimensions` et
`template` (`warehouse` ou `blank)). Le client fournit une `creation_key`
stable pour ce formulaire. La réponse contient `site`, `layout`, `racks` et
`aisles`. `POST /api/v1/sites/guided` confirme le même formulaire et renvoie
`site_id` et `snapshot`. Réutiliser la clé lors d’un réessai de confirmation
pour récupérer l’identité du même site. Le plan est enregistré avant la
publication du site.

## Catalogue des articles v1

`GET /api/v1/products` liste les références. Les routes
`GET` et `PUT /api/v1/products/{sku}` utilisent un SKU sensible à la casse.
Un article définit `sku`, `name`, `length_m`, `width_m`, `height_m`, `mass_kg`,
`orientation` (`upright` ou `any`) et, si elle est connue, `max_top_load_kg`.
Le fichier versionné `products-v1.json` est enregistré à côté de la configuration locale des sites.

## Palettes reçues v1

`GET /api/v1/sites/{site_id}/pallets` renvoie `schema_version`, `site_id` et
`pallets`. `POST` sur la même route reçoit une palette avec `id`, `sku`,
`quantity` entière positive et l’enveloppe chargée `length_m`, `width_m`,
`height_m`. Le site conserve un inventaire local séparé.

## Affectation et occupation des racks

`GET /api/v1/sites/{site_id}/stock` liste les emplacements N0 et de réserve avec
leur référence affectée, l’identifiant de palette éventuel et la quantité.
`PUT /stock/bays/{bay_id}` sous le même site accepte `{"sku":"REF-001"}` ou
`{"sku":null}` pour libérer une travée vide. `PUT /stock/pallets/{pallet_id}`
accepte `vehicle_id` et `location` avec `bay_id` et `level_id` ou `null` pour
ramener la palette en réception. Le chariot 5 et la compatibilité de l’emplacement
sont vérifiés. Les mesures de ce contrôle sont des enveloppes géométriques de simulation.

`GET /api/v1/sites/{site_id}/replenishment` expose les N0 vides et affectés
en état `ready` ou `shortage`. La réponse indique le SKU et propose une
palette compatible en réserve si elle existe. `POST /replenishment/{bay_id}`
sous le même site accepte `{"vehicle_id":"chariot-5-demo"}` et recalcule la
disponibilité avant de transférer la palette complète. Les propositions de
lecture peuvent changer après le transfert d’une réserve commune.

## Commandes magasins v1

`GET /api/v1/sites/{site_id}/orders` retourne la collection versionnée du site.
`POST` sur la même route crée une commande avec `id`, `store` et `lines`.
Chaque ligne contient un `sku` unique dans la commande et une `quantity`
entière positive. `GET /orders/{order_id}` sous le site retourne la commande.

## Bras robotisé simulé

`POST /api/v1/robotic-arm/reference` reçoit le montage XYZ en mètres,
les longueurs et rayons des deux segments, `payload_kg` et les limites
`yaw_limit`, `shoulder_limit`, `elbow_limit` dans l’intervalle [-π, π] rad.
Il renvoie les deux capsules définies par leurs coordonnées aux angles nuls.
X avance avec le chariot, Y pointe à gauche et Z monte. Les dimensions sont
fournies par l’appelant et décrivent un modèle de simulation.

`POST /api/v1/robotic-arm/forward` reçoit `model` et `angles` et retourne
`tip` et `segments`. `POST /api/v1/robotic-arm/inverse` reçoit `model`,
`target` en mètres et éventuellement `reference` en radians. Il retourne
les solutions atteignables ordonnées par distance articulaire à la
référence, ou un tableau vide lorsque la portée ou les butées l’empêchent.

`GET /api/v1/sites/{site_id}/orders/{order_id}/picks` liste les unités servies.
`POST` reçoit `pick_id`, `vehicle_id`, `bay_id`, `model`, `source` et
`destination` dans le repère du véhicule. Il valide la charge et la portée
et décompte une unité du N0. Répéter une requête identique avec le même
`pick_id` retourne son reçu. Une palette épuisée reste identifiable dans
l’inventaire et libère son emplacement de prélèvement.

`POST /api/v1/sites/{site_id}/orders/{order_id}/coordinated-picks` calcule
`source` d’après la pose du chariot et le centre du dessus de la palette.
Le corps remplace `source` par `session_id`, `expected_tick` et un `side`
`left` ou `right`. Le 1B doit être à l’arrêt sur la voie interne côté rack.
Après un mouvement, envoyer un pas d’immobilité avant de prélever. Le reçu
reste consultable dans `GET /picks` de la commande.

## Placement tridimensionnel

`POST /api/v1/pallet-packing` prend un objet `pallet` avec `length_m`,
`width_m`, `height_m`, `max_load_kg` et jusqu’à 256 `items` composés d’un
`id` unique et d’un objet `product`. Il retourne les `placements` et leurs
boîtes orientées, les identifiants `unplaced` et `mass_kg`. La hauteur
part de la surface de la palette. Le calcul choisit des points candidats
et peut laisser des unités non placées.

`POST /api/v1/pallet-packing/stability` reçoit le même objet `pallet` et les
`placements`. Il évalue les appuis et la masse transmise aux supports et
expose le centre de masse. `POST /api/v1/pallet-packing/stable` prend le
même corps que le placement simple et écarte les supports sans capacité
connue ou surchargés. Le modèle statique utilise des boîtes rigides et des
efforts verticaux répartis par surface de contact.

## Plan de tournée et chargement

`POST /api/v1/sites/{site_id}/orders/{order_id}/plan` prend les points `start`
et `finish` facultatif, `serpentine` avec `order` et `first_forward`, et le
gabarit `pallet`. Les points sont projetés sur les voies, et le plan liste
les arrêts et unités dans l’ordre, la trajectoire, les références manquantes
au N0 ou inaccessibles et le placement stable. Les quantités restent intactes.

## Simulation de commande v1

`GET /api/v1/simulation-demo` fournit un rapport rejouable déterministe sur un
entrepôt fictif. `POST /api/v1/sites/{site_id}/orders/{order_id}/simulation`
essaie le scénario avec un site et une commande enregistrés. `POST /api/v1/sites/{site_id}/orders/{order_id}/simulation/default`
dérive automatiquement des paramètres de simulation déterministes depuis le plan,
les allées et le stock du site (y compris l’affectation en réserve des palettes en
réception nécessaires) sans modifier les fichiers persistés. Le rapport contient
le plan, les allées, les travées, l’occupation initiale, les événements
horodatés en millisecondes, la disposition de chargement projetée et les
statistiques des opérations réalisées. L’objet `blocked` indique l’étape
impossible lorsque le scénario s’interrompt.

Le corps de la requête personnalisée indique les identifiants `receiving_zone`,
`wrapping_zone` et `dispatch_zone`, `start_1b`, `serpentine`, `pallet`,
`deck_origin` en repère chariot et le modèle `arm`. Les palettes sont
réceptionnées auparavant via l’API des palettes. `arrivals` affecte chacune
à une réserve avec `pallet_id` et `reserve` (travée et niveau). Le scénario
reçoit les vitesses `speed_1b_m_s` et `speed_5_m_s` et les durées
`handling_ms`, `pick_ms` et `wrap_ms`. Il prend une commande avant son
premier prélèvement et charge au plus 256 unités sur une palette. Les
réapprovisionnements sont calculés avant le départ de la tournée. Les trajets
sont mesurés entre les points d’accès sur les voies. Les données d’exploitation
sont lues pour créer un scénario isolé.

## Instantané multisite v1

Le document porte la version de chaîne `"1"` dans `schema_version` et deux tableaux, `sites` et `vehicles`. Un état vide fournit les deux tableaux vides. Le backend Python valide les données et le frontend Rust lit et écrit leur représentation typée avec Serde.

| Objet | Champs |
| --- | --- |
| Site | `id`, `name`, `dimensions` |
| Dimensions | `length_m`, `width_m`, `height_m`, en mètres et strictement positives |
| Véhicule | `id`, `site_id`, `model_id`, `category` (`1B` ou `5`), `pose` |
| Pose | `x_m`, `y_m` en mètres, `heading_rad` en radians |

Chaque site possède son repère local. L’origine désigne un coin du site, l’axe X suit la longueur et l’axe Y suit la largeur. L’angle croît dans le sens trigonométrique depuis X. Python valide l’unicité des identifiants et la présence du site de chaque véhicule.

Le schéma JSON est généré depuis le modèle Pydantic et les tests Python vérifient son alignement. Les tests Python et Rust utilisent le même exemple fictif. [Schéma v1](schemas/warehouse-snapshot-v1.schema.json) · [Exemple](examples/warehouse-snapshot-v1.json)

Pour régénérer le schéma depuis `backend/`, exécuter ces commandes PowerShell après modification du modèle et relancer les tests. Une modification incompatible exige une nouvelle version de contrat.

```powershell
$schema = uv run --locked python -m intracore.domain
if ($LASTEXITCODE -ne 0) { throw "La génération du schéma a échoué." }
[IO.File]::WriteAllText(
    (Join-Path (Get-Location).Path '../contracts/schemas/warehouse-snapshot-v1.schema.json'),
    (($schema -join "`n") + "`n"),
    [Text.UTF8Encoding]::new($false)
)
```

## Transport local

- `GET /api/v1/snapshot` retourne l’instantané v1 courant. Le backend démarre avec des listes vides si aucun état initial n’est fourni.
- `ws://127.0.0.1:8000/api/v1/snapshot/stream` envoie un instantané JSON texte à la connexion, puis le dernier état observé à chaque publication côté backend.
- `GET /health` vérifie la disponibilité du processus.

Le backend utilise FastAPI, Uvicorn et `websockets`. Le module Rust `transport` utilise Reqwest pour REST, Tokio et tokio-tungstenite pour le WebSocket, et futures-util pour lire les trames asynchrones.

### Configuration multisite

- `GET /api/v1/sites` retourne les sites de l’instantané courant.
- `POST /api/v1/sites` crée un site et retourne HTTP `201` avec l’instantané résultant. Un identifiant déjà utilisé retourne HTTP `409`.
- `PUT /api/v1/sites/{site_id}` remplace les champs d’un site existant en gardant son identifiant et retourne l’instantané résultant. Les dimensions invalides retournent HTTP `422`.

Les deux écritures utilisent la forme `SiteDefinition`. Le backend publie l’instantané après remplacement du fichier local.

### Plans de site

`GET /api/v1/sites/{site_id}/layout` et `PUT /api/v1/sites/{site_id}/layout` utilisent un document `SiteLayout` avec `schema_version` égal à `"1"`, `site_id` et le tableau `elements`. Chaque zone contient `id`, `kind`, `x_m`, `y_m`, `length_m` et `width_m`. Le coin bas gauche reprend le repère du site. Les catégories sont `receiving`, `dispatch`, `rack_area`, `obstacle` et `wrapping`. Les fichiers existants restent lisibles. Un plan contenant `wrapping` nécessite un bureau qui reconnaît cette catégorie.

Le type `charging` représente une zone de recharge. `charging_bay` désigne une place qui doit tenir dans une zone `charging`. `dock_bay` désigne un emplacement marqué qui doit tenir dans une zone `receiving` ou `dispatch`. Ces deux types portent `parent_id` et `access_side` (`west`, `east`, `south` ou `north`). Les emplacements peuvent se toucher par les bords. Un recouvrement entre emplacements ou avec le filmage est refusé.

Les plans sont enregistrés dans le dossier `sites-v1-layouts/` à côté du fichier `sites-v1.json`. Un site sans plan enregistré retourne un tableau vide. Le backend refuse les zones hors du périmètre et les redimensionnements qui couperaient une zone sauvegardée.

### Implantations de racks

Toutes les routes d’implantation partent de `/api/v1/sites/{site_id}/rack-patterns`.

- `GET` renvoie `schema_version`, `site_id` et le tableau `patterns`.
- `POST /{zone_id}/preview` calcule l’implantation à partir des cotes envoyées. La prévisualisation laisse les configurations enregistrées intactes.
- `PUT /{zone_id}` recalcule et enregistre l’implantation. La prévisualisation et la sauvegarde renvoient `site_id`, `zone_id`, `parameters` et `bays`.
- `DELETE /{zone_id}` retire la configuration d’une zone existante et retourne HTTP `204`.

Les paramètres comprennent `orientation` (`x` ou `y`), `rows`, `bays_per_row`, `bay_length_m`, `bay_depth_m`, `bay_gap_m`, `row_gap_m`, `offset_x_m`, `offset_y_m` et `level_heights_m`. Chaque travée contient un identifiant, des coordonnées et des dimensions au sol, et ses `levels`. Un niveau fournit `id`, `height_m` et `role` (`picking` pour N0, `reserve` pour les autres).

Les paramètres v1 sont stockés dans `sites-v1-racks/`, à côté du fichier de sites. Les cotes invalides renvoient HTTP `422`, les conflits géométriques HTTP `409` et les sites ou zones inexistants HTTP `404`. Le backend accepte jusqu’à 10 000 emplacements par site.

### Réseaux d’allées

Toutes les routes d’allées partent de `/api/v1/sites/{site_id}/aisles`.

- `GET` retourne le réseau enregistré ou un réseau vide.
- `POST /preview` calcule le réseau sans l’enregistrer.
- `PUT` remplace la liste d’allées du site. Une liste vide retire le réseau.

Le corps d’écriture contient `schema_version` égal à `"1"`, `site_id` et la liste `aisles`. Chaque entrée contient `id`, `kind` (`internal` ou `main`), `start`, `end` et `width_m`. Les points contiennent `x_m` et `y_m`. Les réponses incluent les définitions normalisées, les emprises, les deux voies et les jonctions. Les emprises utilisent `min_x_m`, `max_x_m`, `min_y_m` et `max_y_m`. Une jonction par débouché peut avoir une emprise de longueur nulle sur l’un des axes.

Le dossier `sites-v1-aisles/` conserve les définitions à côté du fichier de sites. Les données invalides renvoient HTTP `422`, les conflits géométriques HTTP `409` et un site absent HTTP `404`. Un conflit lors de l’édition du plan, du bâtiment ou des racks préserve la configuration enregistrée.

### Diagnostic géométrique

`GET /api/v1/sites/{site_id}/validation` retourne `schema_version` égal à `"1"`, `site_id` et la liste `diagnostics`. Chaque entrée contient `code`, `severity` (`error` ou `warning`), un `message` en français et des `references` vers les éléments concernés. Chaque référence fournit `kind` (`zone`, `bay` ou `aisle`) et `id`.

Le rapport liste les erreurs avant les avertissements, puis les trie par code et par référence. Une liste vide signifie qu’aucune anomalie géométrique n’a été détectée. La consultation laisse les fichiers du site intacts. Un site absent renvoie HTTP `404` et une configuration enregistrée illisible renvoie HTTP `500`.

### Catalogue des chariots

`GET /api/v1/vehicle-models` renvoie un document v1 avec `schema_version` et `profiles`. `GET /api/v1/vehicle-models/{model_id}` renvoie la fiche identifiée par son `id` ou l’un de ses `aliases`. Les identifiants historiques de la démonstration restent valides.

Chaque profil indique le fabricant, la désignation, la variante, le rôle de simulation et le caractère provisoire. Dans `nominal`, `laden` et `unladen`, chaque cote présente associe sa `value` en unités SI à un `source_id` déclaré dans `sources`. Les cotes inconnues sont facultatives. Le rayon nominal `Wa` est une cote constructeur distincte des rayons renseignés séparément à vide et en charge.

Pour ajouter des profils, créer un fichier facultatif `vehicle-models-v1.json` à côté du fichier d’état des sites et utiliser la structure du catalogue livré. Les identifiants et alias doivent être uniques dans tout le catalogue. Une extension invalide renvoie HTTP `500` sur les lectures du catalogue. Un identifiant de modèle inconnu renvoie HTTP `404`. [Catalogue de référence](../configuration/vehicles/jungheinrich/models-v1.json)

### Horloge et sessions simulées

Les routes de session partent de `/api/v1/sites/{site_id}/simulation`. `POST` reçoit le pas entier `step_ms` et les `profiles` cinématiques par identifiant de véhicule. La réponse contient `session_id`, `step_ms` et `frame` avec `tick`, `elapsed_ms` et l’instantané v1 de ce site. `GET` relit cette réponse. `DELETE` ferme la session sur présentation du `session_id` dans la requête.

`POST /step` reçoit `session_id`, `expected_tick` et les commandes par identifiant dans `commands`. Une commande fournit `speed_m_s`, `steering_rad` et `load` (`laden` ou `unladen`). Un numéro périmé renvoie HTTP `409`. Une commande invalide renvoie HTTP `422` avant tout déplacement. Les états de la session restent en mémoire, indépendamment des fichiers des sites.

L’ouverture peut fournir `traffic_enabled: true` avec un profil par véhicule du site. Le moteur vérifie l’emprise des mouvements avant de publier le pas et expose les motifs d’attente. Les emprises fixes sont chargées lors de l’ouverture. Une demande bloquée conserve la pose précédente et fait avancer le temps simulé.

`GET /supervision` sous la route de session renvoie `schema_version`, `site_id`, la session éventuelle, `traffic_enabled`, `frame`, `reservations`, `paths`, `alerts` et `radii_m`. Les réservations représentent les emprises de la dernière décision. Une réponse avec `frame: null` indique l’absence de session.

`POST /autopilot/start` (corps facultatif `{"step_ms": 250}`) ouvre une session de trafic contrôlée (`traffic_enabled: true`) avec des profils cinématiques provisoires de simulation pour les chariots du site et renvoie `FleetSupervision` (HTTP `409` si une session est déjà active ou si le site n’a aucun véhicule). `POST /autopilot/step` reçoit `{"session_id": "..."}`, calcule un pas de patrouille simulée soumis au contrôleur de trafic et renvoie la nouvelle `FleetSupervision`. La fermeture utilise `DELETE /api/v1/sites/{site_id}/simulation?session_id=...`.

`GET /scenarios` sous le même préfixe retourne `{ "schema_version": "1", "site_id": "test-flotte-simultanee", "scenarios": [{ "id": "flotte", "label": "Flotte simultanée", "max_ticks": 48, "stop_on_refusal": false }] }`. Le document se trouve dans `<nom-état>-traffic-scenarios/<site_id>.json`. Son absence donne une liste vide. Le nombre de pas est borné entre 1 et 48.

`POST /scenarios/{scenario_id}/replay` retourne `schema_version`, `site_id`, `scenario`, `step_ms` (`250`) et `frames`. Le tableau `frames` commence à la pose initiale et contient des trames `FleetSupervision` dont `session_id` vaut `null`. Si `stop_on_refusal` est activé, la trame du premier refus clôt le rejeu. Le calcul conserve les fichiers enregistrés et toute session active. Les réponses `404`, `409` et `422` indiquent respectivement un site ou scénario introuvable, l’absence de flotte ou une configuration invalide.

`POST /autopilot/end-shift` reçoit `session_id` et, facultativement, `charge_duration_ms` (6 000 ms simulées par défaut). Le résultat inclut `destinations`, avec `vehicle_id`, `target_id`, `target` en mètres, `points` du trajet et `state`. Les états de charge utilisent `charging_route`, `charging`, `charged`, `waiting` et `unreachable`. `charge_percent` n’est renseigné qu’après l’arrivée à l’arrêt. `POST /autopilot/charging/release` reçoit `session_id` et `vehicle_id`, planifie la sortie d’un chariot chargé et attribue la place après sa libération effective. Une opération incompatible avec la session reçoit HTTP `409`.

Un événement `TwinEvent` peut contenir `poses`, une liste de `{ "elapsed_ms": 250, "pose": { "x_m": 12.0, "y_m": 3.5, "heading_rad": 0.1 }, "speed_m_s": -0.5 }`. Le temps est relatif au début de l’événement. Une vitesse négative indique la marche arrière sans inversion du cap. Une expédition marquée indique `dock_bay_id`. Les anciens rapports et les trajets dépourvus de poses de manœuvre restent lisibles à partir de `path` et `travel_ms`.
