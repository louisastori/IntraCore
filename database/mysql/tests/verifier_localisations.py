"""Vérifie les affectations sur une copie de la base MySQL de démonstration."""

import argparse
import subprocess
from pathlib import Path

DOSSIER_SQL = Path(__file__).resolve().parents[1]
SKU = "TEST-LOC-MULTI"
CREER_ARTICLE = f"""
INSERT INTO articles VALUES ('{SKU}', 'Article de test', 'test', 0.1, 0.1, 0.1, 1, 'libre', NULL);
"""
CREER_TRAVEE = f"""
INSERT INTO travees VALUES (990001,'nord',3,'test-localisation-1','nord','{SKU}',15,8,2.4,0.9);
"""


class MySQL:
    def __init__(self, client: Path, profil: Path, base: str) -> None:
        self.commande = [
            str(client),
            f"--defaults-file={profil}",
            f"--database={base}",
            "--default-character-set=utf8mb4",
            "--batch",
            "--skip-column-names",
        ]

    def executer(self, sql: str, erreur: int | None = None) -> str:
        resultat = subprocess.run(
            self.commande, input=sql, encoding="utf-8", capture_output=True, check=False
        )
        if erreur is not None:
            if resultat.returncode == 0 or f"ERROR {erreur} " not in resultat.stderr:
                raise AssertionError(
                    f"Erreur MySQL attendue {erreur}. {resultat.stderr}"
                )
        elif resultat.returncode != 0:
            raise RuntimeError(resultat.stderr.strip())
        return resultat.stdout.strip()


def verifier(obtenu: str, attendu: str) -> None:
    if obtenu != attendu:
        raise AssertionError(f"Résultat attendu {attendu!r}, obtenu {obtenu!r}")


def verifier_migration(mysql: MySQL) -> None:
    verifier(
        mysql.executer("""
SELECT COUNT(*) FROM travees t
LEFT JOIN localisations_articles l ON (l.allee_id, l.sku) = (t.allee_id, t.sku)
WHERE l.allee_id IS NULL;
"""),
        "0",
    )
    verifier(
        mysql.executer("""
SELECT index_name, GROUP_CONCAT(column_name ORDER BY seq_in_index)
FROM information_schema.statistics
WHERE table_schema = DATABASE() AND table_name = 'localisations_articles'
  AND index_name IN ('PRIMARY', 'ix_localisation_sku')
GROUP BY index_name ORDER BY index_name;
"""),
        "ix_localisation_sku\tsku,allee_id\nPRIMARY\tallee_id,sku",
    )
    verifier(
        mysql.executer("""
SELECT column_name, referenced_column_name
FROM information_schema.key_column_usage
WHERE constraint_schema = DATABASE() AND table_name = 'travees'
  AND constraint_name = 'fk_travees_localisation_article'
  AND referenced_table_name = 'localisations_articles'
ORDER BY ordinal_position;
"""),
        "allee_id\tallee_id\nsku\tsku",
    )
    migration = (DOSSIER_SQL / "migrations/001-localisations-articles.sql").read_text(
        encoding="utf-8"
    )
    nombre = mysql.executer("SELECT COUNT(*) FROM localisations_articles;")
    verifier(
        mysql.executer(f"""
{CREER_ARTICLE}
INSERT INTO localisations_articles (allee_id,sku) VALUES (3,'{SKU}');
{migration}
SELECT COUNT(*) FROM localisations_articles WHERE allee_id = 3 AND sku = '{SKU}';
SELECT COUNT(*) FROM localisations_articles;
DELETE FROM localisations_articles WHERE allee_id = 3 AND sku = '{SKU}';
DELETE FROM articles WHERE sku = '{SKU}';
"""),
        f"1\n{int(nombre) + 1}",
    )


def verifier_contraintes(mysql: MySQL) -> None:
    affectation = (
        f"INSERT INTO localisations_articles (allee_id,sku) VALUES (3,'{SKU}');"
    )
    preparation = f"START TRANSACTION;\n{CREER_ARTICLE}\n{affectation}"
    verifier(
        mysql.executer(f"""
{preparation}
INSERT INTO localisations_articles (allee_id,sku) VALUES (4,'{SKU}');
{CREER_TRAVEE}
INSERT INTO travees VALUES (990002,'nord',3,'test-localisation-2','sud','{SKU}',18,11,2.4,0.9);
SELECT COUNT(*) FROM localisations_articles WHERE sku = '{SKU}';
SELECT COUNT(*) FROM travees WHERE allee_id = 3 AND sku = '{SKU}';
ROLLBACK;
"""),
        "2\n2",
    )
    refus = [
        (affectation, 1062),
        (
            f"INSERT INTO localisations_articles (allee_id,sku) VALUES (990001,'{SKU}');",
            1452,
        ),
        (
            "INSERT INTO localisations_articles (allee_id,sku) VALUES (3,'SKU-INCONNU');",
            1452,
        ),
        (CREER_TRAVEE.replace(",3,", ",4,"), 1452),
        (CREER_TRAVEE.replace("'nord',3,", "'centre',3,"), 1452),
        (f"{CREER_TRAVEE}\nUPDATE travees SET allee_id = 4 WHERE id = 990001;", 1452),
        (
            f"{CREER_TRAVEE}\nDELETE FROM localisations_articles WHERE sku = '{SKU}';",
            1451,
        ),
    ]
    for sql, erreur in refus:
        mysql.executer(f"{preparation}\n{sql}\nROLLBACK;", erreur=erreur)


def verifier_recherche(mysql: MySQL) -> None:
    preparation = f"""
START TRANSACTION;
{CREER_ARTICLE}
INSERT INTO localisations_articles (allee_id,sku) VALUES (3,'{SKU}'), (4,'{SKU}'), (5,'{SKU}'), (9,'{SKU}');
{CREER_TRAVEE}
INSERT INTO travees VALUES
    (990002,'nord',4,'test-localisation-2','sud','{SKU}',25,11,2.4,0.9),
    (990003,'centre',9,'test-localisation-3','nord','{SKU}',15,8,2.4,0.9);
INSERT INTO emplacements VALUES
    (990001,990001,'nord','{SKU}',0,'prelevement',0),
    (990002,990002,'nord','{SKU}',0,'prelevement',0),
    (990003,990002,'nord','{SKU}',1,'reserve',1.8),
    (990004,990003,'centre','{SKU}',0,'prelevement',0);
INSERT INTO palettes VALUES
    (990001,'nord','{SKU}',990001,'en_rack',21,12,1.2,0.8,1,'2026-01-01'),
    (990002,'nord','{SKU}',990003,'en_rack',33,33,1.2,0.8,1,'2026-01-01'),
    (990003,'nord','{SKU}',NULL,'en_reception',14,14,1.2,0.8,1,'2026-01-01'),
    (990004,'centre','{SKU}',990004,'en_rack',50,50,1.2,0.8,1,'2026-01-01');
SET @site_id = 'nord';
SET @sku = '{SKU}';
"""
    requetes = (DOSSIER_SQL / "rechercher-article.sql").read_text(encoding="utf-8")
    affectations = "3\tallee-01\n4\tallee-02\n5\tallee-03"
    n0 = "3\tallee-01\t990001\ttest-localisation-1\tnord\t15.000\t8.000\t990001\t0\tprelevement\t990001\t12"
    reserve = "4\tallee-02\t990002\ttest-localisation-2\tsud\t25.000\t11.000\t990003\t1\treserve\t990002\t33"
    for fonction, stock in [
        ("NULL", f"{n0}\n{reserve}"),
        ("'prelevement'", n0),
        ("'reserve'", reserve),
    ]:
        verifier(
            mysql.executer(
                f"{preparation}\nSET @fonction_stock = {fonction};\n{requetes}\nROLLBACK;"
            ),
            f"{affectations}\n{stock}",
        )


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--client", type=Path, required=True)
    analyseur.add_argument("--profil", type=Path, required=True)
    analyseur.add_argument("--base", required=True)
    args = analyseur.parse_args()
    if not args.base.startswith("intracore_test_locs_"):
        analyseur.error("Utiliser une copie de démonstration intracore_test_locs_*.")
    mysql = MySQL(args.client, args.profil, args.base)
    verifier_migration(mysql)
    verifier_contraintes(mysql)
    verifier_recherche(mysql)
    print("Migration, relance, contraintes et recherches MySQL vérifiées.")


if __name__ == "__main__":
    main()
