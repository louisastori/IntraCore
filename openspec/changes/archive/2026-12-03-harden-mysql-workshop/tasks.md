# Tasks

## 1. Export et import

- [x] 1.1 Écrire les essais de génération à partir de sources versionnées et d’import dans un schéma nommé. Reproduire sur une copie l’échec du deuxième import et préparer la comparaison des données avant et après le refus.
- [x] 1.2 Versionner les sources fictives et le générateur. Comparer les SHA-256 de deux sorties indépendantes et comparer les données importées à celles du jeu initial.
- [x] 1.3 Fournir l’importeur et documenter le choix du schéma. Tester une cible absente, une cible vierge, une cible occupée et deux imports concurrents sur le même schéma. Comparer les définitions et les données de la cible occupée avant et après le refus.

## 2. Intégrité et occupation

- [x] 2.1 Écrire les essais SQL de rejet d’une affectation sur un axe principal et de reclassement d’une allée affectée. Ajouter les contraintes, puis vérifier l’intégrité des références des travées après retrait de la clé étrangère redondante.
- [x] 2.2 Écrire les essais d’expédition réussie, de double appel, de commande annulée ou à préparer, de changement d’état après expédition et de retour arrière après un échec d’insertion. Ajouter l’opération transactionnelle et les contraintes, puis documenter les tests MySQL.
- [x] 2.3 Ajouter et tester une allée interne sans travée sur une copie. Actualiser `v_occupation_allees` et vérifier la ligne à zéro, l’exclusion des axes principaux et les compteurs d’une allée occupée.

## 3. Lanceur et livraison

- [x] 3.1 Préparer les essais Windows avec un dossier dont le nom contient un autre correctif MySQL et un dossier incomplet. Versionner le lanceur et vérifier la résolution commune du client, du serveur et de son `basedir`, ainsi que les messages d’erreur.
- [x] 3.2 Sauvegarder et migrer la base de travail après validation sur une copie. Générer l’export sous `dist/`, le réimporter dans un schéma de test nommé et vérifier les données, le stock et le démarrage du lanceur sur Windows.
- [x] 3.3 Exécuter `openspec validate harden-mysql-workshop --strict` et `git diff --check`. Rejouer les commandes documentées et consigner les essais effectués et l’emplacement de la sauvegarde.

## Vérification locale

- Sauvegarde avant migration dans `%LOCALAPPDATA%/IntraCore/mysql-atelier/sauvegardes/atelier-20261203-061357/intracore_travail-avant-atelier.sql`. Les données d’origine des 14 tables sont identiques avant et après la migration. Les 1 500 affectations et les 4 099 expéditions sont conservées.
- Les quatre essais MySQL passent, ainsi que le test de localisation antérieur sur la sauvegarde migrée. La migration 002 a été relancée sur la copie et refuse une affectation existante sur un axe principal avant d’écrire le schéma.
- L’export livré se réimporte en mode batch dans un schéma distinct, conserve les données du jeu fictif précédent et refuse un second import sur la même cible. Le générateur produit deux fichiers identiques à partir des sources versionnables.
- Le lanceur a démarré puis retrouvé un serveur MySQL isolé avec le `basedir` résolu. Le lanceur distribué a ouvert `intracore_travail` avec MySQL 8.4.13. Les essais de résolution Windows et de composants manquants passent.
- La validation stricte OpenSpec, le contrôle Git des espaces, Ruff et Mypy passent.

## Workflow follow-up

- Archiver ce changement après la validation de l’utilisateur, puis créer un commit propre au changement. Établir la spécification de référence `mysql-article-locations` par l’archivage de `add-mysql-article-locations` avant d’y intégrer cette modification.
