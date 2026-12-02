from pathlib import Path

from fastapi.testclient import TestClient

from intracore.main import create_app
from intracore.site_management import SnapshotFile
from tests.test_aisle_configuration import AISLES, EMPTY
from tests.test_aisles import aisle
from tests.test_pallet_inventory import PALLET, PALLETS
from tests.test_pallet_packing import CUBE, DECK
from tests.test_product_catalog import PRODUCTS
from tests.test_rack_storage import BAY, STOCK, assign, move
from tests.test_replenishment import prepare
from tests.test_site_management import EXAMPLE
from tests.test_store_orders import ORDER, ORDERS

PLAN = f"{ORDERS}/commande-1/plan"


def test_pick_route_follows_directions_and_reports_packing_limit(
    tmp_path: Path,
) -> None:
    repo = SnapshotFile(tmp_path / "sites.json", EXAMPLE)
    with TestClient(create_app(repository=repo)) as client:
        prepare(client)
        corridor = aisle("interne", (5, 8), (20, 8), width=3).model_dump()
        assert client.put(AISLES, json={**EMPTY, "aisles": [corridor]}).is_success
        other = "stock-row-1-bay-2"
        for bay, sku, pallet in (
            (BAY, "A-001", "pallet-1"),
            (other, "B-002", "pallet-2"),
        ):
            assert client.put(f"{PRODUCTS}/{sku}", json={**CUBE, "sku": sku}).is_success
            assign(client, bay, sku)
            assert client.post(
                PALLETS, json={**PALLET, "id": pallet, "sku": sku, "quantity": 1}
            ).is_success
            assert move(client, pallet, bay, "N0") == 200
        assert client.post(ORDERS, json=ORDER).is_success
        stock = client.get(STOCK).json()
        request = {
            "start": {"x_m": 5, "y_m": 8.75},
            "finish": {"x_m": 20, "y_m": 8.75},
            "serpentine": {"order": ["interne"], "first_forward": True},
            "pallet": {**DECK, "length_m": 0.5, "height_m": 0.5},
        }
        response = client.post(PLAN, json=request)
        assert response.is_success
        plan = response.json()
        assert plan["distance_m"] == 15
        assert plan["finish_reachable"] is True
        assert [stop["bay_id"] for stop in plan["stops"]] == [BAY, other]
        assert plan["missing"] == {"A-001": 2}
        assert plan["packing"]["unplaced"] == ["unit-2"]
        reverse = {
            **request,
            "serpentine": {"order": ["interne"], "first_forward": False},
        }
        blocked = client.post(PLAN, json=reverse).json()
        assert blocked["finish_reachable"] is False
        assert blocked["stops"] == []
        reachable = client.post(
            PLAN,
            json={**reverse, "start": request["finish"], "finish": request["start"]},
        ).json()
        assert [stop["bay_id"] for stop in reachable["stops"]] == [other, BAY]
        assert client.get(STOCK).json() == stock
