from http import HTTPStatus
from pathlib import Path

from fastapi.testclient import TestClient

from intracore.main import create_app
from intracore.site_management import SnapshotFile
from tests.test_layout import LAYOUT_ROUTE
from tests.test_pallet_inventory import PALLET, PALLETS
from tests.test_product_catalog import ARTICLE, PRODUCTS
from tests.test_rack_patterns import LAYOUT, RACK
from tests.test_rack_storage import BAY, FORKLIFT, GEOMETRY, STOCK, assign, move
from tests.test_site_management import EXAMPLE, SITES

REPLENISHMENT = f"{SITES}/site-demo/replenishment"


def prepare(client: TestClient) -> None:
    assert client.put(LAYOUT_ROUTE, json=LAYOUT).is_success
    assert client.put(RACK, json={**GEOMETRY, "bays_per_row": 2}).is_success
    assert client.put(f"{PRODUCTS}/A-001", json=ARTICLE).is_success
    assign(client, BAY, "A-001")


def test_forklift_replenishment_prefers_matching_bay(tmp_path: Path) -> None:
    repository = SnapshotFile(tmp_path / "sites.json", EXAMPLE)
    with TestClient(create_app(repository=repository)) as client:
        prepare(client)
        other = "stock-row-1-bay-2"
        assign(client, other, "A-001")
        for pallet_id, bay in (("pallet-2", other), ("pallet-1", BAY)):
            assert client.post(PALLETS, json={**PALLET, "id": pallet_id}).is_success
            assert move(client, pallet_id, bay, "N1") == HTTPStatus.OK
        url = f"{REPLENISHMENT}/{BAY}"
        assert client.get(REPLENISHMENT).json()[0]["pallet_id"] == "pallet-1"
        assert (
            client.post(url, json={"vehicle_id": "chariot-1b-demo"}).status_code
            == HTTPStatus.CONFLICT
        )
        assert (
            client.post(url, json={"vehicle_id": FORKLIFT}).json()["pallet_id"]
            == "pallet-1"
        )
        assert (
            client.post(url, json={"vehicle_id": FORKLIFT}).status_code
            == HTTPStatus.CONFLICT
        )

    with TestClient(create_app(repository=repository)) as client:
        slots = client.get(STOCK).json()
        assert [slot["pallet_id"] for slot in slots] == [
            "pallet-1",
            None,
            None,
            "pallet-2",
        ]


def test_incompatible_reserve_remains_at_height(tmp_path: Path) -> None:
    repository = SnapshotFile(tmp_path / "sites.json", EXAMPLE)
    with TestClient(create_app(repository=repository)) as client:
        prepare(client)
        assert client.post(PALLETS, json={**PALLET, "height_m": 1.1}).is_success
        assert move(client, "pallet-1", BAY, "N1") == HTTPStatus.OK
        [request] = client.get(REPLENISHMENT).json()
        assert request["status"] == "shortage"
        assert request["pallet_id"] is None
        response = client.post(f"{REPLENISHMENT}/{BAY}", json={"vehicle_id": FORKLIFT})
        assert response.status_code == HTTPStatus.CONFLICT
        assert client.get(STOCK).json()[1]["pallet_id"] == "pallet-1"
