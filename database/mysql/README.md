# Base MySQL de travail IntraCore

La base de démonstration `intracore_travail` utilise MySQL 8.4. Sur Windows, `dist/IntraCore-BDD-Travail/Ouvrir-MySQL.cmd` ouvre la console de la base locale. `dist/IntraCore-BDD-Travail/IntraCore-MySQL.sql` est l’export autonome pour une base vide.

## Migration des affectations existantes

Sauvegarder la base et restaurer cette sauvegarde dans un schéma de test. Pendant la migration, mettre en pause les écritures sur la base choisie. Depuis la console `mysql`, ouverte dans le répertoire racine du dépôt, exécuter les commandes suivantes en sélectionnant d’abord le schéma à migrer.

```sql
USE intracore_travail;
SOURCE database/mysql/migrations/001-localisations-articles.sql
```

La migration remplit `localisations_articles` à partir des travées et ajoute la clé étrangère composite de `travees`. On peut relancer le script si une interruption survient entre ces étapes. Pour ajouter une nouvelle travée, enregistrer d’abord le couple `allee_id` et `sku` auquel elle sera rattachée.

## Rechercher un article

Dans la console MySQL, choisir le site et la référence. Renseigner `@fonction_stock` avec `prelevement` pour le N0 ou `reserve` pour les étages. Avec `NULL`, la requête renvoie les deux catégories.

```sql
SET @site_id = 'nord';
SET @sku = 'REF-00004';
SET @fonction_stock = NULL;
SOURCE database/mysql/rechercher-article.sql
```

Le premier résultat liste les allées affectées, y compris les affectations sans travée. Le second fournit les palettes en rack avec une quantité positive, les coordonnées de leur travée en mètres, leur côté et leur niveau. La compatibilité et le choix d’un itinéraire relèvent du moteur de préparation.

## Vérification

Restaurer le jeu de démonstration dans un schéma isolé dont le nom commence par `intracore_test_locs_`, puis lui appliquer la migration. Depuis la racine du dépôt, lancer le script avec Python 3.12 en utilisant le client et un profil MySQL autorisé sur cette copie.

```text
python database/mysql/tests/verifier_localisations.py --client chemin/mysql.exe --profil chemin/connexion.ini --base intracore_test_locs_copie
```
