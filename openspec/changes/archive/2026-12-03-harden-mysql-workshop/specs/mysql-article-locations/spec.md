# Spec Delta

## MODIFIED Requirements

### Requirement: Record article assignments independently of stock

MySQL SHALL identifier chaque affectation par le couple `(allee_id, sku)` et vérifier que l’article existe et que l’allée est interne. Des travées distinctes SHALL pouvoir référencer la même affectation. Un article SHALL pouvoir être affecté à plusieurs allées internes, y compris sans travée. Une allée avec une affectation SHALL rester interne.

#### Scenario: Une référence affectée à plusieurs allées

- **GIVEN** la référence `REF-00004` et deux allées internes distinctes
- **WHEN** la référence est affectée aux deux allées et que deux travées de la première allée référencent cette affectation
- **THEN** la recherche retourne deux affectations, et les deux travées de la première allée gardent des identifiants distincts.

#### Scenario: Affectation dupliquée ou invalide

- **GIVEN** un couple allée et article déjà enregistré
- **WHEN** une insertion duplique ce couple, ou référence une allée ou un article inexistant
- **THEN** MySQL rejette l’insertion et conserve les affectations déjà enregistrées.

#### Scenario: Affectation vers un axe principal

- **GIVEN** une allée interne, un axe principal et un SKU affecté à l’allée interne
- **WHEN** une insertion ou une mise à jour tente d’affecter le SKU à l’axe principal
- **THEN** MySQL refuse l’écriture et conserve l’affectation existante.

#### Scenario: Reclassement d’une allée affectée

- **GIVEN** une allée interne affectée à un SKU, même en l’absence de travée
- **WHEN** une mise à jour tente de passer son type à `principale`
- **THEN** MySQL refuse le reclassement et conserve le type et l’affectation.
