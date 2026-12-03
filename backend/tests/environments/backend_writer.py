"""Écriture et vérification API de l’environnement backend IntraCore."""

from __future__ import annotations

import json
import shutil
from collections import Counter
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from intracore.domain import VehicleCategory, WarehouseSnapshot
from intracore.layout import LayoutFiles
from intracore.main import create_app
from intracore.pallet_inventory import PalletFiles
from intracore.product_catalog import ProductCatalog
from intracore.rack_storage import protect_stock
from intracore.site_management import SnapshotFile
from intracore.storage import write_json_atomic
from intracore.store_orders import OrderFiles, SiteOrders
from intracore.traffic_scenarios import (
    TrafficScenario,
    TrafficScenarioFiles,
    TrafficScenarioList,
)
from tests.environments.scenarios import SCHEMA_DEFAULT, SEED, EnvironmentDataset
from tests.environments.simulation_driver import (
    OrderSimulationSummary,
    generate_order_simulations,
)

MARKER_FILE = "environnement-test.json"
REPO_ROOT = Path(__file__).resolve().parents[3]


def resolve_default_intracore_exe() -> Path:
    """Sélectionne l’exécutable IntraCore.exe le plus récent sous dist/."""
    dist_dir = REPO_ROOT / "dist"

    def _bundle_mtime(exe_path: Path) -> float:
        backend_exe = exe_path.parent / "backend" / "IntraCoreBackend.exe"
        if backend_exe.is_file():
            return max(exe_path.stat().st_mtime, backend_exe.stat().st_mtime)
        return exe_path.stat().st_mtime

    candidates = sorted(
        (path for path in dist_dir.glob("*/IntraCore.exe") if path.is_file()),
        key=lambda path: (_bundle_mtime(path), path.parent.name),
        reverse=True,
    )
    if candidates:
        return candidates[0]
    return dist_dir / "IntraCore" / "IntraCore.exe"


VERIFIED_REJECTIONS: tuple[str, ...] = (
    "sku_inconnu_409",
    "ligne_doublon_422",
    "quantite_nulle_422",
    "lignes_vides_422",
    "commande_dupliquee_409",
)


def _ensure_safe_target(output_dir: Path, state_path: Path, *, replace: bool) -> None:
    real_state = SnapshotFile.local().path.resolve()
    if state_path.resolve() == real_state:
        raise RuntimeError(
            "Refus d’écrire sur l’état réel du backend local (INTRACORE_STATE_FILE)."
        )
    if output_dir.exists() and any(output_dir.iterdir()):
        marker = output_dir / MARKER_FILE
        if not replace:
            raise RuntimeError(
                f"Le dossier {output_dir} n’est pas vide. "
                f"Utiliser --remplacer uniquement s’il contient le marqueur {MARKER_FILE}."
            )
        if not marker.is_file():
            raise RuntimeError(
                f"Refus de remplacer {output_dir} : marqueur {MARKER_FILE} absent."
            )
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)


def _assert_response(response: Any, context: str) -> Any:
    if not response.is_success:
        raise RuntimeError(
            f"Échec API ({response.status_code}) pour {context} : {response.text}"
        )
    return response.json()


def _verify_rejected_orders(
    client: TestClient, orders_file: Path, existing_order_id: str
) -> None:
    before = orders_file.read_bytes()
    url = "/api/v1/sites/test-commandes/orders"
    checks: tuple[tuple[str, dict[str, Any], int], ...] = (
        (
            "SKU inconnu",
            {
                "id": "cmd-rejet-sku",
                "store": "Magasin Test",
                "lines": [{"sku": "TST-99999", "quantity": 1}],
            },
            409,
        ),
        (
            "SKU en doublon",
            {
                "id": "cmd-rejet-doublon",
                "store": "Magasin Test",
                "lines": [
                    {"sku": "TST-00053", "quantity": 1},
                    {"sku": "TST-00053", "quantity": 2},
                ],
            },
            422,
        ),
        (
            "quantité nulle",
            {
                "id": "cmd-rejet-zero",
                "store": "Magasin Test",
                "lines": [{"sku": "TST-00053", "quantity": 0}],
            },
            422,
        ),
        (
            "lignes vides",
            {
                "id": "cmd-rejet-vide",
                "store": "Magasin Test",
                "lines": [],
            },
            422,
        ),
        (
            "commande dupliquée",
            {
                "id": existing_order_id,
                "store": "Magasin Test",
                "lines": [{"sku": "TST-00053", "quantity": 1}],
            },
            409,
        ),
    )
    for label, payload, expected_status in checks:
        response = client.post(url, json=payload)
        if response.status_code != expected_status:
            raise RuntimeError(
                f"Statut inattendu pour rejet '{label}' : "
                f"attendu {expected_status}, obtenu {response.status_code}."
            )
    if orders_file.read_bytes() != before:
        raise RuntimeError(
            "Le fichier des commandes de test-commandes a été modifié après un rejet."
        )


def _build_manifest(
    env: EnvironmentDataset,
    schema_mysql: str,
    simulations: list[OrderSimulationSummary],
) -> dict[str, Any]:
    sites_manifest: list[dict[str, Any]] = []
    for scenario in env.sites:
        bay_count = sum(len(pattern.bays) for pattern in scenario.patterns)
        slot_count = sum(
            len(bay.levels) for pattern in scenario.patterns for bay in pattern.bays
        )
        pallet_counts = Counter(p.state for p in scenario.pallets)
        order_counts = Counter(o.state for o in scenario.orders)
        sites_manifest.append(
            {
                "id": scenario.site.id,
                "nom": scenario.site.name,
                "dimensions_m": {
                    "longueur": scenario.site.dimensions.length_m,
                    "largeur": scenario.site.dimensions.width_m,
                    "hauteur": scenario.site.dimensions.height_m,
                },
                "modele": scenario.template,
                "chariots": {
                    "1B": sum(
                        1
                        for v in scenario.vehicles
                        if v.category == VehicleCategory.CATEGORY_1B
                    ),
                    "5": sum(
                        1
                        for v in scenario.vehicles
                        if v.category == VehicleCategory.CATEGORY_5
                    ),
                },
                "travees": bay_count,
                "emplacements": slot_count,
                "palettes": {
                    "en_rack": pallet_counts["en_rack"],
                    "en_reception": pallet_counts["en_reception"],
                    "videes": pallet_counts["videe"],
                },
                "commandes": {
                    "a_preparer": order_counts["a_preparer"],
                    "en_preparation": order_counts["en_preparation"],
                    "expediee": order_counts["expediee"],
                    "annulee": order_counts["annulee"],
                },
                "diagnostics_attendus": list(scenario.expected_diagnostics),
                "cas_limites": list(scenario.edge_cases),
            }
        )
    return {
        "schema_version": "1",
        "graine": SEED,
        "mysql_schema": schema_mysql,
        "catalogue_articles": len(env.products),
        "refus_verifies": list(VERIFIED_REJECTIONS),
        "simulations_commandes": [
            {
                "slug": s.slug,
                "site_id": s.site_id,
                "order_id": s.order_id,
                "status_code": s.status_code,
                "blocked_phase": s.blocked_phase,
                "phases": list(s.phases),
                "picked_units": s.picked_units,
                "replenished_pallets": s.replenished_pallets,
                "stored_pallets": s.stored_pallets,
                "dispatched_orders": s.dispatched_orders,
                "distance_1b_m": s.distance_1b_m,
                "distance_5_m": s.distance_5_m,
            }
            for s in simulations
        ],
        "sites": sites_manifest,
    }


def _render_readme(manifest: dict[str, Any]) -> str:
    lines = [
        "# Environnements de test IntraCore",
        "",
        "Données fictives de simulation générées de façon déterministe.",
        "",
        "## Sites disponibles",
        "",
        "| Site | Modèle | Dimensions (m) | Chariots (1B/5) | Travées | Emplacements | Palettes (rack/réc./vidées) | Commandes |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for site in manifest["sites"]:
        dims = site["dimensions_m"]
        chariots = site["chariots"]
        pal = site["palettes"]
        cmds = sum(site["commandes"].values())
        lines.append(
            f"| `{site['id']}` | {site['modele']} | "
            f"{dims['longueur']}×{dims['largeur']}×{dims['hauteur']} | "
            f"{chariots['1B']}/{chariots['5']} | {site['travees']} | "
            f"{site['emplacements']} | "
            f"{pal['en_rack']}/{pal['en_reception']}/{pal['videes']} | {cmds} |"
        )
    lines.extend(
        [
            "",
            "## Simulations de commandes pré-calculées (`simulations/`)",
            "",
            "| Scénario | Site | Commande | Statut | Phases | Articles prélevés | Distance 1B / 5 (m) |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ]
    )
    for sim in manifest["simulations_commandes"]:
        phases_label = ", ".join(sim["phases"]) if sim["phases"] else "—"
        statut = (
            f"bloqué ({sim['blocked_phase']})"
            if sim["blocked_phase"]
            else (
                "expédiée"
                if sim["dispatched_orders"] > 0
                else f"HTTP {sim['status_code']}"
            )
        )
        lines.append(
            f"| `{sim['slug']}` | `{sim['site_id']}` | `{sim['order_id']}` | "
            f"{statut} | {phases_label} | {sim['picked_units']} | "
            f"{sim['distance_1b_m']} / {sim['distance_5_m']} |"
        )
    lines.extend(
        [
            "",
            "## Ouvrir dans IntraCore",
            "",
            "- Double-cliquer sur `Lancer-IntraCore-Test.cmd` pour lancer le dernier `IntraCore.exe` compilé sur `backend/sites-v1.json` (toutes les zones, racks et allées s’affichent dans **Données du backend**).",
            "- Pour voir les robots `1B` et `5` bouger en direct dans **Superviser la simulation**, lancer `Lancer-Trafic-Test.cmd` puis ouvrir l’application en mode développement (`cd frontend; cargo run --locked`) sur **Données du backend**.",
            "",
            "## Importer dans MySQL 8.4",
            "",
            "Depuis `backend/`, importer `mysql/IntraCore-Environnements-Test.sql` dans un schéma isolé (par défaut `intracore_essais`, sans jamais toucher à `intracore_travail`) :",
            "",
            "```powershell",
            f"uv run --locked python -m tests.environments importer-mysql --client <mysql.exe> --profil <connexion.ini> --schema {manifest['mysql_schema']}",
            f"uv run --locked python -m tests.environments verifier-mysql --client <mysql.exe> --profil <connexion.ini> --schema {manifest['mysql_schema']}",
            "```",
            "",
        ]
    )
    return "\n".join(lines)


def _render_launcher_cmd(intracore_exe: Path) -> bytes:
    resolved = intracore_exe.resolve()
    script = "\n".join(
        [
            "@echo off",
            "chcp 65001 >nul",
            "setlocal",
            'if exist "%~dp0backend-manoeuvres\\sites-v1.json" (',
            '    set "INTRACORE_STATE_FILE=%~dp0backend-manoeuvres\\sites-v1.json"',
            ") else (",
            '    set "INTRACORE_STATE_FILE=%~dp0backend\\sites-v1.json"',
            ")",
            'set "INTRACORE_OPEN_BACKEND=1"',
            f'set "INTRACORE_EXE={resolved}"',
            'if not exist "%INTRACORE_EXE%" (',
            '    echo Executable IntraCore introuvable : "%INTRACORE_EXE%"',
            "    pause",
            "    exit /b 1",
            ")",
            'start "" "%INTRACORE_EXE%"',
            "",
        ]
    )
    return script.replace("\n", "\r\n").encode("utf-8")


def _render_traffic_cmd() -> bytes:
    backend_dir = (REPO_ROOT / "backend").resolve()
    script = "\n".join(
        [
            "@echo off",
            "chcp 65001 >nul",
            "setlocal",
            'if exist "%~dp0backend-manoeuvres\\sites-v1.json" (',
            '    set "INTRACORE_STATE_FILE=%~dp0backend-manoeuvres\\sites-v1.json"',
            ") else (",
            '    set "INTRACORE_STATE_FILE=%~dp0backend\\sites-v1.json"',
            ")",
            f'set "BACKEND_DIR={backend_dir}"',
            "echo Demarrage du backend IntraCore sur http://127.0.0.1:8000 ...",
            'start "IntraCore Backend Test" /D "%BACKEND_DIR%" cmd /k uv run --locked uvicorn intracore.main:app --host 127.0.0.1 --port 8000',
            "timeout /t 4 /nobreak >nul",
            "echo Lancement du pilote de mouvement des robots 1B et 5 sur tous les sites complets...",
            "echo Ouvre ensuite IntraCore en mode dev (cd frontend ^&^& cargo run --locked) puis clique sur Superviser la simulation.",
            'pushd "%BACKEND_DIR%"',
            "uv run --locked python -m tests.environments simuler-trafic --tous-les-sites --boucle --url http://127.0.0.1:8000",
            "popd",
            "pause",
            "",
        ]
    )
    return script.replace("\n", "\r\n").encode("utf-8")


def write_backend_environment(
    env: EnvironmentDataset,
    output_dir: Path,
    *,
    replace: bool = False,
    intracore_exe: Path | None = None,
    schema_mysql: str = SCHEMA_DEFAULT,
) -> dict[str, Any]:
    """Écrit le dossier d’environnement backend et vérifie son ouverture via l’API."""
    backend_dir = output_dir / "backend"
    state_path = backend_dir / "sites-v1.json"
    _ensure_safe_target(output_dir, state_path, replace=replace)

    snapshot = WarehouseSnapshot(
        schema_version="1",
        sites=tuple(scenario.site for scenario in env.sites),
        vehicles=tuple(
            vehicle for scenario in env.sites for vehicle in scenario.vehicles
        ),
    )
    SnapshotFile(state_path, state_path).save(snapshot)

    sorted_products = tuple(
        sorted((entry.product for entry in env.products), key=lambda p: p.sku)
    )
    catalog = ProductCatalog(products=sorted_products)
    write_json_atomic(
        state_path.with_name("products-v1.json"),
        catalog.model_dump_json(indent=2),
    )
    known_skus = {product.sku for product in sorted_products}

    repository = SnapshotFile(state_path, state_path)
    layout_files = LayoutFiles(state_path)
    with TestClient(create_app(repository=repository)) as client:
        for scenario in env.sites:
            sid = scenario.site.id
            if scenario.template == "erreurs":
                layout_files.save(scenario.layout)
                continue
            _assert_response(
                client.put(
                    f"/api/v1/sites/{sid}/layout",
                    json=scenario.layout.model_dump(mode="json"),
                ),
                f"layout {sid}",
            )
            for zone_id, params in scenario.rack_settings.items():
                _assert_response(
                    client.put(
                        f"/api/v1/sites/{sid}/rack-patterns/{zone_id}",
                        json=params.model_dump(mode="json"),
                    ),
                    f"racks {sid}/{zone_id}",
                )
            _assert_response(
                client.put(
                    f"/api/v1/sites/{sid}/aisles",
                    json=scenario.aisle_plan.model_dump(mode="json"),
                ),
                f"aisles {sid}",
            )
            patterns_data = _assert_response(
                client.get(f"/api/v1/sites/{sid}/rack-patterns"),
                f"lecture racks {sid}",
            )
            expected_patterns = [
                pattern.model_dump(mode="json") for pattern in scenario.patterns
            ]
            if patterns_data["patterns"] != expected_patterns:
                raise RuntimeError(
                    f"Les travées calculées par l’API diffèrent pour {sid}."
                )

    pallet_files = PalletFiles(state_path)
    order_files = OrderFiles(state_path)
    scenario_files = TrafficScenarioFiles(state_path)
    for scenario in env.sites:
        if scenario.template == "complet":
            scenario_files.save(
                TrafficScenarioList(
                    site_id=scenario.site.id,
                    scenarios=(
                        TrafficScenario(
                            id="trafic",
                            label="Circulation flotte",
                            max_ticks=48,
                        ),
                    ),
                )
            )
        inventory = scenario.inventory
        pallet_files.save(inventory)
        protect_stock(scenario.site, scenario.patterns, pallet_files)
        for order_rec in scenario.orders:
            for line in order_rec.order.lines:
                if line.sku not in known_skus:
                    raise RuntimeError(
                        f"SKU inconnu dans une commande de {scenario.site.id} : {line.sku}"
                    )
        site_orders = SiteOrders(
            site_id=scenario.site.id,
            orders=tuple(order_rec.order for order_rec in scenario.orders),
        )
        write_json_atomic(
            order_files.directory / f"{scenario.site.id}.json",
            site_orders.model_dump_json(indent=2),
        )

    with TestClient(create_app(repository=repository)) as client:
        for scenario in env.sites:
            sid = scenario.site.id
            report = _assert_response(
                client.get(f"/api/v1/sites/{sid}/validation"),
                f"validation {sid}",
            )
            codes = {item["code"] for item in report["diagnostics"]}
            severities = {item["severity"] for item in report["diagnostics"]}
            if scenario.template == "complet":
                if report["diagnostics"]:
                    raise RuntimeError(
                        f"Le site complet {sid} remonte des diagnostics : {report['diagnostics']}"
                    )
            elif scenario.template == "vierge":
                expected_vierge = {
                    "missing_receiving",
                    "missing_dispatch",
                    "missing_racks",
                    "missing_main_aisle",
                }
                if codes != expected_vierge:
                    raise RuntimeError(
                        f"Diagnostics inattendus pour test-vierge : {codes}"
                    )
            elif scenario.template == "incomplet":
                expected_incomplet = {
                    "missing_dispatch",
                    "missing_main_aisle",
                    "disconnected_aisles",
                    "unlinked_zone",
                }
                if codes != expected_incomplet or "error" in severities:
                    raise RuntimeError(
                        f"Diagnostics inattendus pour test-incomplet : {codes} ({severities})"
                    )
            elif scenario.template == "erreurs":
                if not {"overlapping_zones", "zone_outside_site"} <= codes:
                    raise RuntimeError(
                        f"Diagnostics d’erreur attendus manquants pour test-erreurs : {codes}"
                    )

            stock_slots = _assert_response(
                client.get(f"/api/v1/sites/{sid}/stock"),
                f"stock {sid}",
            )
            expected_slots = sum(
                len(bay.levels) for pattern in scenario.patterns for bay in pattern.bays
            )
            if len(stock_slots) != expected_slots:
                raise RuntimeError(
                    f"Nombre d’emplacements stock inattendu pour {sid} : "
                    f"{len(stock_slots)} != {expected_slots}"
                )

            if sid == "test-stock":
                replenishments = _assert_response(
                    client.get("/api/v1/sites/test-stock/replenishment"),
                    "réapprovisionnement test-stock",
                )
                by_sku = {item["sku"]: item for item in replenishments}
                if (
                    by_sku.get("TST-00041", {}).get("status") != "ready"
                    or by_sku.get("TST-00042", {}).get("status") != "shortage"
                    or by_sku.get("TST-00046", {}).get("status") != "shortage"
                ):
                    raise RuntimeError(
                        "États de réapprovisionnement inattendus sur test-stock."
                    )

            orders_doc = _assert_response(
                client.get(f"/api/v1/sites/{sid}/orders"),
                f"commandes {sid}",
            )
            if len(orders_doc["orders"]) != len(scenario.orders):
                raise RuntimeError(f"Nombre de commandes inattendu pour {sid}.")

        cmd_orders_file = order_files.directory / "test-commandes.json"
        first_cmd = next(
            s.orders[0].order.id for s in env.sites if s.site.id == "test-commandes"
        )
        _verify_rejected_orders(client, cmd_orders_file, first_cmd)
        simulations = generate_order_simulations(
            env, client, output_dir / "simulations"
        )

    manifest = _build_manifest(env, schema_mysql, simulations)
    write_json_atomic(
        output_dir / MARKER_FILE,
        json.dumps(manifest, sort_keys=True, indent=2, ensure_ascii=False),
    )
    (output_dir / "LISEZMOI.md").write_text(_render_readme(manifest), encoding="utf-8")
    exe_path = (
        intracore_exe if intracore_exe is not None else resolve_default_intracore_exe()
    )
    (output_dir / "Lancer-IntraCore-Test.cmd").write_bytes(
        _render_launcher_cmd(exe_path)
    )
    (output_dir / "Lancer-Trafic-Test.cmd").write_bytes(_render_traffic_cmd())
    return manifest
