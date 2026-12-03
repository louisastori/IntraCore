# mysql-article-locations Specification

## Purpose

Enregistrer les affectations d’articles aux allées dans la base de travail MySQL et permettre de retrouver les palettes disponibles d’une référence dans un entrepôt.

## Requirements

### Requirement: Record article assignments independently of stock

MySQL SHALL identifier chaque affectation par le couple `(allee_id, sku)` et vérifier que l’article existe et que l’allée est interne. Des travées distinctes SHALL pouvoir référencer la même affectation. Un article SHALL pouvoir être affecté à plusieurs allées internes, y compris sans travée. Une allée avec une affectation SHALL rester interne.

#### Scenario: Une référence affectée à plusieurs allées

- **GIVEN** la référence `REF-00004` et deux allées internes distinctes
- **WHEN** la référence est affectée aux deux allées et que deux travées de la première allée référencent cette affectation
- **THEN** la recherche retourne deux affectations, et les deux travées de la première allée gardent des identifiants distincts.

#### Scenario: Affectation dupliquée ou invalide

- **GIVEN** un couple allée et article déjà enregistré
- **WHEN** une insertion duplique ce couple, ou référence une allée ou un article inexistant
- **THEN** MySQL rejette l’insertion et conserve les affectations déjà enregistrées.

#### Scenario: Affectation vers un axe principal

- **GIVEN** une allée interne, un axe principal et un SKU affecté à l’allée interne
- **WHEN** une insertion ou une mise à jour tente d’affecter le SKU à l’axe principal
- **THEN** MySQL refuse l’écriture et conserve l’affectation existante.

#### Scenario: Reclassement d’une allée affectée

- **GIVEN** une allée interne affectée à un SKU, même en l’absence de travée
- **WHEN** une mise à jour tente de passer son type à `principale`
- **THEN** MySQL refuse le reclassement et conserve le type et l’affectation.

### Requirement: Enforce aisle assignments for storage bays

Lors de la création ou de la modification d’une travée, MySQL SHALL vérifier que son couple allée et article est affecté et que son allée appartient au site de la travée. Une affectation utilisée par une travée SHALL rester protégée contre la suppression.

#### Scenario: Travée hors affectation ou hors site

- **GIVEN** une affectation `REF-00004` dans l’allée 01 du premier site et une allée 02 existante sans cette affectation
- **WHEN** une travée est créée ou déplacée vers l’allée 02 pour cette référence, ou déclare un site différent de celui de l’allée 01
- **THEN** MySQL rejette l’écriture.

#### Scenario: Suppression d’une affectation utilisée

- **GIVEN** une travée qui référence une affectation
- **WHEN** une commande SQL tente de supprimer cette affectation
- **THEN** MySQL rejette la suppression et la travée conserve sa référence.

### Requirement: Find assigned and available articles by site

Les requêtes SQL SHALL permettre de retrouver les allées affectées à un SKU dans un site, puis les palettes de stock positives en distinguant le N0 des niveaux supérieurs. Les résultats de stock SHALL indiquer l’allée, la travée, le côté, ses coordonnées, le niveau, la palette et les unités présentes.

#### Scenario: Affectation, prélèvement et réserve

- **GIVEN** un SKU affecté à trois allées du même site, dont la première sans travée, la deuxième avec un N0 vide et une palette positive en N1, et la troisième avec une palette positive en N0
- **WHEN** les recherches d’affectation, de prélèvement et de réserve sont exécutées pour le SKU et le site
- **THEN** les trois allées sont affectées, seul le N0 de la troisième allée est disponible pour le prélèvement, et seule la palette N1 de la deuxième allée apparaît en réserve.

#### Scenario: Stock hors site ou hors rack

- **GIVEN** des palettes du même SKU sur deux sites, dont une en réception dans le site demandé
- **WHEN** la recherche de prélèvement ou de réserve est limitée à ce site
- **THEN** seuls les emplacements du site demandé avec des palettes en rack de quantité positive sont retournés.

### Requirement: Preserve the existing working data during migration

La migration MySQL SHALL créer une affectation pour chaque couple distinct déjà utilisé par une travée et conserver les données existantes. Elle SHALL pouvoir être relancée sans dupliquer les affectations ni écraser des données. L’export SQL autonome SHALL recréer le schéma avec ses contraintes actives.

#### Scenario: Migration de la base MySQL de travail

- **GIVEN** la base actuelle avec 1 500 couples distincts dans 1 500 travées, 4 500 emplacements, 6 191 palettes et 6 000 commandes
- **WHEN** la migration est appliquée puis relancée
- **THEN** la base contient 1 500 affectations, et les identifiants et valeurs des lignes existantes sont conservés.

#### Scenario: Import autonome après migration

- **GIVEN** une base MySQL vide et l’export SQL mis à jour
- **WHEN** l’export est importé
- **THEN** les affectations et les données de démonstration sont disponibles et la clé étrangère composite de `travees` est active.
