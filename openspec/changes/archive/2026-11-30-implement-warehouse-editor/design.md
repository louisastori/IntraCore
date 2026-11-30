# Design

## Context

Le bureau expose déjà le périmètre métrique et les chariots du site. Le contrat `SiteLayout` ajoute un plan indépendant de l’instantané de flotte. [Spécification du plan](specs/warehouse-layout/spec.md)

## Decisions

- `GET` et `PUT /api/v1/sites/{site_id}/layout` lisent ou remplacent un document avec `schema_version`, `site_id` et `elements`. Les fichiers voisins de l’état des sites utilisent le même mécanisme d’écriture atomique.
- Une zone contient son identifiant, sa catégorie, la coordonnée du coin bas gauche et ses deux dimensions dans le repère du site. Le backend vérifie les bornes, avec une tolérance numérique de `1e-9` m sur la comparaison des bords. La validation des chevauchements et de la circulation relève des changements de géométrie.
- Le formulaire permet la saisie des valeurs en mètres et s’accompagne d’un aperçu immédiat sur le plan. Le client s’appuie sur le thread réseau existant pour lire et écrire le document. Le brouillon reste ouvert lorsque le backend refuse une modification.

## Risks / Trade-offs

- Le rectangle correspond aux zones du premier plan éditable. Le format versionné pourra évoluer si le plan réel exige d’autres polygones.
- Le fichier de plan est propre au site. La vérification lors du redimensionnement évite de rendre les zones enregistrées hors limites.
