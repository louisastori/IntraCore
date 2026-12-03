"""Interface CLI du générateur d’environnements de test IntraCore."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from tests.environments.backend_writer import write_backend_environment
from tests.environments.mysql_writer import export_sql, import_mysql, verify_mysql
from tests.environments.scenarios import SCHEMA_DEFAULT, build_environments
from tests.environments.simulation_driver import drive_traffic_http

DEFAULT_OUTPUT = (
    Path(__file__).resolve().parents[3] / "dist" / "IntraCore-Environnements-Test"
)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    gen = subparsers.add_parser(
        "generer",
        help="Générer les fichiers backend et l’export SQL de test",
    )
    gen.add_argument("--sortie", type=Path, default=DEFAULT_OUTPUT)
    gen.add_argument("--remplacer", action="store_true")
    gen.add_argument("--intracore-exe", type=Path, default=None)
    gen.add_argument("--schema-mysql", default=SCHEMA_DEFAULT)

    imp = subparsers.add_parser(
        "importer-mysql",
        help="Importer les environnements de test dans un schéma MySQL vierge",
    )
    imp.add_argument("--client", type=Path, required=True)
    imp.add_argument("--profil", type=Path, required=True)
    imp.add_argument("--schema", default=SCHEMA_DEFAULT)

    ver = subparsers.add_parser(
        "verifier-mysql",
        help="Vérifier les données importées dans le schéma MySQL de test",
    )
    ver.add_argument("--client", type=Path, required=True)
    ver.add_argument("--profil", type=Path, required=True)
    ver.add_argument("--schema", default=SCHEMA_DEFAULT)

    traf = subparsers.add_parser(
        "simuler-trafic",
        help="Animer les mouvements des chariots 1B et 5 en direct sur un backend local",
    )
    traf.add_argument("--url", default="http://127.0.0.1:8000")
    traf.add_argument("--site", default=None)
    traf.add_argument("--tous-les-sites", action="store_true")
    traf.add_argument("--pas", type=int, default=120)
    traf.add_argument("--boucle", action="store_true")
    traf.add_argument("--intervalle-ms", type=int, default=250)

    args = parser.parse_args(argv)
    try:
        env = build_environments()
        if args.command == "generer":
            write_backend_environment(
                env,
                args.sortie,
                replace=args.remplacer,
                intracore_exe=args.intracore_exe,
                schema_mysql=args.schema_mysql,
            )
            sql_path = args.sortie / "mysql" / "IntraCore-Environnements-Test.sql"
            sql_path.parent.mkdir(parents=True, exist_ok=True)
            sql_path.write_text(
                export_sql(env, schema=args.schema_mysql), encoding="utf-8"
            )
            print(f"Environnements de test générés dans {args.sortie}")
        elif args.command == "importer-mysql":
            sql = export_sql(env, schema=args.schema)
            import_mysql(sql, args.client, args.profil)
            print(f"Schéma MySQL {args.schema} initialisé.")
        elif args.command == "verifier-mysql":
            verify_mysql(env, args.client, args.profil, schema=args.schema)
            print(f"Schéma MySQL {args.schema} vérifié.")
        else:
            if args.tous_les_sites:
                targets = tuple(s for s in env.sites if s.template == "complet")
            else:
                site_id = args.site or "test-standard"
                targets = tuple(s for s in env.sites if s.site.id == site_id)
                if not targets:
                    raise ValueError(f"Site de test introuvable : {site_id}")
            reports = drive_traffic_http(
                args.url,
                targets,
                steps=None if args.boucle else args.pas,
                interval_ms=args.intervalle_ms,
            )
            for report in reports:
                print(
                    f"{report.site_id} : {report.ticks_executed} pas, "
                    f"{report.vehicles_moved} véhicule(s) déplacé(s), "
                    f"{report.accepted_moves} mouvement(s) accepté(s), "
                    f"{report.blocked_moves} bloqué(s)."
                )
    except (OSError, ValueError, RuntimeError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
