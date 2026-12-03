-- Choisir un schéma cible avant l’import. Utiliser mysql en mode batch sans --force.
SET NAMES utf8mb4;
SET @atelier_verrou = CONCAT('intra:', SHA2(LOWER(@atelier_schema), 224));
SET @atelier_verrou_obtenu = GET_LOCK(@atelier_verrou, 30);
SET @atelier_import = CASE
    WHEN @atelier_schema IS NULL THEN 'IMPORT_REFUSE_SCHEMA_NON_SELECTIONNE'
    WHEN COALESCE(@atelier_verrou_obtenu, 0) <> 1 THEN 'IMPORT_REFUSE_VERROU_INDISPONIBLE'
    WHEN EXISTS (SELECT 1 FROM information_schema.tables WHERE BINARY table_schema = BINARY @atelier_schema)
      OR EXISTS (SELECT 1 FROM information_schema.routines WHERE BINARY routine_schema = BINARY @atelier_schema)
      OR EXISTS (SELECT 1 FROM information_schema.events WHERE BINARY event_schema = BINARY @atelier_schema)
      THEN 'IMPORT_REFUSE_SCHEMA_OCCUPE'
    ELSE 'DO 0'
END;
PREPARE atelier_import FROM @atelier_import;
EXECUTE atelier_import;
DEALLOCATE PREPARE atelier_import;
