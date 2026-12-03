"""Générer et importer le jeu de démonstration IntraCore pour MySQL 8.4."""

import argparse
import gzip
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

RACINE = Path(__file__).resolve().parent
EXPORT = RACINE.parent.parent / "dist/IntraCore-BDD-Travail/IntraCore-MySQL.sql"


def export_sql(schema: str | None = None) -> str:
    demo = RACINE / "demo"
    selection = "SET @atelier_schema = DATABASE();"
    initialisation = ""
    if schema is not None:
        if not re.fullmatch(r"[A-Za-z0-9_]{1,64}", schema):
            raise ValueError(
                "Nom de schéma invalide. Utiliser des lettres, chiffres et underscores."
            )
        selection = f"SET @atelier_schema = IF(@@lower_case_table_names = 0, '{schema}', LOWER('{schema}'));"
        initialisation = (
            f"CREATE DATABASE IF NOT EXISTS `{schema}` CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;\n"
            f"USE `{schema}`;"
        )
    sources = (
        selection,
        (demo / "import-vierge.sql").read_text(encoding="utf-8"),
        initialisation,
        (demo / "schema-v1.sql").read_text(encoding="utf-8"),
        gzip.decompress((demo / "donnees-v1.sql.gz").read_bytes()).decode("utf-8"),
        (RACINE / "migrations/001-localisations-articles.sql").read_text(
            encoding="utf-8"
        ),
        (RACINE / "migrations/002-integrite-atelier.sql").read_text(encoding="utf-8"),
        "DO RELEASE_LOCK(@atelier_verrou);",
    )
    return "\n\n".join(source.rstrip() for source in sources if source) + "\n"


def generer(sortie: Path) -> None:
    sortie.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=sortie.parent) as dossier:
        temporaire = Path(dossier) / sortie.name
        temporaire.write_bytes(export_sql().encode("utf-8"))
        temporaire.replace(sortie)


def importer(schema: str, client: Path, profil: Path) -> None:
    resultat = subprocess.run(
        [
            str(client.resolve()),
            f"--defaults-file={profil.resolve()}",
            "--default-character-set=utf8mb4",
            "--batch",
            "--binary-mode",
            "--skip-force",
            "--skip-reconnect",
        ],
        input=export_sql(schema).encode("utf-8"),
        capture_output=True,
        check=False,
    )
    if resultat.returncode:
        erreur = resultat.stderr.decode("utf-8", errors="replace").strip()
        if "IMPORT_REFUSE_SCHEMA_OCCUPE" in erreur:
            raise RuntimeError(
                f"Import refusé. Le schéma {schema} contient déjà des objets."
            )
        if "IMPORT_REFUSE_VERROU_INDISPONIBLE" in erreur:
            raise RuntimeError(
                f"Import refusé. Le schéma {schema} est réservé par un autre import."
            )
        raise RuntimeError(f"Import MySQL échoué pour {schema}. {erreur}")


def main() -> int:
    analyseur = argparse.ArgumentParser(description=__doc__)
    commandes = analyseur.add_subparsers(dest="commande", required=True)
    generation = commandes.add_parser("generer", help="Écrire l’export SQL autonome")
    generation.add_argument("--sortie", type=Path, default=EXPORT)
    importation = commandes.add_parser(
        "importer", help="Initialiser un schéma MySQL vierge"
    )
    importation.add_argument("--schema", required=True)
    importation.add_argument("--client", type=Path, required=True)
    importation.add_argument("--profil", type=Path, required=True)
    args = analyseur.parse_args()
    try:
        if args.commande == "generer":
            generer(args.sortie)
            print(f"Export écrit dans {args.sortie}")
        else:
            importer(args.schema, args.client, args.profil)
            print(f"Schéma {args.schema} initialisé.")
    except (OSError, ValueError, RuntimeError) as erreur:
        print(erreur, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
