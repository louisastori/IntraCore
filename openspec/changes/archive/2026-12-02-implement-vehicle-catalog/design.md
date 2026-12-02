# Design

## Context

L’instantané v1 associe `model_id` et un rôle de simulation à chaque chariot. Les identifiants historiques `model-1b-demo` et `model-5-demo` sont présents dans la démonstration et peuvent aussi exister dans des fichiers de site enregistrés.

## Goals / Non-Goals

**Objectifs.** Donner au backend et au bureau un catalogue stable de profils documentés, lisible avec le paquet Windows et extensible avec des configurations locales.

**Hors périmètre.** Modifier le contrat d’instantané, créer des véhicules, calculer une trajectoire, établir une catégorie réglementaire ou déduire une valeur constructeur absente.

## Decisions

### Décrire la configuration documentée

Un profil contient un identifiant unique, le fabricant, la désignation, la variante et le rôle de simulation. Il groupe les caractéristiques nominales en mètres, kilogrammes et mètres par seconde. La fiche peut renseigner la longueur totale, la largeur, l’empattement, le rayon de braquage, les porte-à-faux, la hauteur de levée et les limites de vitesse en charge et à vide. Associer les caractéristiques partagées à la source qui les documente et identifier les valeurs propres à une option ou à un état de charge. Employer des champs facultatifs pour les cotes absentes. Le rôle de simulation provient de la configuration IntraCore.

Chaque source indique la référence documentaire, la révision ou date, la page ou les lignes pertinentes et les options auxquelles les valeurs s’appliquent. Reporter une valeur de braquage transmise pour une seule configuration avec ce périmètre. Laisser les valeurs spécifiques à l’autre état de charge indéterminées tant qu’une fiche ne les précise pas.

### Livrer deux profils provisoires

- ECE 225 pour le rôle de prélèvement du MVP. Sélectionner la colonne ECE 225 et conserver les options relevées dans les notes du tableau. [Fiche technique ECE 2](https://media.prod.shop.jungheinrichcloud.com/PCMSS/en/8eff1330f571022916e5dd65d95299cb2f9cb719.pdf)
- ETV 216 pour le rôle de manutention en hauteur du MVP. Sélectionner la colonne ETV 216 et indiquer les conditions liées à la configuration et au mât. [Fiche technique ETV/ETM 2](https://media-live2.prod.scw.jungheinrichcloud.com/resource/blob/2620352/45614d69de3b6cca75a0369f6131392e/etm-v-2-sng-2021-specsheet-en-2026-11-pdf-data.pdf)

Les variantes sont référencées par identifiant propre. Résoudre les anciens identifiants de démonstration dans la lecture du catalogue. Un identifiant de modèle inconnu reste affichable dans la flotte et le bureau indique que sa fiche n’est pas disponible.

### Charger le catalogue et ses extensions

Placer le catalogue de référence dans `configuration/vehicles/jungheinrich/`. Vérifier version, identifiants, provenance et valeurs à chaque chargement. Charger une extension v1 facultative à côté du fichier d’état local et refuser les identifiants dupliqués entre profils et alias. Un fichier invalide retourne une erreur explicite sur le catalogue. Le bureau et les autres données du site restent accessibles.

Exposer `GET /api/v1/vehicle-models` et `GET /api/v1/vehicle-models/{model_id}`. Le bureau affiche la liste, la fiche et les champs à préciser. Le paquet Windows inclut les profils de référence et initialise la lecture depuis son propre dossier de données.

## Risks / Trade-offs

- Les éditions et options constructeur peuvent changer la géométrie. Les profils provisoires documentent leur configuration. Les mesures des chariots réels seront confirmées avant la simulation correspondante.
- Un profil avec des données facultatives manquantes peut être consulté. Le futur moteur de cinématique devra vérifier les paramètres dont il dépend avant d’utiliser ce profil.
