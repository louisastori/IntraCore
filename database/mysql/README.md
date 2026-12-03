# Base MySQL de travail IntraCore

La base de démonstration `intracore_travail` utilise MySQL 8.4. Sur Windows, ouvrir `database/mysql/Ouvrir-MySQL.cmd` ou le lanceur distribué dans `dist/IntraCore-BDD-Travail/`. Le lanceur retrouve l’installation locale dans `%LOCALAPPDATA%/IntraCore/mysql-atelier`. Pour sélectionner une autre installation MySQL 8.4, définir `INTRACORE_MYSQL_HOME` sur le dossier qui contient `bin/mysql.exe` et `bin/mysqld.exe`. Le serveur et le client utilisent ce même dossier.

## Régénérer et importer la démonstration

Depuis la racine du dépôt, générer l’export avec Python 3.12. Le dossier `demo/` fournit le schéma initial et un lot compressé qui contient uniquement les données fictives. Les migrations versionnées complètent le schéma lors de l’import.

```powershell
python database/mysql/atelier.py generer
Get-FileHash -Algorithm SHA256 dist/IntraCore-BDD-Travail/IntraCore-MySQL.sql
```

Choisir un nom explicite pour le schéma à initialiser. Renseigner un profil MySQL local qui a les droits de créer et de vérifier les objets de ce schéma. Les identifiants restent dans le fichier de profil.

```powershell
python database/mysql/atelier.py importer --schema intracore_essai --client chemin/mysql.exe --profil chemin/profil-local.ini
```

L’import accepte un schéma absent ou vierge. Une table, une vue, une routine ou un événement déjà présent entraîne un refus avant écriture. Pour utiliser le fichier SQL directement, sélectionner d’abord le schéma vierge et exécuter le fichier en mode batch avec `mysql` et arrêt à la première erreur. Après un incident pendant l’import, choisir un autre schéma vierge pour réessayer.

## Migration des affectations existantes

Sauvegarder la base et restaurer cette sauvegarde dans un schéma de test. Pendant la migration, mettre en pause les écritures sur la base choisie. Depuis la console `mysql`, ouverte dans le répertoire racine du dépôt, exécuter les commandes suivantes en sélectionnant d’abord le schéma à migrer.

```sql
USE intracore_travail;
SOURCE database/mysql/migrations/001-localisations-articles.sql
```

La migration 001 remplit `localisations_articles` à partir des travées et ajoute leur clé étrangère composite. La migration 002 contrôle les affectations et les expéditions, puis ajoute les contraintes et la nouvelle vue. Exécuter 002 en mode batch avec arrêt à la première erreur. Si une ligne est incompatible, le contrôle préalable affiche son identifiant et arrête la migration avant les modifications du schéma.

Pour ajouter une nouvelle travée, enregistrer d’abord le couple `allee_id` et `sku` dans une allée interne. Utiliser des listes de colonnes lors des insertions. La vue `v_occupation_allees` retourne aussi les allées internes vides avec des compteurs à zéro.

## Expédier une commande

Appeler `expedier_commande(id, filmee_a, expediee_a, reference_envoi)` en dehors d’une transaction déjà ouverte. La procédure accepte une commande `en_preparation`, enregistre l’expédition et passe l’état à `expediee` au sein d’une transaction. Si l’expédition échoue, l’état de la commande est conservé.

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
python database/mysql/tests/verifier_atelier.py --client chemin/mysql.exe --profil chemin/profil-local.ini
powershell -NoProfile -File database/mysql/tests/verifier-lanceur.ps1 -InstallationMysql chemin/mysql
```

Les essais de l’atelier créent et suppriment leurs propres schémas de vérification. Le profil de test doit disposer des droits correspondants.
