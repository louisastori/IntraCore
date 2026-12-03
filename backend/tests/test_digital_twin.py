from dataclasses import replace
from pathlib import Path

from fastapi.testclient import TestClient

from intracore.main import create_app
from intracore.site_management import SnapshotFile
from tests.test_site_management import EXAMPLE

DEMO_SIMULATION = "/api/v1/simulation-demo"


def test_dispatch_with_marked_bay_requires_a_successful_reverse_placement() -> None:
    from intracore.digital_twin import run_twin
    from intracore.digital_twin_demo import demo_scenario
    from intracore.layout import LayoutKind

    base, settings = demo_scenario()
    report = run_twin(base, settings)
    assert report.blocked is None, report.blocked
    assert report.stats.dispatched_orders == 1
    event = report.events[-1]
    assert event.dock_bay_id == "depot-a"
    reverse = [frame for frame in event.poses if frame.speed_m_s < 0]
    assert len(reverse) > 2
    assert abs(reverse[-1].pose.heading_rad - reverse[0].pose.heading_rad) < 1e-6
    assert event.poses[-1].speed_m_s == 0
    assert any(0 < abs(frame.pose.heading_rad) < 3.1 for frame in event.poses)

    # Tester l’occupation et l’étroitesse sur un site ne disposant que de depot-a
    original = base.layout
    dock = next(zone for zone in original.elements if zone.kind == LayoutKind.DISPATCH)
    depot_a = next(zone for zone in original.elements if zone.id == "depot-a")
    without_dispatch_bays = tuple(
        zone
        for zone in original.elements
        if not (zone.kind == LayoutKind.DOCK_BAY and zone.parent_id == dock.id)
    )
    single_bay = replace(
        base,
        layout=original.model_copy(
            update={"elements": (*without_dispatch_bays, depot_a)}
        ),
    )
    full = settings.model_copy(update={"occupied_dock_bays": (depot_a.id,)})
    report = run_twin(single_bay, full)
    assert report.blocked is not None and report.blocked.phase == "dispatch"
    assert report.stats.dispatched_orders == 0
    narrow = depot_a.model_copy(update={"width_m": 0.6})
    report = run_twin(
        replace(
            single_bay,
            layout=original.model_copy(
                update={"elements": (*without_dispatch_bays, narrow)}
            ),
        ),
        settings,
    )
    assert report.blocked is not None and report.blocked.phase == "dispatch"
    assert report.stats.dispatched_orders == 0


def test_demo_replays_complete_flow_without_writes(tmp_path: Path) -> None:
    repository = SnapshotFile(tmp_path / "sites.json", EXAMPLE)
    with TestClient(create_app(repository=repository)) as client:
        response = client.get(DEMO_SIMULATION)
        assert response.is_success
        replay = response.json()
        assert client.get(DEMO_SIMULATION).json() == replay
        assert replay["blocked"] is None
        assert list(dict.fromkeys(event["phase"] for event in replay["events"])) == [
            "receiving",
            "storage",
            "replenishment",
            "picking",
            "wrapping",
            "dispatch",
        ]
        assert replay["stats"]["received_pallets"] == 2
        assert replay["stats"]["stored_pallets"] == 2
        assert replay["stats"]["replenished_pallets"] == 2
        assert replay["stats"]["picked_units"] == 3
        assert replay["stats"]["dispatched_orders"] == 1
        assert replay["stats"]["distance_1b_m"] > 0
        assert replay["stats"]["distance_5_m"] > 0
        elements = replay["layout"]["elements"]
        rec_bays = [
            z
            for z in elements
            if z["kind"] == "dock_bay" and z.get("parent_id") == "reception"
        ]
        exp_bays = [
            z
            for z in elements
            if z["kind"] == "dock_bay" and z.get("parent_id") == "expedition"
        ]
        chg_bays = [z for z in elements if z["kind"] == "charging_bay"]
        assert len(rec_bays) == 5
        assert len(exp_bays) == 5
        assert len(chg_bays) == 2
        rec_zone = next(z for z in elements if z["id"] == "reception")
        exp_zone = next(z for z in elements if z["id"] == "expedition")
        wrapping = next(z for z in elements if z["kind"] == "wrapping")
        # Les lignes de quai vont jusqu'aux axes de circulation et la filmeuse a la même largeur de ligne
        assert all(
            abs((z["x_m"] + z["length_m"]) - (rec_zone["x_m"] + rec_zone["length_m"]))
            < 1e-6
            for z in rec_bays
        )
        assert all(abs(z["x_m"] - exp_zone["x_m"]) < 1e-6 for z in exp_bays)
        assert abs(wrapping["width_m"] - exp_bays[0]["width_m"]) < 1e-6
        assert wrapping["x_m"] - exp_zone["x_m"] <= 0.1 + 1e-6
        assert (
            abs(
                (wrapping["x_m"] + wrapping["length_m"])
                - (exp_bays[0]["x_m"] + exp_bays[0]["length_m"])
            )
            < 1e-6
        )
        assert replay["events"][-1]["dock_bay_id"] == "depot-a"
        assert any(pose["speed_m_s"] < 0 for pose in replay["events"][-1]["poses"])
        assert all(
            before["end_ms"] == after["start_ms"]
            for before, after in zip(
                replay["events"], replay["events"][1:], strict=False
            )
        )
    assert list(tmp_path.iterdir()) == []


def test_insufficient_palette_blocks_before_shipping() -> None:
    from intracore.digital_twin import run_twin
    from intracore.digital_twin_demo import demo_scenario
    from intracore.pallet_packing import Deck

    scenario, settings = demo_scenario()
    compact = settings.model_copy(
        update={"pallet": Deck(length_m=0.1, width_m=0.1, height_m=0.1, max_load_kg=10)}
    )
    replay = run_twin(scenario, compact)
    assert replay.blocked is not None
    assert replay.blocked.phase == "picking"
    assert replay.stats.dispatched_orders == 0
    assert replay.stats.picked_units == 0
    assert scenario.inventory.locations == {}


def test_configured_site_replays_in_isolation(tmp_path: Path) -> None:
    from intracore.digital_twin_demo import demo_scenario

    scenario, settings = demo_scenario()
    repo = SnapshotFile(tmp_path / "sites.json", EXAMPLE)
    root = f"/api/v1/sites/{scenario.site.id}"
    with TestClient(create_app(repository=repo)) as client:
        assert client.post(
            "/api/v1/sites", json=scenario.site.model_dump(mode="json")
        ).is_success
        assert client.put(
            f"{root}/layout", json=scenario.layout.model_dump(mode="json")
        ).is_success
        for pattern in scenario.patterns:
            response = client.put(
                f"{root}/rack-patterns/{pattern.zone_id}",
                json=pattern.parameters.model_dump(mode="json"),
            )
            assert response.is_success
        assert client.put(
            f"{root}/aisles",
            json={
                "schema_version": "1",
                "site_id": scenario.site.id,
                "aisles": [
                    aisle.definition.model_dump(mode="json")
                    for aisle in scenario.aisles.aisles
                ],
            },
        ).is_success
        for sku, product in scenario.products.items():
            assert client.put(
                f"/api/v1/products/{sku}", json=product.model_dump(mode="json")
            ).is_success
        for pallet in scenario.inventory.pallets:
            assert client.post(
                f"{root}/pallets", json=pallet.model_dump(mode="json")
            ).is_success
        for bay, sku in scenario.inventory.assignments.items():
            assert client.put(f"{root}/stock/bays/{bay}", json={"sku": sku}).is_success
        assert client.post(
            f"{root}/orders", json=scenario.order.model_dump(mode="json")
        ).is_success
        inventory = client.get(f"{root}/pallets").json()
        endpoint = f"{root}/orders/{scenario.order.id}/simulation"
        result = client.post(endpoint, json=settings.model_dump(mode="json"))
        assert result.is_success
        assert result.json()["stats"] == client.get(DEMO_SIMULATION).json()["stats"]
        assert client.get(f"{root}/pallets").json() == inventory
        assert client.get(f"{root}/orders/{scenario.order.id}/picks").json() == []


def test_default_site_order_simulation_replays_blocks_and_validates(
    tmp_path: Path,
) -> None:
    from intracore.digital_twin_demo import demo_scenario

    scenario, _ = demo_scenario()
    repo = SnapshotFile(tmp_path / "sites.json", EXAMPLE)
    root = f"/api/v1/sites/{scenario.site.id}"
    with TestClient(create_app(repository=repo)) as client:
        assert (
            client.post(
                "/api/v1/sites/inconnu/orders/cmd-1/simulation/default"
            ).status_code
            == 404
        )
        assert client.post(
            "/api/v1/sites", json=scenario.site.model_dump(mode="json")
        ).is_success
        for sku, product in scenario.products.items():
            assert client.put(
                f"/api/v1/products/{sku}", json=product.model_dump(mode="json")
            ).is_success
        assert client.post(
            f"{root}/orders", json=scenario.order.model_dump(mode="json")
        ).is_success
        # Site incomplet (sans plan ni allées) -> 409
        incomplete = client.post(
            f"{root}/orders/{scenario.order.id}/simulation/default"
        )
        assert incomplete.status_code == 409

        # Compléter le plan, les racks, les allées et les palettes en réception
        assert client.put(
            f"{root}/layout", json=scenario.layout.model_dump(mode="json")
        ).is_success
        for pattern in scenario.patterns:
            assert client.put(
                f"{root}/rack-patterns/{pattern.zone_id}",
                json=pattern.parameters.model_dump(mode="json"),
            ).is_success
        assert client.put(
            f"{root}/aisles",
            json={
                "schema_version": "1",
                "site_id": scenario.site.id,
                "aisles": [
                    aisle.definition.model_dump(mode="json")
                    for aisle in scenario.aisles.aisles
                ],
            },
        ).is_success
        for bay, sku in scenario.inventory.assignments.items():
            assert client.put(f"{root}/stock/bays/{bay}", json={"sku": sku}).is_success

        # Commande inexistante -> 404
        assert (
            client.post(f"{root}/orders/inexistante/simulation/default").status_code
            == 404
        )

        # Rupture totale (aucune palette) -> 200 bloqué, aucune expédition
        shortage = client.post(f"{root}/orders/{scenario.order.id}/simulation/default")
        assert shortage.status_code == 200
        assert shortage.json()["blocked"] is not None
        assert shortage.json()["stats"]["dispatched_orders"] == 0

        # Réceptionner les palettes : les arrivages automatiques complètent les 6 phases
        for pallet in scenario.inventory.pallets:
            assert client.post(
                f"{root}/pallets", json=pallet.model_dump(mode="json")
            ).is_success
        before_inventory = client.get(f"{root}/pallets").json()
        replayed = client.post(f"{root}/orders/{scenario.order.id}/simulation/default")
        assert replayed.status_code == 200, replayed.text
        body = replayed.json()
        assert body["blocked"] is None
        assert body["stats"]["dispatched_orders"] == 1
        assert body["stats"]["stored_pallets"] == 2
        assert body["stats"]["replenished_pallets"] == 2
        assert body["stats"]["picked_units"] == 3
        assert client.get(f"{root}/pallets").json() == before_inventory

        # Commande dépassant 256 unités -> 409
        assert client.post(
            f"{root}/orders",
            json={
                "id": "commande-geante",
                "store": "Magasin Test",
                "lines": [{"sku": "DEMO-A", "quantity": 300}],
            },
        ).is_success
        oversized = client.post(f"{root}/orders/commande-geante/simulation/default")
        assert oversized.status_code == 409
