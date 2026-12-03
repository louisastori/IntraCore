## ADDED Requirements

### Requirement: Replay configured traffic scenarios in isolation
Le backend SHALL lister les scénarios de trafic du site et calculer un rejeu borné à partir de ses poses enregistrées. Chaque pas SHALL exposer les poses, les trajets acceptés ou refusés et les alertes comme en supervision. Le rejeu SHALL préserver les fichiers et toute session de supervision active.

#### Scenario: Quatre chariots avancent au même pas
- **GIVEN** le site d’essai **Flotte simultanée** avec deux chariots 1B et deux chariots 5 dans des allées distinctes
- **WHEN** le scénario est lancé
- **THEN** le rejeu contient une pose initiale et 48 pas de 250 ms, et chacun des quatre chariots change de position à chaque pas sur un trajet accepté sans alerte.

#### Scenario: Le chariot s’arrête en approchant d’un obstacle
- **GIVEN** le site d’essai **Arrêt avant collision** avec un 1B à distance d’un obstacle sur sa trajectoire
- **WHEN** le scénario est lancé
- **THEN** le rejeu présente d’abord au moins un pas accepté suivi d’un trajet refusé, se termine au premier refus et conserve au dernier pas la pose du pas précédent avec une alerte identifiant le chariot et l’obstacle.

#### Scenario: Rejeu demandé en présence d’une session active
- **GIVEN** une session de supervision active sur un site d’essai
- **WHEN** l’utilisateur calcule deux fois le même scénario à partir de la même configuration enregistrée
- **THEN** les deux rejeux sont identiques et la session active conserve son identifiant, son pas et ses poses.

#### Scenario: Scénario absent pour le site
- **GIVEN** un site existant sans scénario de trafic configuré
- **WHEN** le client demande la liste, puis essaie d’exécuter un identifiant de scénario
- **THEN** la liste est vide et la demande d’exécution renvoie HTTP 404.
