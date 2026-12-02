# Proposal

## Why

Le plan de référence montre comment la réception et l’expédition encadrent les rangées de stockage et les couloirs qui les desservent. IntraCore doit pouvoir reproduire cette disposition à partir de cotes saisies et fournir les jonctions dont le futur graphe de navigation aura besoin.

## What Changes

- Saisir par site les axes principaux et les allées entre racks. Calculer leurs emprises rectangulaires, leurs deux voies virtuelles et les jonctions orthogonales à partir des coordonnées et largeurs fournies.
- Prévisualiser le réseau de circulation sur le plan, puis enregistrer sa configuration. Vérifier les emprises par rapport au bâtiment, aux travées et aux zones fixes.
- Afficher les axes principaux en rouge, les allées internes en anthracite, les racks en vert et la réception et l’expédition en bleu. Ajouter la station de filmage au plan sous forme de zone marquée d’une croix.
- Réserver le calcul d’itinéraires, les règles de priorité, le filmage simulé et les états dynamiques de supervision à leurs changements respectifs.

## Capabilities

### New Capabilities

- `warehouse-aisles` définit, calcule et conserve les couloirs et jonctions d’un site.

### Modified Capabilities

- `warehouse-layout` ajoute la station de filmage, adapte le rendu des zones du plan et protège les allées lors des modifications du site.
- `warehouse-racks` expose les travées en vert sur le plan et protège les allées lors des modifications de racks.

## Impact

- Réutilise le repère métrique, le plan v1, les empreintes des racks et le stockage local par site. Ajoute un contrat d’allées autonome et des contrôles partagés côté Python. Le bureau Rust saisit et affiche les résultats.
- Le plan fourni fixe la disposition du site de référence. Les dimensions en mètres du bâtiment, des zones, des racks et des allées, ainsi que l’emprise de la station de filmage, restent à renseigner pour obtenir une reproduction à l’échelle.
