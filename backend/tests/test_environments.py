"""Tests du générateur déterministe d’environnements de test (backend et MySQL)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from intracore.main import create_app
from intracore.site_management import SnapshotFile
from tests.environments.__main__ import main as cli_main
from tests.environments.backend_writer import (
    resolve_default_intracore_exe,
    write_backend_environment,
)
from tests.environments.mysql_writer import MYSQL_ORDERED_TABLES, export_sql
from tests.environments.scenarios import EnvironmentDataset, build_environments
from tests.environments.simulation_driver import drive_traffic_in_client


def _file_hashes(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


@pytest.fixture(scope="module")
def built_env() -> EnvironmentDataset:
    return build_environments()


@pytest.fixture(scope="module")
def generated_dir(
    tmp_path_factory: pytest.TempPathFactory, built_env: EnvironmentDataset
) -> Path:
    target = tmp_path_factory.mktemp("env-test")
    write_backend_environment(built_env, target, schema_mysql="intracore_essais")
    sql_path = target / "mysql" / "IntraCore-Environnements-Test.sql"
    sql_path.parent.mkdir(parents=True, exist_ok=True)
    sql_path.write_text(
        export_sql(built_env, schema="intracore_essais"), encoding="utf-8"
    )
    return target


def test_generation_is_deterministic_byte_for_byte(tmp_path: Path) -> None:
    first = tmp_path / "run-1"
    second = tmp_path / "run-2"
    for target in (first, second):
        assert cli_main(["generer", "--sortie", str(target)]) == 0, (
            "Le CLI generer doit réussir."
        )
    assert _file_hashes(first) == _file_hashes(second)


def test_api_reopen_sites_vehicles_validation_stock_and_orders(
    generated_dir: Path,
) -> None:
    manifest = json.loads(
        (generated_dir / "environnement-test.json").read_text(encoding="utf-8")
    )
    state_path = generated_dir / "backend" / "sites-v1.json"
    repository = SnapshotFile(state_path, state_path)

    with TestClient(create_app(repository=repository)) as client:
        snapshot = client.get("/api/v1/snapshot").json()
        site_ids = [site["id"] for site in snapshot["sites"]]
        assert site_ids == [
            "test-mini",
            "test-standard",
            "test-grand",
            "test-stock",
            "test-commandes",
            "test-vierge",
            "test-incomplet",
            "test-erreurs",
        ]

        vehicles_by_site: dict[str, dict[str, int]] = {
            sid: {"1B": 0, "5": 0} for sid in site_ids
        }
        for vehicle in snapshot["vehicles"]:
            vehicles_by_site[vehicle["site_id"]][vehicle["category"]] += 1

        assert vehicles_by_site == {
            "test-mini": {"1B": 1, "5": 1},
            "test-standard": {"1B": 2, "5": 1},
            "test-grand": {"1B": 6, "5": 3},
            "test-stock": {"1B": 1, "5": 1},
            "test-commandes": {"1B": 2, "5": 1},
            "test-vierge": {"1B": 1, "5": 0},
            "test-incomplet": {"1B": 1, "5": 1},
            "test-erreurs": {"1B": 1, "5": 0},
        }

        for site_id in (
            "test-mini",
            "test-standard",
            "test-grand",
            "test-stock",
            "test-commandes",
        ):
            report = client.get(f"/api/v1/sites/{site_id}/validation").json()
            assert report["diagnostics"] == [], f"Diagnostics inattendus sur {site_id}"

        vierge_diag = client.get("/api/v1/sites/test-vierge/validation").json()[
            "diagnostics"
        ]
        assert {item["code"] for item in vierge_diag} == {
            "missing_receiving",
            "missing_dispatch",
            "missing_racks",
            "missing_main_aisle",
        }

        incomplet_diag = client.get("/api/v1/sites/test-incomplet/validation").json()[
            "diagnostics"
        ]
        assert {item["code"] for item in incomplet_diag} == {
            "missing_dispatch",
            "missing_main_aisle",
            "disconnected_aisles",
            "unlinked_zone",
        }
        assert all(item["severity"] == "warning" for item in incomplet_diag)

        erreurs_diag = client.get("/api/v1/sites/test-erreurs/validation").json()[
            "diagnostics"
        ]
        assert {"overlapping_zones", "zone_outside_site"} <= {
            item["code"] for item in erreurs_diag
        }

        grand_stock = client.get("/api/v1/sites/test-grand/stock").json()
        assert len(grand_stock) == 6992

        for site_entry in manifest["sites"]:
            sid = site_entry["id"]
            pallets_doc = client.get(f"/api/v1/sites/{sid}/pallets").json()
            assert len(pallets_doc["locations"]) == site_entry["palettes"]["en_rack"]
            orders_doc = client.get(f"/api/v1/sites/{sid}/orders").json()
            assert len(orders_doc["orders"]) == sum(site_entry["commandes"].values())


def test_stock_edge_cases_via_api(generated_dir: Path) -> None:
    state_path = generated_dir / "backend" / "sites-v1.json"
    repository = SnapshotFile(state_path, state_path)

    with TestClient(create_app(repository=repository)) as client:
        replenishments = client.get("/api/v1/sites/test-stock/replenishment").json()
        by_sku = {item["sku"]: item for item in replenishments}
        assert by_sku["TST-00041"]["status"] == "ready"
        assert by_sku["TST-00041"]["source"] is not None
        assert by_sku["TST-00041"]["pallet_id"] is not None
        assert by_sku["TST-00042"]["status"] == "shortage"
        assert by_sku["TST-00046"]["status"] == "shortage"

        slots = client.get("/api/v1/sites/test-stock/stock").json()
        assert any(slot["sku"] is None for slot in slots)

        n0_by_sku: dict[str, list[int]] = {}
        slots_45: list[dict[str, object]] = []
        for slot in slots:
            if slot["sku"] and slot["level_id"] == "N0":
                n0_by_sku.setdefault(slot["sku"], []).append(slot["quantity"])
            if slot["sku"] == "TST-00045":
                slots_45.append(slot)
        assert n0_by_sku["TST-00043"] == [1]
        assert n0_by_sku["TST-00044"] == [2]
        assert len(slots_45) == 9
        assert all(slot["pallet_id"] is not None for slot in slots_45)

        inventory = client.get("/api/v1/sites/test-stock/pallets").json()
        unlocated_45 = [
            pallet
            for pallet in inventory["pallets"]
            if pallet["sku"] == "TST-00045"
            and pallet["id"] not in inventory["locations"]
        ]
        assert len(unlocated_45) >= 1


def test_rejected_order_requests_leave_state_unchanged(generated_dir: Path) -> None:
    state_path = generated_dir / "backend" / "sites-v1.json"
    orders_file = generated_dir / "backend" / "sites-v1-orders" / "test-commandes.json"
    before = orders_file.read_bytes()
    repository = SnapshotFile(state_path, state_path)

    with TestClient(create_app(repository=repository)) as client:
        existing_id = client.get("/api/v1/sites/test-commandes/orders").json()[
            "orders"
        ][0]["id"]
        url = "/api/v1/sites/test-commandes/orders"
        assert (
            client.post(
                url,
                json={
                    "id": "cmd-rejet-sku",
                    "store": "Magasin Test",
                    "lines": [{"sku": "TST-99999", "quantity": 1}],
                },
            ).status_code
            == 409
        )
        assert (
            client.post(
                url,
                json={
                    "id": "cmd-rejet-doublon",
                    "store": "Magasin Test",
                    "lines": [
                        {"sku": "TST-00053", "quantity": 1},
                        {"sku": "TST-00053", "quantity": 2},
                    ],
                },
            ).status_code
            == 422
        )
        assert (
            client.post(
                url,
                json={
                    "id": "cmd-rejet-zero",
                    "store": "Magasin Test",
                    "lines": [{"sku": "TST-00053", "quantity": 0}],
                },
            ).status_code
            == 422
        )
        assert (
            client.post(
                url,
                json={"id": "cmd-rejet-vide", "store": "Magasin Test", "lines": []},
            ).status_code
            == 422
        )
        assert (
            client.post(
                url,
                json={
                    "id": existing_id,
                    "store": "Magasin Test",
                    "lines": [{"sku": "TST-00053", "quantity": 1}],
                },
            ).status_code
            == 409
        )

    assert orders_file.read_bytes() == before


def test_mysql_model_invariants_and_sql_structure(
    built_env: EnvironmentDataset, generated_dir: Path
) -> None:
    sql_text = (
        generated_dir / "mysql" / "IntraCore-Environnements-Test.sql"
    ).read_text(encoding="utf-8")
    assert "test-erreurs" not in sql_text
    assert sql_text.index(
        "CREATE DATABASE IF NOT EXISTS `intracore_essais`"
    ) > sql_text.index("IMPORT_REFUSE_SCHEMA_OCCUPE")
    assert sql_text.rstrip().endswith("DO RELEASE_LOCK(@atelier_verrou);")

    data_section = sql_text[sql_text.rindex("START TRANSACTION;") :]
    positions = [
        data_section.index(f"INSERT INTO {table} ") for table in MYSQL_ORDERED_TABLES
    ]
    assert positions == sorted(positions)

    # Invariants sur le modèle MySQL dérivé
    for site in built_env.sites:
        assert len(site.site.id) <= 16
        assert len(site.site.name) <= 100
        for vehicle in site.vehicles:
            assert len(vehicle.id) <= 24
            assert len(vehicle.model_id) <= 32

        internal_aisle_ids = {
            aisle.id for aisle in site.aisle_plan.aisles if aisle.kind == "internal"
        }
        for bay_id, sku in site.assignments.items():
            assert len(bay_id) <= 64
            assert len(sku) <= 24
            band = site.bay_band_map[bay_id]
            assert f"allee-{band}" in internal_aisle_ids

        # Somme des mouvements == quantité actuelle pour chaque palette
        sums: dict[int, int] = {pallet.numeric_id: 0 for pallet in site.pallets}
        for movement in site.movements:
            sums[movement.pallet_numeric_id] += movement.delta_units
        for pallet in site.pallets:
            assert sums[pallet.numeric_id] == pallet.pallet.quantity

        # Expéditions uniquement pour expediee, et expediee entièrement prélevée
        for order in site.orders:
            if order.state == "expediee":
                assert order.shipping_ref is not None and len(order.shipping_ref) <= 24
                assert order.filmed_at is not None and order.shipped_at is not None
                assert order.shipped_at >= order.filmed_at
                picked_by_sku: dict[str, int] = {}
                for pick in order.picks:
                    picked_by_sku[pick.sku] = (
                        picked_by_sku.get(pick.sku, 0) + pick.quantity
                    )
                expected = {line.sku: line.quantity for line in order.order.lines}
                assert picked_by_sku == expected
            else:
                assert order.shipping_ref is None
                assert order.filmed_at is None and order.shipped_at is None


def test_safety_refuses_unknown_nonempty_folder_and_real_state(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, built_env: EnvironmentDataset
) -> None:
    non_empty = tmp_path / "occupé"
    non_empty.mkdir()
    (non_empty / "notes.txt").write_text("ne pas toucher", encoding="utf-8")

    with pytest.raises(RuntimeError, match="marqueur"):
        write_backend_environment(built_env, non_empty, replace=False)
    with pytest.raises(RuntimeError, match="marqueur"):
        write_backend_environment(built_env, non_empty, replace=True)
    assert (non_empty / "notes.txt").exists()

    # Avec le marqueur, --remplacer est autorisé
    real_env = tmp_path / "env"
    write_backend_environment(built_env, real_env)
    (real_env / "obsolete.txt").write_text("ancien", encoding="utf-8")
    write_backend_environment(built_env, real_env, replace=True)
    assert not (real_env / "obsolete.txt").exists()

    # Refus d'écrire sur le vrai état local
    fake_local = tmp_path / "localappdata"
    monkeypatch.setenv("LOCALAPPDATA", str(fake_local))
    monkeypatch.delenv("INTRACORE_STATE_FILE", raising=False)
    protected_out = tmp_path / "prot"
    monkeypatch.setenv(
        "INTRACORE_STATE_FILE",
        str(protected_out / "backend" / "sites-v1.json"),
    )
    with pytest.raises(RuntimeError, match="état réel"):
        write_backend_environment(built_env, protected_out)


def test_launcher_uses_newest_intracore_exe_and_generates_simulations(
    generated_dir: Path,
) -> None:
    cmd_text = (generated_dir / "Lancer-IntraCore-Test.cmd").read_text(encoding="utf-8")
    expected_exe = str(resolve_default_intracore_exe().resolve())
    assert expected_exe in cmd_text
    assert (generated_dir / "Lancer-Trafic-Test.cmd").is_file()

    index = json.loads(
        (generated_dir / "simulations" / "index.json").read_text(encoding="utf-8")
    )
    by_slug = {entry["slug"]: entry for entry in index["simulations"]}
    assert by_slug["test-mini-complet"]["dispatched_orders"] == 1
    assert by_slug["test-mini-complet"]["blocked_phase"] is None
    assert by_slug["test-stock-reappro-chariot-5"]["replenished_pallets"] == 1
    assert by_slug["test-stock-reappro-chariot-5"]["dispatched_orders"] == 1
    assert by_slug["test-stock-cycle-6-phases"]["phases"] == [
        "receiving",
        "storage",
        "replenishment",
        "picking",
        "wrapping",
        "dispatch",
    ]
    assert by_slug["test-stock-rupture-bloquee"]["blocked_phase"] is not None
    assert by_slug["test-stock-rupture-bloquee"]["dispatched_orders"] == 0
    assert by_slug["test-standard-multi-allees"]["dispatched_orders"] == 1
    assert by_slug["test-commandes-contention"]["dispatched_orders"] == 1
    assert by_slug["test-commandes-massive-rejetee"]["status_code"] == 409


def test_live_traffic_driver_moves_robots_on_complete_sites(
    built_env: EnvironmentDataset, generated_dir: Path
) -> None:
    state_path = generated_dir / "backend" / "sites-v1.json"
    repository = SnapshotFile(state_path, state_path)

    with TestClient(create_app(repository=repository)) as client:
        for scenario in built_env.sites:
            if scenario.template != "complet":
                continue
            report = drive_traffic_in_client(client, scenario, steps=6, step_ms=250)
            assert report.ticks_executed == 6
            assert report.accepted_moves > 0
            assert report.vehicles_moved >= 2


def test_complete_sites_expose_parallel_docks_charging_reverse_dock_and_traffic(
    built_env: EnvironmentDataset, generated_dir: Path
) -> None:
    state_path = generated_dir / "backend" / "sites-v1.json"
    repository = SnapshotFile(state_path, state_path)
    expected_lanes = {
        "test-mini": 3,
        "test-stock": 4,
        "test-commandes": 4,
        "test-standard": 5,
        "test-grand": 10,
    }

    with TestClient(create_app(repository=repository)) as client:
        for scenario in built_env.sites:
            if scenario.template != "complet":
                continue
            sid = scenario.site.id
            layout = client.get(f"/api/v1/sites/{sid}/layout").json()
            elements = layout["elements"]

            rec_zone = next(z for z in elements if z["id"] == "reception")
            exp_zone = next(z for z in elements if z["id"] == "expedition")
            wrapping = next(z for z in elements if z["kind"] == "wrapping")
            for parent_id, access_side in (
                ("reception", "east"),
                ("expedition", "west"),
            ):
                lanes = sorted(
                    (
                        zone
                        for zone in elements
                        if zone["kind"] == "dock_bay"
                        and zone.get("parent_id") == parent_id
                    ),
                    key=lambda zone: zone["y_m"],
                )
                assert len(lanes) == expected_lanes[sid], sid
                assert {zone["access_side"] for zone in lanes} == {access_side}, sid
                assert len({(zone["x_m"], zone["length_m"]) for zone in lanes}) == 1
                assert all(
                    a["y_m"] + a["width_m"] <= b["y_m"] + 1e-6
                    for a, b in zip(lanes, lanes[1:], strict=False)
                )
                if parent_id == "reception":
                    assert all(
                        abs(
                            (zone["x_m"] + zone["length_m"])
                            - (rec_zone["x_m"] + rec_zone["length_m"])
                        )
                        < 1e-6
                        for zone in lanes
                    ), sid
                else:
                    assert all(
                        abs(zone["x_m"] - exp_zone["x_m"]) < 1e-6 for zone in lanes
                    ), sid
                    assert abs(wrapping["width_m"] - lanes[0]["width_m"]) < 1e-6, sid
                    assert wrapping["x_m"] - exp_zone["x_m"] <= 0.1 + 1e-6, sid

            charging_zones = [zone for zone in elements if zone["kind"] == "charging"]
            charging_bays = [
                zone for zone in elements if zone["kind"] == "charging_bay"
            ]
            assert len(charging_zones) == 1, sid
            assert len(charging_bays) >= len(scenario.vehicles), sid
            assert {bay["access_side"] for bay in charging_bays} == {"south"}, sid

            # Scénario de trafic rejouable depuis Simuler une commande
            scenarios_doc = client.get(
                f"/api/v1/sites/{sid}/simulation/scenarios"
            ).json()
            assert scenarios_doc["scenarios"], sid
            scenario_id = scenarios_doc["scenarios"][0]["id"]
            replay = client.post(
                f"/api/v1/sites/{sid}/simulation/scenarios/{scenario_id}/replay"
            )
            assert replay.status_code == 200, f"{sid}: {replay.text}"
            frames = replay.json()["frames"]
            assert len(frames) > 2, sid
            assert any(
                path["accepted"] for frame in frames[1:] for path in frame["paths"]
            ), sid
            assert all(not frame["alerts"] for frame in frames), sid

            # Fin de journée : tous les chariots obtiennent une place de recharge
            started = client.post(f"/api/v1/sites/{sid}/simulation/autopilot/start")
            assert started.status_code == 201, f"{sid}: {started.text}"
            session_id = started.json()["session_id"]
            ended = client.post(
                f"/api/v1/sites/{sid}/simulation/autopilot/end-shift",
                json={"session_id": session_id},
            )
            assert ended.status_code == 200, f"{sid}: {ended.text}"
            destinations = ended.json()["destinations"]
            assert len(destinations) == len(scenario.vehicles), sid
            assert all(
                dest["state"] == "charging_route" and dest["target_id"] is not None
                for dest in destinations
            ), f"{sid}: {destinations}"
            assert len({dest["target_id"] for dest in destinations}) == len(
                scenario.vehicles
            ), sid
            client.delete(
                f"/api/v1/sites/{sid}/simulation",
                params={"session_id": session_id},
            )

        # Les simulations pré-calculées expédiées doivent déposer en marche arrière sur un quai marqué
        for slug in (
            "test-mini-complet",
            "test-stock-reappro-chariot-5",
            "test-stock-cycle-6-phases",
            "test-standard-multi-allees",
            "test-commandes-contention",
        ):
            payload = json.loads(
                (generated_dir / "simulations" / f"{slug}.json").read_text(
                    encoding="utf-8"
                )
            )["replay"]
            assert payload["blocked"] is None, slug
            dispatch_event = payload["events"][-1]
            assert dispatch_event["phase"] == "dispatch", slug
            assert dispatch_event["dock_bay_id"] is not None, slug
            assert any(pose["speed_m_s"] < 0 for pose in dispatch_event["poses"]), slug
