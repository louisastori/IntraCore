# mobile-arm-coordination Specification

## Purpose
Utiliser la pose validée du 1B arrêté pour effectuer un prélèvement depuis le bon côté de l’allée.

## Requirements

### Requirement: Pick from a stopped vehicle in the correct lane and side
Le backend SHALL vérifier l’identité de session contrôlée, le pas courant, la pose à l’arrêt et la voie interne adjacente. Il SHALL calculer le point de prise en repère chariot à partir de la palette et valider le côté demandé.

#### Scenario: Prélèvement conseillé à gauche
- **GIVEN** un 1B immobilisé dans la voie côté rack, avec le N0 à gauche
- **WHEN** la demande du pas courant indique gauche
- **THEN** l’API calcule la prise et enregistre une unité si les cibles sont atteignables.

### Requirement: Reject movement, wrong side or stale tick before stock mutation
Le prélèvement coordonné SHALL être refusé avant tout décompte si le chariot s’est déplacé au dernier pas, si le côté est incorrect ou si le pas a changé.

#### Scenario: Le chariot a avancé
- **GIVEN** une demande préparée sur une ancienne pose
- **WHEN** la simulation avance avant l’exécution
- **THEN** l’unité reste sur sa palette.
