# vehicle-catalog Specification

## Purpose

Associer les identifiants de véhicules de la simulation à des fiches constructeur traçables et à des profils locaux configurables.

## Requirements

### Requirement: Expose traceable provisional vehicle profiles
Le backend SHALL lister deux profils de référence provisoires pour ECE 225 et ETV 216. Chaque profil SHALL indiquer son fabricant, sa désignation, sa configuration, son rôle dans la simulation et les sources des caractéristiques renseignées. Les mesures SHALL utiliser les unités SI explicites et les valeurs non documentées SHALL être absentes.

#### Scenario: Consulter une fiche de référence
- **GIVEN** la configuration de référence d’ECE 225 avec un empattement publié en millimètres
- **WHEN** la fiche est chargée par le catalogue
- **THEN** l’empattement est exprimé en mètres et le rapport identifie la source et la variante.

### Requirement: Validate model identities and local profiles
Le backend SHALL lire les profils supplémentaires d’un catalogue local v1. Il SHALL rejeter les identifiants en double, les valeurs non finies ou hors de leur domaine, et les cotes dépourvues de source. Les anciens identifiants des chariots de démonstration SHALL retrouver leur fiche provisoire sans modification de l’instantané.

#### Scenario: Ajout local et conflit de nom
- **GIVEN** un profil local documenté qui possède un nouvel identifiant
- **WHEN** le backend charge le catalogue
- **THEN** la liste contient le profil de référence et le profil local.
- **WHEN** le nouvel identifiant est remplacé par un identifiant de référence déjà présent
- **THEN** la lecture du catalogue signale le conflit et conserve les données du site.

### Requirement: Present vehicle model details in the desktop
Le bureau SHALL afficher les profils du catalogue, les cotes disponibles, la configuration documentée et leur provenance. Il SHALL signaler les cotes à préciser. Le catalogue de référence SHALL être disponible dans la distribution autonome Windows.

#### Scenario: Ouvrir le catalogue dans l’application autonome
- **GIVEN** une distribution Windows extraite dans un nouveau dossier
- **WHEN** l’utilisateur ouvre le catalogue et sélectionne ETV 216
- **THEN** le bureau affiche la fiche, son statut provisoire et le lien vers la source constructeur.
