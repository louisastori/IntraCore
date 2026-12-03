-- Paramètres de session : @site_id, @sku et @fonction_stock.
-- Affectations, y compris les allées qui n’ont pas encore de travée pour cet article.
SELECT a.id AS allee_id, a.code AS allee
FROM localisations_articles AS l
JOIN allees AS a ON a.id = l.allee_id
WHERE l.sku = @sku AND a.site_id = @site_id
ORDER BY a.code, a.id;

-- Palettes disponibles. @fonction_stock vaut 'prelevement', 'reserve' ou NULL.
SELECT a.id AS allee_id, a.code AS allee, t.id AS travee_id, t.code AS travee,
       t.cote, t.x_m, t.y_m, e.id AS emplacement_id, e.niveau, e.fonction,
       p.id AS palette_id, p.quantite_actuelle AS unites
FROM localisations_articles AS l
JOIN allees AS a ON a.id = l.allee_id
JOIN travees AS t ON t.allee_id = l.allee_id AND t.sku = l.sku
JOIN emplacements AS e ON e.travee_id = t.id
JOIN palettes AS p ON p.emplacement_id = e.id
WHERE l.sku = @sku AND a.site_id = @site_id
  AND p.etat = 'en_rack' AND p.quantite_actuelle > 0
  AND (@fonction_stock IS NULL OR e.fonction = @fonction_stock)
ORDER BY a.code, t.code, e.niveau, p.id;
