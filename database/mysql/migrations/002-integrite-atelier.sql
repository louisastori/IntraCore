-- Appliquer après 001, pendant une pause des écritures.
SET SESSION foreign_key_checks = 1;

SELECT l.allee_id, l.sku
FROM localisations_articles AS l JOIN allees AS a ON a.id = l.allee_id
WHERE a.type_allee <> 'interne';

SELECT e.commande_id, c.etat
FROM expeditions AS e JOIN commandes AS c ON c.id = e.commande_id
WHERE c.etat <> 'expediee';

SELECT t.id AS travee_sans_affectation
FROM travees AS t LEFT JOIN localisations_articles AS l
    ON (l.allee_id, l.sku) = (t.allee_id, t.sku)
WHERE l.allee_id IS NULL;

SET @atelier_sql = IF(
    EXISTS (SELECT 1 FROM localisations_articles AS l JOIN allees AS a ON a.id = l.allee_id
            WHERE a.type_allee <> 'interne')
    OR EXISTS (SELECT 1 FROM expeditions AS e JOIN commandes AS c ON c.id = e.commande_id
              WHERE c.etat <> 'expediee')
    OR EXISTS (SELECT 1 FROM travees AS t LEFT JOIN localisations_articles AS l
                   ON (l.allee_id, l.sku) = (t.allee_id, t.sku) WHERE l.allee_id IS NULL),
    'MIGRATION_REFUSEE_LIGNES_INCOMPATIBLES',
    'DO 0'
);
PREPARE atelier_etape FROM @atelier_sql;
EXECUTE atelier_etape;
DEALLOCATE PREPARE atelier_etape;

SET @atelier_sql = IF(
    EXISTS (SELECT 1 FROM information_schema.statistics WHERE table_schema = DATABASE()
            AND table_name = 'allees' AND index_name = 'uq_allees_id_type'),
    'DO 0', 'ALTER TABLE allees ADD UNIQUE KEY uq_allees_id_type (id, type_allee)'
);
PREPARE atelier_etape FROM @atelier_sql;
EXECUTE atelier_etape;
DEALLOCATE PREPARE atelier_etape;

SET @atelier_sql = IF(
    EXISTS (SELECT 1 FROM information_schema.referential_constraints WHERE constraint_schema = DATABASE()
            AND table_name = 'localisations_articles' AND constraint_name = 'fk_localisations_allee_interne'),
    'DO 0',
    'ALTER TABLE localisations_articles
       ADD COLUMN type_allee ENUM(''principale'',''interne'') NOT NULL DEFAULT ''interne'',
       ADD CONSTRAINT ck_localisations_allee_interne CHECK (type_allee = ''interne''),
       ADD CONSTRAINT fk_localisations_allee_interne FOREIGN KEY (allee_id, type_allee)
           REFERENCES allees (id, type_allee),
       DROP FOREIGN KEY fk_localisations_allee'
);
PREPARE atelier_etape FROM @atelier_sql;
EXECUTE atelier_etape;
DEALLOCATE PREPARE atelier_etape;

-- Trouver la clé simple par sa définition, y compris si son nom a été personnalisé.
SET @atelier_fk = (
    SELECT constraint_name
    FROM information_schema.key_column_usage
    WHERE constraint_schema = DATABASE() AND table_name = 'travees'
      AND referenced_table_schema = DATABASE() AND referenced_table_name = 'articles'
    GROUP BY constraint_name
    HAVING COUNT(*) = 1 AND MIN(column_name) = 'sku' AND MIN(referenced_column_name) = 'sku'
    LIMIT 1
);
SET @atelier_sql = IF(
    @atelier_fk IS NOT NULL AND EXISTS (
        SELECT 1 FROM information_schema.referential_constraints WHERE constraint_schema = DATABASE()
          AND table_name = 'travees' AND constraint_name = 'fk_travees_localisation_article'
    ), CONCAT('ALTER TABLE travees DROP FOREIGN KEY `', REPLACE(@atelier_fk, '`', '``'), '`'), 'DO 0'
);
PREPARE atelier_etape FROM @atelier_sql;
EXECUTE atelier_etape;
DEALLOCATE PREPARE atelier_etape;

SET @atelier_sql = IF(
    EXISTS (SELECT 1 FROM information_schema.statistics WHERE table_schema = DATABASE()
            AND table_name = 'commandes' AND index_name = 'uq_commandes_id_etat'),
    'DO 0', 'ALTER TABLE commandes ADD UNIQUE KEY uq_commandes_id_etat (id, etat)'
);
PREPARE atelier_etape FROM @atelier_sql;
EXECUTE atelier_etape;
DEALLOCATE PREPARE atelier_etape;

SET @atelier_sql = IF(
    EXISTS (SELECT 1 FROM information_schema.referential_constraints WHERE constraint_schema = DATABASE()
            AND table_name = 'expeditions' AND constraint_name = 'fk_expeditions_commande_expediee'),
    'DO 0',
    'ALTER TABLE expeditions
       ADD COLUMN commande_etat ENUM(''a_preparer'',''en_preparation'',''expediee'',''annulee'')
           NOT NULL DEFAULT ''expediee'',
       ADD CONSTRAINT ck_expeditions_commande_expediee CHECK (commande_etat = ''expediee''),
       ADD CONSTRAINT fk_expeditions_commande_expediee FOREIGN KEY (commande_id, commande_etat)
           REFERENCES commandes (id, etat)'
);
PREPARE atelier_etape FROM @atelier_sql;
EXECUTE atelier_etape;
DEALLOCATE PREPARE atelier_etape;

DELIMITER $$
CREATE PROCEDURE IF NOT EXISTS expedier_commande(
    IN p_commande_id INT, IN p_filmee_a DATETIME, IN p_expediee_a DATETIME,
    IN p_reference_envoi VARCHAR(24)
)
SQL SECURITY INVOKER
BEGIN
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    START TRANSACTION;
    UPDATE commandes SET etat = 'expediee' WHERE id = p_commande_id AND etat = 'en_preparation';
    IF ROW_COUNT() <> 1 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'La commande doit etre en preparation.';
    END IF;
    INSERT INTO expeditions (commande_id, filmee_a, expediee_a, reference_envoi)
    VALUES (p_commande_id, p_filmee_a, p_expediee_a, p_reference_envoi);
    COMMIT;
END$$
DELIMITER ;

CREATE OR REPLACE VIEW v_occupation_allees AS
SELECT s.id AS site_id, s.nom AS site, a.code AS allee, COUNT(DISTINCT t.sku) AS nb_references,
       COUNT(e.id) AS emplacements, COUNT(p.id) AS emplacements_occupes,
       COUNT(CASE WHEN e.niveau = 0 THEN e.id END) AS emplacements_n0,
       COUNT(CASE WHEN e.niveau = 0 THEN p.id END) AS n0_occupes
FROM sites AS s
JOIN allees AS a ON a.site_id = s.id
LEFT JOIN travees AS t ON t.allee_id = a.id
LEFT JOIN emplacements AS e ON e.travee_id = t.id
LEFT JOIN palettes AS p ON p.emplacement_id = e.id
WHERE a.type_allee = 'interne'
GROUP BY s.id, s.nom, a.id, a.code;
