# Proposal

## Why

L’export de démonstration se trouve sous `dist/` et échoue au deuxième import. Le schéma de l’atelier MySQL accepte aussi des affectations sur les axes principaux et des expéditions incohérentes avec l’état des commandes.

## What Changes

- Versionner les sources du jeu de démonstration et le générateur. Fournir un import vers un schéma nommé, avec refus avant écriture lorsque la cible contient déjà des objets.
- Réserver les affectations aux allées internes et rejeter le reclassement d’une allée déjà affectée en axe principal. Retirer la clé étrangère directe `travees.sku` vers `articles` après vérification de la chaîne de références via `localisations_articles`.
- Enregistrer l’expédition et le passage de la commande à `expediee` ensemble, avec refus pour une commande annulée ou à préparer.
- Inclure les allées internes sans travée dans `v_occupation_allees` et résoudre une seule installation MySQL pour le client et le serveur du lanceur Windows.

## Capabilities

### New Capabilities

- `mysql-workshop` couvre l’export et l’import de démonstration, l’expédition transactionnelle, l’occupation des allées et le démarrage de l’atelier sous Windows.

### Modified Capabilities

- `mysql-article-locations` ajoute la restriction aux allées internes et la vérification des reclassements. La spécification de référence est apportée par le changement `add-mysql-article-locations`.

## Impact

Le travail porte sur les scripts versionnés sous `database/mysql/`, la migration du schéma `intracore_travail` et les fichiers distribués sous `dist/IntraCore-BDD-Travail/`. Il s’appuie sur MySQL 8.4 et la migration `001-localisations-articles.sql`. L’archivage du changement précédent établira la spécification de référence avant l’archivage de cette extension.

Le raccordement du backend à MySQL, les opérations d’E/S asynchrones et le découpage de l’interface Rust relèvent de changements distincts du backend et du bureau.
