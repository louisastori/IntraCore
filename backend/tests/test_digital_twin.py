from pathlib import Path

from fastapi.testclient import TestClient

from intracore.main import create_app
from intracore.site_management import SnapshotFile
from tests.test_site_management import EXAMPLE

DEMO_SIMULATION = "/api/v1/simulation-demo"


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
