-- Exécuter sur le schéma MySQL 8.4 de travail pendant une pause des écritures.
SET SESSION foreign_key_checks = 1;

CREATE TABLE IF NOT EXISTS localisations_articles (
    allee_id INT NOT NULL,
    sku VARCHAR(24) NOT NULL,
    PRIMARY KEY (allee_id, sku),
    KEY ix_localisation_sku (sku, allee_id),
    CONSTRAINT fk_localisations_allee FOREIGN KEY (allee_id) REFERENCES allees (id),
    CONSTRAINT fk_localisations_article FOREIGN KEY (sku) REFERENCES articles (sku)
) ENGINE=InnoDB DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

INSERT INTO localisations_articles (allee_id, sku)
SELECT DISTINCT t.allee_id, t.sku
FROM travees AS t
LEFT JOIN localisations_articles AS l
    ON l.allee_id = t.allee_id AND l.sku = t.sku
WHERE l.allee_id IS NULL;

-- À la relance, conserver la contrainte déjà installée.
SET @ajout_fk_localisation = IF(
    EXISTS (
        SELECT 1
        FROM information_schema.referential_constraints
        WHERE constraint_schema = DATABASE()
          AND table_name = 'travees'
          AND constraint_name = 'fk_travees_localisation_article'
    ),
    'DO 0',
    'ALTER TABLE travees ADD CONSTRAINT fk_travees_localisation_article
       FOREIGN KEY (allee_id, sku) REFERENCES localisations_articles (allee_id, sku)'
);
PREPARE ajout_fk_localisation FROM @ajout_fk_localisation;
EXECUTE ajout_fk_localisation;
DEALLOCATE PREPARE ajout_fk_localisation;
