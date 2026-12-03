## ADDED Requirements

### Requirement: Discover and play traffic scenarios from the simulation selector
La page **Simuler une commande** SHALL proposer les scénarios de trafic du site actif dans **Scénario**, en plus des options de commande et de démonstration existantes. **Lancer** SHALL afficher le rejeu sous le sélecteur, avec **Rejouer**, **Lecture/Pause** et **Étape suivante**.

#### Scenario: Ouvrir un essai depuis le raccourci Windows
- **GIVEN** la distribution Windows est ouverte avec **Sites de test** et l’un des deux sites de trafic est actif, sans commande enregistrée
- **WHEN** l’utilisateur ouvre **Simuler une commande**, puis clique sur **Lancer**
- **THEN** le scénario du site est proposé et sélectionné par défaut et le plan s’anime dans la même page, avec le jaune pour les 1B, le violet pour les 5 et une alerte rouge pour le mouvement refusé.

#### Scenario: Examiner et rejouer le refus
- **GIVEN** le scénario **Arrêt avant collision** est lancé
- **WHEN** la lecture atteint le premier mouvement refusé
- **THEN** la lecture s’arrête avec la pose et l’alerte visibles, et **Rejouer** repart du premier pas de simulation.

#### Scenario: Changer de site pendant le calcul
- **GIVEN** un rejeu du site **Flotte simultanée** est en cours de chargement
- **WHEN** l’utilisateur sélectionne un autre site avant la réponse
- **THEN** la réponse ne remplace ni la sélection, ni le plan, ni l’alerte du nouveau site.

#### Scenario: Rejouer une commande dans le même écran
- **GIVEN** le site actif comporte des commandes enregistrées
- **WHEN** l’utilisateur sélectionne une de ses commandes ou la **Démonstration embarquée**
- **THEN** la lecture et les contrôles de rejeu existants restent utilisables. Sur un site qui ne possède ni commande ni scénario de trafic, la démonstration est proposée et le sélecteur n’affiche aucun scénario d’un autre site.
