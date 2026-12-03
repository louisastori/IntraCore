"""Essais du jeu de démonstration et des contraintes sur MySQL 8.4."""

import argparse
import os
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

RACINE = Path(__file__).resolve().parents[1]


class AtelierTest(unittest.TestCase):
    client: Path
    profil: Path

    def sql(self, texte: str, *, echec: bool = False) -> str:
        resultat = subprocess.run(
            [
                str(self.client),
                f"--defaults-file={self.profil}",
                "--default-character-set=utf8mb4",
                "--batch",
                "--skip-column-names",
                "--skip-force",
            ],
            input=texte,
            encoding="utf-8",
            capture_output=True,
            timeout=90,
            check=False,
        )
        if echec:
            self.assertNotEqual(resultat.returncode, 0, resultat.stdout)
            return resultat.stderr.strip()
        self.assertEqual(resultat.returncode, 0, resultat.stderr)
        return resultat.stdout.strip()

    def commande(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(RACINE / "atelier.py"), *args],
            env=os.environ | {"PYTHONIOENCODING": "utf-8"},
            encoding="utf-8",
            capture_output=True,
            timeout=120,
            check=False,
        )

    def schema(self) -> str:
        nom = "intracore_test_atelier_" + uuid4().hex[:12]
        self.addCleanup(self.sql, f"DROP DATABASE IF EXISTS `{nom}`;")
        return nom

    def importer(self, nom: str) -> subprocess.CompletedProcess[str]:
        return self.commande(
            "importer",
            "--schema",
            nom,
            "--client",
            str(self.client),
            "--profil",
            str(self.profil),
        )

    def instantane(self, nom: str) -> str:
        return self.sql(f"""
USE `{nom}`;
SHOW CREATE TABLE sites;
SELECT * FROM sites ORDER BY id;
SELECT COUNT(*), SUM(quantite_actuelle) FROM palettes;
SELECT COUNT(*), SUM(delta_unites) FROM mouvements_stock;
SELECT COUNT(*) FROM expeditions;
""")

    def test_export_reproductible(self) -> None:
        with tempfile.TemporaryDirectory() as dossier:
            exports = [Path(dossier) / f"export-{index}.sql" for index in range(2)]
            for chemin in exports:
                resultat = self.commande("generer", "--sortie", str(chemin))
                self.assertEqual(resultat.returncode, 0, resultat.stderr)
            self.assertEqual(exports[0].read_bytes(), exports[1].read_bytes())
            self.assertIn(b"INSERT INTO articles", exports[0].read_bytes())

    def test_import_ne_modifie_pas_une_cible_occupee(self) -> None:
        absent, vierge = self.schema(), self.schema()
        self.sql(f"CREATE DATABASE `{vierge}`;")
        for nom in (absent, vierge):
            with self.subTest(nom=nom):
                premier = self.importer(nom)
                self.assertEqual(premier.returncode, 0, premier.stderr)
                avant = self.instantane(nom)
                self.assertIn("4099", avant)
                suivant = self.importer(nom)
                self.assertNotEqual(suivant.returncode, 0, suivant.stdout)
                self.assertIn("contient déjà des objets", suivant.stderr)
                self.assertEqual(avant, self.instantane(nom))
        vide = self.schema()
        self.sql(f"CREATE DATABASE `{vide}`; CREATE TABLE `{vide}`.temoin(id INT);")
        suivant = self.importer(vide)
        self.assertNotEqual(suivant.returncode, 0, suivant.stdout)
        self.assertEqual(self.sql(f"SHOW TABLES FROM `{vide}`;"), "temoin")

    def test_un_seul_import_concurrent(self) -> None:
        nom = self.schema()
        with ThreadPoolExecutor(max_workers=2) as clients:
            resultats = list(clients.map(self.importer, (nom, nom)))
        self.assertEqual(
            sum(r.returncode == 0 for r in resultats), 1, [r.stderr for r in resultats]
        )
        self.assertIn("4099", self.instantane(nom))

    def test_integrite_et_occupation(self) -> None:
        nom = self.schema()
        resultat = self.importer(nom)
        self.assertEqual(resultat.returncode, 0, resultat.stderr)
        axe = "(SELECT MIN(id) FROM allees WHERE type_allee='principale')"
        self.sql(
            f"USE `{nom}`; INSERT INTO localisations_articles (allee_id,sku) VALUES ({axe},'REF-00004');",
            echec=True,
        )
        self.sql(
            f"USE `{nom}`; UPDATE localisations_articles SET allee_id={axe} WHERE sku='REF-00004';",
            echec=True,
        )
        self.sql(
            f"USE `{nom}`; UPDATE allees SET type_allee='principale' WHERE id=3;",
            echec=True,
        )
        self.sql(
            f"USE `{nom}`; INSERT INTO allees VALUES (990001,'nord','test-vide','interne',2,3,7,3,2,'aller');"
        )
        self.assertEqual(
            self.sql(f"""
USE `{nom}`;
SELECT nb_references, emplacements, emplacements_occupes, emplacements_n0, n0_occupes
FROM v_occupation_allees WHERE site_id='nord' AND allee='test-vide';
SELECT COUNT(*) FROM v_occupation_allees;
SELECT emplacements, emplacements_occupes FROM v_occupation_allees WHERE site_id='nord' AND allee='allee-01';
"""),
            "0\t0\t0\t0\t0\n16\n300\t242",
        )
        for etat in ("annulee", "a_preparer"):
            sql = f"""USE `{nom}`;
INSERT INTO expeditions (commande_id, filmee_a, expediee_a, reference_envoi)
SELECT MIN(id),'2026-03-01 10:00:00','2026-03-01 11:00:00','TEST-INVALIDE'
FROM commandes WHERE etat='{etat}';"""
            self.sql(sql, echec=True)
        self.sql(
            f"USE `{nom}`; UPDATE commandes SET etat='annulee' WHERE id=(SELECT MIN(commande_id) FROM expeditions);",
            echec=True,
        )
        commande = self.sql(
            f"USE `{nom}`; SELECT MIN(id) FROM commandes WHERE etat='en_preparation';"
        )
        dates = "'2026-03-01 10:00:00','2026-03-01 11:00:00'"
        reference_existante = self.sql(
            f"USE `{nom}`; SELECT MIN(reference_envoi) FROM expeditions;"
        )
        self.sql(
            f"USE `{nom}`; CALL expedier_commande({commande},{dates},'{reference_existante}');",
            echec=True,
        )
        requete = f"""USE `{nom}`;
SELECT etat, (SELECT COUNT(*) FROM expeditions WHERE commande_id=c.id)
FROM commandes c WHERE c.id={commande};"""
        self.assertEqual(self.sql(requete), "en_preparation\t0")
        succes = (
            f"USE `{nom}`; CALL expedier_commande({commande},{dates},'TEST-SUCCES');"
        )
        self.sql(succes)
        self.sql(succes, echec=True)
        self.assertEqual(self.sql(requete), "expediee\t1")


if __name__ == "__main__":
    parseur = argparse.ArgumentParser(description=__doc__)
    parseur.add_argument("--client", required=True, type=Path)
    parseur.add_argument("--profil", required=True, type=Path)
    arguments = parseur.parse_args()
    AtelierTest.client = arguments.client
    AtelierTest.profil = arguments.profil
    unittest.main(argv=[sys.argv[0]], verbosity=2)
