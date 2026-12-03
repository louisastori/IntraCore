"""Export SQL, import et vérification MySQL 8.4 des environnements de test."""

from __future__ import annotations

import re
import subprocess
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

from intracore.domain import VehicleCategory
from intracore.layout import LayoutKind
from tests.environments.scenarios import SCHEMA_DEFAULT, EnvironmentDataset

MYSQL_DIR = Path(__file__).resolve().parents[3] / "database" / "mysql"

MYSQL_ORDERED_TABLES: tuple[str, ...] = (
    "sites",
    "zones",
    "allees",
    "articles",
    "localisations_articles",
    "travees",
    "emplacements",
    "chariots",
    "palettes",
    "magasins",
    "commandes",
    "lignes_commande",
    "mouvements_stock",
    "expeditions",
)

_ZONE_KIND_MAP: dict[LayoutKind, str] = {
    LayoutKind.RECEIVING: "reception",
    LayoutKind.DISPATCH: "expedition",
    LayoutKind.RACK_AREA: "stockage",
    LayoutKind.WRAPPING: "filmage",
    LayoutKind.OBSTACLE: "obstacle",
}

_SCHEMA_RE = re.compile(r"intracore_essais[a-z0-9_]{0,48}")
_CHUNK_SIZE = 500


def validate_schema_name(schema: str) -> str:
    """Valide le nom du schéma cible (doit commencer par intracore_essais)."""
    if not _SCHEMA_RE.fullmatch(schema):
        raise ValueError(
            "Nom de schéma MySQL invalide : utiliser 'intracore_essais' "
            "suivi de [a-z0-9_] (max 64 caractères)."
        )
    return schema


def _sql_literal(value: Any) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return f"{value:.3f}"
    if isinstance(value, datetime):
        return f"'{value.strftime('%Y-%m-%d %H:%M:%S')}'"
    text = str(value).replace("\\", "\\\\").replace("'", "''")
    return f"'{text}'"


def _insert_statements(
    table: str, columns: tuple[str, ...], rows: list[tuple[Any, ...]]
) -> list[str]:
    if not rows:
        return []
    cols = ", ".join(columns)
    statements: list[str] = []
    for start in range(0, len(rows), _CHUNK_SIZE):
        chunk = rows[start : start + _CHUNK_SIZE]
        values_sql = ",\n".join(
            "(" + ", ".join(_sql_literal(cell) for cell in row) + ")" for row in chunk
        )
        statements.append(f"INSERT INTO {table} ({cols}) VALUES\n{values_sql};")
    return statements


def _collect_rows(
    env: EnvironmentDataset,
) -> dict[str, tuple[tuple[str, ...], list[tuple[Any, ...]]]]:
    sites_rows: list[tuple[Any, ...]] = []
    zones_rows: list[tuple[Any, ...]] = []
    allees_rows: list[tuple[Any, ...]] = []
    articles_rows: list[tuple[Any, ...]] = []
    locs_set: set[tuple[int, str]] = set()
    travees_rows: list[tuple[Any, ...]] = []
    emplacements_rows: list[tuple[Any, ...]] = []
    chariots_rows: list[tuple[Any, ...]] = []
    palettes_rows: list[tuple[Any, ...]] = []
    magasins_rows: list[tuple[Any, ...]] = []
    commandes_rows: list[tuple[Any, ...]] = []
    lignes_rows: list[tuple[Any, ...]] = []
    mouvements_rows: list[tuple[Any, ...]] = []
    expeditions_rows: list[tuple[Any, ...]] = []

    for entry in env.products:
        p = entry.product
        articles_rows.append(
            (
                p.sku,
                p.name,
                entry.family,
                p.length_m,
                p.width_m,
                p.height_m,
                p.mass_kg,
                "verticale" if p.orientation == "upright" else "libre",
                p.max_top_load_kg,
            )
        )

    allee_seq = 1
    travee_seq = 1
    emp_seq = 1

    for scenario in env.sites:
        if scenario.template == "erreurs":
            continue
        sid = scenario.site.id
        dims = scenario.site.dimensions
        sites_rows.append(
            (sid, scenario.site.name, dims.length_m, dims.width_m, dims.height_m)
        )

        for zone in scenario.layout.elements:
            zone_kind = _ZONE_KIND_MAP.get(zone.kind)
            if zone_kind is None:
                continue
            zones_rows.append(
                (
                    sid,
                    zone.id,
                    zone_kind,
                    zone.x_m,
                    zone.y_m,
                    zone.length_m,
                    zone.width_m,
                )
            )

        aisle_id_map: dict[str, int] = {}
        for aisle in scenario.aisle_plan.aisles:
            aid = allee_seq
            allee_seq += 1
            aisle_id_map[aisle.id] = aid
            if aisle.kind == "main":
                type_allee = "principale"
                sens_1b = None
            else:
                type_allee = "interne"
                band = int(aisle.id.removeprefix("allee-"))
                sens_1b = "aller" if band % 2 == 1 else "retour"
            allees_rows.append(
                (
                    aid,
                    sid,
                    aisle.id,
                    type_allee,
                    aisle.start.x_m,
                    aisle.start.y_m,
                    aisle.end.x_m,
                    aisle.end.y_m,
                    aisle.width_m,
                    sens_1b,
                )
            )

        emp_id_map: dict[tuple[str, str], int] = {}
        for pattern in scenario.patterns:
            for bay in pattern.bays:
                sku = scenario.assignments.get(bay.id)
                if sku is None:
                    continue
                band = scenario.bay_band_map[bay.id]
                aid = aisle_id_map[f"allee-{band}"]
                locs_set.add((aid, sku))
                tid = travee_seq
                travee_seq += 1
                travees_rows.append(
                    (
                        tid,
                        sid,
                        aid,
                        bay.id,
                        "nord",
                        sku,
                        bay.x_m,
                        bay.y_m,
                        bay.length_m,
                        bay.width_m,
                    )
                )
                for level in bay.levels:
                    eid = emp_seq
                    emp_seq += 1
                    niveau = int(level.id.removeprefix("N"))
                    fonction = "prelevement" if niveau == 0 else "reserve"
                    emp_id_map[(bay.id, level.id)] = eid
                    emplacements_rows.append(
                        (eid, tid, sid, sku, niveau, fonction, level.height_m)
                    )

        for vehicle in scenario.vehicles:
            chariots_rows.append(
                (
                    vehicle.id,
                    sid,
                    "1B" if vehicle.category == VehicleCategory.CATEGORY_1B else "5",
                    vehicle.model_id,
                )
            )

        for pallet in scenario.pallets:
            loc = pallet.current_location
            emp_id = emp_id_map[(loc.bay_id, loc.level_id)] if loc is not None else None
            palettes_rows.append(
                (
                    pallet.numeric_id,
                    sid,
                    pallet.pallet.sku,
                    emp_id,
                    pallet.state,
                    pallet.initial_quantity,
                    pallet.pallet.quantity,
                    pallet.pallet.length_m,
                    pallet.pallet.width_m,
                    pallet.pallet.height_m,
                    pallet.received_at,
                )
            )

        for store in scenario.stores:
            magasins_rows.append((store.numeric_id, sid, store.name, store.sector))

        for order in scenario.orders:
            commandes_rows.append(
                (order.numeric_id, sid, order.store_id, order.received_at, order.state)
            )
            for line in order.order.lines:
                lignes_rows.append(
                    (
                        order.line_numeric_ids[line.sku],
                        order.numeric_id,
                        sid,
                        line.sku,
                        line.quantity,
                    )
                )
            if order.state == "expediee":
                assert order.filmed_at is not None and order.shipped_at is not None
                expeditions_rows.append(
                    (
                        order.numeric_id,
                        order.filmed_at,
                        order.shipped_at,
                        order.shipping_ref,
                    )
                )

        for movement in scenario.movements:
            dep = (
                emp_id_map[
                    (movement.from_location.bay_id, movement.from_location.level_id)
                ]
                if movement.from_location is not None
                else None
            )
            arr = (
                emp_id_map[(movement.to_location.bay_id, movement.to_location.level_id)]
                if movement.to_location is not None
                else None
            )
            mouvements_rows.append(
                (
                    movement.numeric_id,
                    movement.pallet_numeric_id,
                    sid,
                    movement.sku,
                    movement.performed_at,
                    movement.operation,
                    movement.delta_units,
                    dep,
                    arr,
                    movement.vehicle_id,
                    movement.line_numeric_id,
                )
            )

    locs_rows = sorted(locs_set)

    return {
        "sites": (("id", "nom", "longueur_m", "largeur_m", "hauteur_m"), sites_rows),
        "zones": (
            ("site_id", "code", "fonction", "x_m", "y_m", "longueur_m", "largeur_m"),
            zones_rows,
        ),
        "allees": (
            (
                "id",
                "site_id",
                "code",
                "type_allee",
                "debut_x_m",
                "debut_y_m",
                "fin_x_m",
                "fin_y_m",
                "largeur_m",
                "sens_1b",
            ),
            allees_rows,
        ),
        "articles": (
            (
                "sku",
                "designation",
                "famille",
                "longueur_m",
                "largeur_m",
                "hauteur_m",
                "masse_kg",
                "orientation",
                "charge_dessus_kg",
            ),
            articles_rows,
        ),
        "localisations_articles": (("allee_id", "sku"), locs_rows),
        "travees": (
            (
                "id",
                "site_id",
                "allee_id",
                "code",
                "cote",
                "sku",
                "x_m",
                "y_m",
                "longueur_m",
                "largeur_m",
            ),
            travees_rows,
        ),
        "emplacements": (
            ("id", "travee_id", "site_id", "sku", "niveau", "fonction", "hauteur_m"),
            emplacements_rows,
        ),
        "chariots": (("id", "site_id", "categorie", "modele"), chariots_rows),
        "palettes": (
            (
                "id",
                "site_id",
                "sku",
                "emplacement_id",
                "etat",
                "quantite_initiale",
                "quantite_actuelle",
                "longueur_m",
                "largeur_m",
                "hauteur_m",
                "recue_a",
            ),
            palettes_rows,
        ),
        "magasins": (("id", "site_id", "nom", "secteur"), magasins_rows),
        "commandes": (
            ("id", "site_id", "magasin_id", "recue_a", "etat"),
            commandes_rows,
        ),
        "lignes_commande": (
            ("id", "commande_id", "site_id", "sku", "quantite"),
            lignes_rows,
        ),
        "mouvements_stock": (
            (
                "id",
                "palette_id",
                "site_id",
                "sku",
                "effectue_a",
                "operation",
                "delta_unites",
                "emplacement_depart",
                "emplacement_arrivee",
                "chariot_id",
                "ligne_commande_id",
            ),
            mouvements_rows,
        ),
        "expeditions": (
            ("commande_id", "filmee_a", "expediee_a", "reference_envoi"),
            expeditions_rows,
        ),
    }


def mysql_table_counts(env: EnvironmentDataset) -> dict[str, int]:
    """Retourne le nombre attendu de lignes par table MySQL."""
    collected = _collect_rows(env)
    return {table: len(collected[table][1]) for table in MYSQL_ORDERED_TABLES}


def export_sql(env: EnvironmentDataset, schema: str = SCHEMA_DEFAULT) -> str:
    """Construit l’export SQL complet pour MySQL 8.4."""
    target = validate_schema_name(schema)
    collected = _collect_rows(env)

    data_statements: list[str] = ["START TRANSACTION;"]
    for table in MYSQL_ORDERED_TABLES:
        columns, rows = collected[table]
        data_statements.extend(_insert_statements(table, columns, rows))
    data_statements.append("COMMIT;")

    blocks = (
        "-- IntraCore · environnements de test fictifs (fichier généré)",
        f"SET @atelier_schema = IF(@@lower_case_table_names = 0, '{target}', LOWER('{target}'));",
        (MYSQL_DIR / "demo" / "import-vierge.sql").read_text(encoding="utf-8").rstrip(),
        (
            f"CREATE DATABASE IF NOT EXISTS `{target}` "
            "CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;\n"
            f"USE `{target}`;"
        ),
        (MYSQL_DIR / "demo" / "schema-v1.sql").read_text(encoding="utf-8").rstrip(),
        (MYSQL_DIR / "migrations" / "001-localisations-articles.sql")
        .read_text(encoding="utf-8")
        .rstrip(),
        (MYSQL_DIR / "migrations" / "002-integrite-atelier.sql")
        .read_text(encoding="utf-8")
        .rstrip(),
        "\n\n".join(data_statements),
        "DO RELEASE_LOCK(@atelier_verrou);",
    )
    return "\n\n".join(blocks) + "\n"


def import_mysql(sql: str, client: Path, profile: Path) -> None:
    """Importe l’export SQL dans MySQL via le client en ligne de commande."""
    result = subprocess.run(
        [
            str(client.resolve()),
            f"--defaults-file={profile.resolve()}",
            "--default-character-set=utf8mb4",
            "--batch",
            "--binary-mode",
            "--skip-force",
            "--skip-reconnect",
        ],
        input=sql.encode("utf-8"),
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        stderr = result.stderr.decode("utf-8", errors="replace").strip()
        if "IMPORT_REFUSE_SCHEMA_OCCUPE" in stderr:
            raise RuntimeError(
                "Import refusé : le schéma cible contient déjà des objets."
            )
        if "IMPORT_REFUSE_VERROU_INDISPONIBLE" in stderr:
            raise RuntimeError(
                "Import refusé : le schéma cible est verrouillé par un autre import."
            )
        raise RuntimeError(f"Import MySQL échoué : {stderr}")


def _run_mysql_query(client: Path, profile: Path, schema: str, sql: str) -> str:
    result = subprocess.run(
        [
            str(client.resolve()),
            f"--defaults-file={profile.resolve()}",
            f"--database={schema}",
            "--default-character-set=utf8mb4",
            "--batch",
            "--skip-column-names",
        ],
        input=sql,
        encoding="utf-8",
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"Requête MySQL échouée : {result.stderr.strip()}")
    return result.stdout.strip()


def verify_mysql(
    env: EnvironmentDataset,
    client: Path,
    profile: Path,
    schema: str = SCHEMA_DEFAULT,
) -> None:
    """Vérifie les invariants et les compteurs dans le schéma MySQL importé."""
    target = validate_schema_name(schema)
    expected_counts = mysql_table_counts(env)
    count_sql = "\n".join(
        f"SELECT '{table}', COUNT(*) FROM `{table}`;" for table in MYSQL_ORDERED_TABLES
    )
    output = _run_mysql_query(client, profile, target, count_sql)
    actual_counts: dict[str, int] = {}
    for line in output.splitlines():
        table, value = line.split("\t")
        actual_counts[table] = int(value)
    if actual_counts != expected_counts:
        raise RuntimeError(
            f"Comptages MySQL incohérents : attendu {expected_counts}, obtenu {actual_counts}."
        )

    audit = _run_mysql_query(
        client,
        profile,
        target,
        """
        SELECT COUNT(*) FROM (
            SELECT p.id
            FROM palettes p
            LEFT JOIN mouvements_stock m ON m.palette_id = p.id
            GROUP BY p.id, p.quantite_actuelle
            HAVING p.quantite_actuelle <> COALESCE(SUM(m.delta_unites), 0)
        ) anomalies;
        """,
    )
    if audit != "0":
        raise RuntimeError(
            f"Audit mouvements_stock en échec : {audit} palette(s) incohérente(s)."
        )

    expected_order_states = Counter(
        order.state
        for scenario in env.sites
        if scenario.template != "erreurs"
        for order in scenario.orders
    )
    states_raw = _run_mysql_query(
        client,
        profile,
        target,
        "SELECT etat, COUNT(*) FROM commandes GROUP BY etat;",
    )
    actual_states: Counter[str] = Counter()
    for line in states_raw.splitlines():
        state, cnt = line.split("\t")
        actual_states[state] = int(cnt)
    if actual_states != expected_order_states:
        raise RuntimeError(
            f"États de commandes MySQL incohérents : attendu {dict(expected_order_states)}, "
            f"obtenu {dict(actual_states)}."
        )

    unpicked_shipped = _run_mysql_query(
        client,
        profile,
        target,
        "SELECT COUNT(*) FROM v_suivi_commandes WHERE etat = 'expediee' AND unites_restantes <> 0;",
    )
    if unpicked_shipped != "0":
        raise RuntimeError(
            f"Commandes expédiées avec unités restantes : {unpicked_shipped}."
        )

    stock_41 = _run_mysql_query(
        client,
        profile,
        target,
        """
        SELECT unites_n0, unites_reserve
        FROM v_stock_site_article
        WHERE site_id = 'test-stock' AND sku = 'TST-00041';
        """,
    )
    n0_str, res_str = stock_41.split("\t")
    if int(n0_str) != 0 or int(res_str) <= 0:
        raise RuntimeError(
            f"Stock inattendu pour test-stock / TST-00041 : N0={n0_str}, reserve={res_str}."
        )
