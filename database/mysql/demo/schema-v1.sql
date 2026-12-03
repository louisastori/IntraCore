CREATE TABLE sites (
    id VARCHAR(16) PRIMARY KEY,
    nom VARCHAR(100) NOT NULL,
    longueur_m DECIMAL(8,3) NOT NULL CHECK (longueur_m > 0),
    largeur_m DECIMAL(8,3) NOT NULL CHECK (largeur_m > 0),
    hauteur_m DECIMAL(8,3) NOT NULL CHECK (hauteur_m > 0)
) ENGINE=InnoDB DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE TABLE zones (
    site_id VARCHAR(16) NOT NULL,
    code VARCHAR(32) NOT NULL,
    fonction ENUM('reception','expedition','stockage','filmage','obstacle') NOT NULL,
    x_m DECIMAL(8,3) NOT NULL CHECK (x_m >= 0),
    y_m DECIMAL(8,3) NOT NULL CHECK (y_m >= 0),
    longueur_m DECIMAL(8,3) NOT NULL CHECK (longueur_m > 0),
    largeur_m DECIMAL(8,3) NOT NULL CHECK (largeur_m > 0),
    PRIMARY KEY (site_id, code),
    FOREIGN KEY (site_id) REFERENCES sites (id)
) ENGINE=InnoDB DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE TABLE allees (
    id INT PRIMARY KEY,
    site_id VARCHAR(16) NOT NULL,
    code VARCHAR(24) NOT NULL,
    type_allee ENUM('principale','interne') NOT NULL,
    debut_x_m DECIMAL(8,3) NOT NULL,
    debut_y_m DECIMAL(8,3) NOT NULL,
    fin_x_m DECIMAL(8,3) NOT NULL,
    fin_y_m DECIMAL(8,3) NOT NULL,
    largeur_m DECIMAL(6,3) NOT NULL CHECK (largeur_m > 0),
    sens_1b ENUM('aller','retour') NULL,
    UNIQUE (site_id, code),
    UNIQUE (id, site_id),
    FOREIGN KEY (site_id) REFERENCES sites (id)
) ENGINE=InnoDB DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE TABLE articles (
    sku VARCHAR(24) PRIMARY KEY,
    designation VARCHAR(120) NOT NULL,
    famille VARCHAR(32) NOT NULL,
    longueur_m DECIMAL(8,3) NOT NULL CHECK (longueur_m > 0),
    largeur_m DECIMAL(8,3) NOT NULL CHECK (largeur_m > 0),
    hauteur_m DECIMAL(8,3) NOT NULL CHECK (hauteur_m > 0),
    masse_kg DECIMAL(8,3) NOT NULL CHECK (masse_kg > 0),
    orientation ENUM('verticale','libre') NOT NULL,
    charge_dessus_kg DECIMAL(8,3) NULL CHECK (charge_dessus_kg >= 0),
    INDEX ix_articles_famille (famille, sku)
) ENGINE=InnoDB DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE TABLE localisations_articles (
    allee_id INT NOT NULL,
    sku VARCHAR(24) NOT NULL,
    PRIMARY KEY (allee_id, sku),
    KEY ix_localisation_sku (sku, allee_id),
    CONSTRAINT fk_localisations_allee FOREIGN KEY (allee_id) REFERENCES allees (id),
    CONSTRAINT fk_localisations_article FOREIGN KEY (sku) REFERENCES articles (sku)
) ENGINE=InnoDB DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE TABLE travees (
    id INT PRIMARY KEY,
    site_id VARCHAR(16) NOT NULL,
    allee_id INT NOT NULL,
    code VARCHAR(64) NOT NULL,
    cote ENUM('nord','sud') NOT NULL,
    sku VARCHAR(24) NOT NULL,
    x_m DECIMAL(8,3) NOT NULL,
    y_m DECIMAL(8,3) NOT NULL,
    longueur_m DECIMAL(8,3) NOT NULL CHECK (longueur_m > 0),
    largeur_m DECIMAL(8,3) NOT NULL CHECK (largeur_m > 0),
    UNIQUE (site_id, code),
    UNIQUE (id, site_id, sku),
    FOREIGN KEY (allee_id, site_id) REFERENCES allees (id, site_id),
    FOREIGN KEY (sku) REFERENCES articles (sku)
) ENGINE=InnoDB DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE TABLE emplacements (
    id INT PRIMARY KEY,
    travee_id INT NOT NULL,
    site_id VARCHAR(16) NOT NULL,
    sku VARCHAR(24) NOT NULL,
    niveau TINYINT UNSIGNED NOT NULL,
    fonction ENUM('prelevement','reserve') NOT NULL,
    hauteur_m DECIMAL(8,3) NOT NULL CHECK (hauteur_m >= 0),
    CHECK ((niveau = 0 AND fonction = 'prelevement') OR (niveau > 0 AND fonction = 'reserve')),
    UNIQUE (travee_id, niveau),
    UNIQUE (id, site_id, sku),
    FOREIGN KEY (travee_id, site_id, sku) REFERENCES travees (id, site_id, sku)
) ENGINE=InnoDB DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE TABLE chariots (
    id VARCHAR(24) PRIMARY KEY,
    site_id VARCHAR(16) NOT NULL,
    categorie ENUM('1B','5') NOT NULL,
    modele VARCHAR(32) NOT NULL,
    UNIQUE (id, site_id),
    FOREIGN KEY (site_id) REFERENCES sites (id)
) ENGINE=InnoDB DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE TABLE palettes (
    id INT PRIMARY KEY,
    site_id VARCHAR(16) NOT NULL,
    sku VARCHAR(24) NOT NULL,
    emplacement_id INT NULL,
    etat ENUM('en_reception','en_rack','videe') NOT NULL,
    quantite_initiale INT UNSIGNED NOT NULL CHECK (quantite_initiale > 0),
    quantite_actuelle INT UNSIGNED NOT NULL,
    longueur_m DECIMAL(6,3) NOT NULL CHECK (longueur_m > 0),
    largeur_m DECIMAL(6,3) NOT NULL CHECK (largeur_m > 0),
    hauteur_m DECIMAL(6,3) NOT NULL CHECK (hauteur_m > 0),
    recue_a DATETIME NOT NULL,
    CHECK (quantite_actuelle <= quantite_initiale),
    CHECK (
        (etat = 'en_reception' AND emplacement_id IS NULL AND quantite_actuelle > 0)
        OR (etat = 'en_rack' AND emplacement_id IS NOT NULL AND quantite_actuelle > 0)
        OR (etat = 'videe' AND emplacement_id IS NULL AND quantite_actuelle = 0)
    ),
    UNIQUE (emplacement_id),
    UNIQUE (id, site_id, sku),
    INDEX ix_palettes_stock (site_id, sku, etat),
    FOREIGN KEY (site_id) REFERENCES sites (id),
    FOREIGN KEY (sku) REFERENCES articles (sku),
    FOREIGN KEY (emplacement_id, site_id, sku) REFERENCES emplacements (id, site_id, sku)
) ENGINE=InnoDB DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE TABLE magasins (
    id INT PRIMARY KEY,
    site_id VARCHAR(16) NOT NULL,
    nom VARCHAR(100) NOT NULL,
    secteur VARCHAR(32) NOT NULL,
    UNIQUE (id, site_id),
    FOREIGN KEY (site_id) REFERENCES sites (id)
) ENGINE=InnoDB DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE TABLE commandes (
    id INT PRIMARY KEY,
    site_id VARCHAR(16) NOT NULL,
    magasin_id INT NOT NULL,
    recue_a DATETIME NOT NULL,
    etat ENUM('a_preparer','en_preparation','expediee','annulee') NOT NULL,
    UNIQUE (id, site_id),
    INDEX ix_commandes_file (site_id, etat, recue_a),
    FOREIGN KEY (magasin_id, site_id) REFERENCES magasins (id, site_id)
) ENGINE=InnoDB DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE TABLE lignes_commande (
    id INT PRIMARY KEY,
    commande_id INT NOT NULL,
    site_id VARCHAR(16) NOT NULL,
    sku VARCHAR(24) NOT NULL,
    quantite SMALLINT UNSIGNED NOT NULL CHECK (quantite > 0),
    UNIQUE (commande_id, sku),
    UNIQUE (id, site_id, sku),
    INDEX ix_lignes_article (site_id, sku),
    FOREIGN KEY (commande_id, site_id) REFERENCES commandes (id, site_id),
    FOREIGN KEY (sku) REFERENCES articles (sku)
) ENGINE=InnoDB DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE TABLE mouvements_stock (
    id BIGINT PRIMARY KEY,
    palette_id INT NOT NULL,
    site_id VARCHAR(16) NOT NULL,
    sku VARCHAR(24) NOT NULL,
    effectue_a DATETIME NOT NULL,
    operation ENUM('reception','rangement_reserve','reapprovisionnement_n0','prelevement','retrait_palette_vide') NOT NULL,
    delta_unites INT NOT NULL,
    emplacement_depart INT NULL,
    emplacement_arrivee INT NULL,
    chariot_id VARCHAR(24) NULL,
    ligne_commande_id INT NULL,
    CHECK (
        (operation = 'reception' AND delta_unites > 0 AND emplacement_depart IS NULL AND emplacement_arrivee IS NULL AND ligne_commande_id IS NULL)
        OR (operation = 'rangement_reserve' AND delta_unites = 0 AND emplacement_depart IS NULL AND emplacement_arrivee IS NOT NULL AND ligne_commande_id IS NULL)
        OR (operation = 'reapprovisionnement_n0' AND delta_unites = 0 AND emplacement_depart IS NOT NULL AND emplacement_arrivee IS NOT NULL AND ligne_commande_id IS NULL)
        OR (operation = 'prelevement' AND delta_unites < 0 AND emplacement_depart IS NOT NULL AND emplacement_arrivee IS NULL AND ligne_commande_id IS NOT NULL)
        OR (operation = 'retrait_palette_vide' AND delta_unites = 0 AND emplacement_depart IS NOT NULL AND emplacement_arrivee IS NULL AND ligne_commande_id IS NULL)
    ),
    INDEX ix_mouvements_historique (site_id, effectue_a),
    INDEX ix_mouvements_ligne (ligne_commande_id),
    FOREIGN KEY (palette_id, site_id, sku) REFERENCES palettes (id, site_id, sku),
    FOREIGN KEY (emplacement_depart, site_id, sku) REFERENCES emplacements (id, site_id, sku),
    FOREIGN KEY (emplacement_arrivee, site_id, sku) REFERENCES emplacements (id, site_id, sku),
    FOREIGN KEY (chariot_id, site_id) REFERENCES chariots (id, site_id),
    FOREIGN KEY (ligne_commande_id, site_id, sku) REFERENCES lignes_commande (id, site_id, sku)
) ENGINE=InnoDB DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE TABLE expeditions (
    commande_id INT PRIMARY KEY,
    filmee_a DATETIME NOT NULL,
    expediee_a DATETIME NOT NULL,
    reference_envoi VARCHAR(24) NOT NULL UNIQUE,
    CHECK (expediee_a >= filmee_a),
    INDEX ix_expeditions_date (expediee_a),
    FOREIGN KEY (commande_id) REFERENCES commandes (id)
) ENGINE=InnoDB DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE VIEW v_occupation_allees AS
SELECT s.id AS site_id, s.nom AS site, a.code AS allee, COUNT(DISTINCT t.sku) AS nb_references,
       COUNT(e.id) AS emplacements, COUNT(p.id) AS emplacements_occupes,
       SUM(e.niveau = 0) AS emplacements_n0,
       SUM(e.niveau = 0 AND p.id IS NOT NULL) AS n0_occupes
FROM sites s
JOIN allees a ON a.site_id = s.id
JOIN travees t ON t.allee_id = a.id
JOIN emplacements e ON e.travee_id = t.id
LEFT JOIN palettes p ON p.emplacement_id = e.id
GROUP BY s.id, s.nom, a.id, a.code;

CREATE VIEW v_stock_site_article AS
SELECT r.site_id, r.sku, a.designation, a.famille,
       SUM(CASE WHEN e.niveau = 0 THEN p.quantite_actuelle ELSE 0 END) AS unites_n0,
       SUM(CASE WHEN e.niveau > 0 THEN p.quantite_actuelle ELSE 0 END) AS unites_reserve,
       SUM(CASE WHEN p.etat = 'en_reception' THEN p.quantite_actuelle ELSE 0 END) AS unites_reception,
       COALESCE(SUM(p.quantite_actuelle), 0) AS unites_totales
FROM (
    SELECT site_id, sku FROM travees
    UNION
    SELECT site_id, sku FROM palettes
) r
JOIN articles a ON a.sku = r.sku
LEFT JOIN palettes p ON p.site_id = r.site_id AND p.sku = r.sku
LEFT JOIN emplacements e ON e.id = p.emplacement_id
GROUP BY r.site_id, r.sku, a.designation, a.famille;

CREATE VIEW v_suivi_commandes AS
SELECT c.id AS commande_id, c.site_id, g.nom AS magasin, c.recue_a, c.etat,
       COUNT(*) AS nb_lignes, SUM(l.quantite) AS unites_demandees,
       SUM(COALESCE(m.unites, 0)) AS unites_prelevees,
       SUM(l.quantite - COALESCE(m.unites, 0)) AS unites_restantes,
       e.filmee_a, e.expediee_a
FROM commandes c
JOIN magasins g ON g.id = c.magasin_id
JOIN lignes_commande l ON l.commande_id = c.id
LEFT JOIN (
    SELECT ligne_commande_id, -SUM(delta_unites) AS unites
    FROM mouvements_stock WHERE operation = 'prelevement' GROUP BY ligne_commande_id
) m ON m.ligne_commande_id = l.id
LEFT JOIN expeditions e ON e.commande_id = c.id
GROUP BY c.id, c.site_id, g.nom, c.recue_a, c.etat, e.filmee_a, e.expediee_a;
