from http import HTTPStatus
from pathlib import Path

from fastapi.testclient import TestClient

from intracore.main import create_app
from intracore.site_management import SnapshotFile
from tests.test_layout import LAYOUT_ROUTE
from tests.test_pallet_inventory import PALLET, PALLETS
from tests.test_product_catalog import ARTICLE, PRODUCTS
from tests.test_rack_patterns import LAYOUT, RACK, ZONE
from tests.test_site_management import EXAMPLE, SITES

STOCK = f"{SITES}/site-demo/stock"
FORKLIFT = "chariot-5-demo"
BAY = "stock-row-1-bay-1"
GEOMETRY = {
    "orientation": "x",
    "rows": 1,
    "bays_per_row": 1,
    "bay_length_m": 1.3,
    "bay_depth_m": 0.9,
    "bay_gap_m": 0.05,
    "row_gap_m": 0,
    "offset_x_m": 0,
    "offset_y_m": 0,
    "level_heights_m": [0.0, 1.0],
}


def assign(client: TestClient, bay: str, sku: str | None) -> None:
    assert client.put(f"{STOCK}/bays/{bay}", json={"sku": sku}).is_success


def move(
    client: TestClient,
    pallet_id: str,
    bay: str,
    level: str | None,
    vehicle_id: str = FORKLIFT,
) -> int:
    location = None if level is None else {"bay_id": bay, "level_id": level}
    return client.put(
        f"{STOCK}/pallets/{pallet_id}",
        json={"vehicle_id": vehicle_id, "location": location},
    ).status_code


def test_one_hundred_distinct_references_in_one_row(tmp_path: Path) -> None:
    repository = SnapshotFile(tmp_path / "sites.json", EXAMPLE)
    with TestClient(create_app(repository=repository)) as client:
        site = client.get(SITES).json()[0]
        site["dimensions"]["length_m"] = 160.0
        assert client.put(f"{SITES}/site-demo", json=site).is_success
        wide = {**LAYOUT, "elements": [{**ZONE, "length_m": 140.0}]}
        assert client.put(LAYOUT_ROUTE, json=wide).is_success
        assert client.put(RACK, json={**GEOMETRY, "bays_per_row": 100}).is_success
        for index in range(1, 101):
            sku = f"REF-{index:03}"
            bay = f"stock-row-1-bay-{index}"
            pallet_id = f"pallet-{index}"
            assert client.put(
                f"{PRODUCTS}/{sku}", json={**ARTICLE, "sku": sku}
            ).is_success
            assert client.post(
                PALLETS, json={**PALLET, "id": pallet_id, "sku": sku}
            ).is_success
            assign(client, bay, sku)
            assert move(client, pallet_id, bay, "N1") == HTTPStatus.OK

    with TestClient(create_app(repository=repository)) as client:
        slots = client.get(STOCK).json()
        assert len(slots) == 200
        assert len({slot["sku"] for slot in slots}) == 100
        assert all(
            (slot["pallet_id"] is None) == (slot["level_id"] == "N0") for slot in slots
        )


def test_conflicts_and_removal_preserve_stock(tmp_path: Path) -> None:
    repository = SnapshotFile(tmp_path / "sites.json", EXAMPLE)
    with TestClient(create_app(repository=repository)) as client:
        assert client.put(LAYOUT_ROUTE, json=LAYOUT).is_success
        assert client.put(RACK, json=GEOMETRY).is_success
        assert client.put(f"{PRODUCTS}/A-001", json=ARTICLE).is_success
        assert client.post(PALLETS, json=PALLET).is_success
        assert client.post(
            PALLETS, json={**PALLET, "id": "pallet-2", "height_m": 1.1}
        ).is_success
        assign(client, BAY, "A-001")
        assert (
            move(client, "pallet-1", BAY, "N1", "chariot-1b-demo")
            == HTTPStatus.CONFLICT
        )
        assert move(client, "pallet-2", BAY, "N0") == HTTPStatus.CONFLICT
        assert move(client, "pallet-1", BAY, "N1") == HTTPStatus.OK
        assert move(client, "pallet-2", BAY, "N1") == HTTPStatus.CONFLICT
        assert client.delete(RACK).status_code == HTTPStatus.CONFLICT
        assert (
            client.put(RACK, json={**GEOMETRY, "level_heights_m": [0.0]}).status_code
            == HTTPStatus.CONFLICT
        )
        assert client.get(STOCK).json()[1]["pallet_id"] == "pallet-1"
        assert move(client, "pallet-1", BAY, None) == HTTPStatus.OK
        assign(client, BAY, None)
        assert client.delete(RACK).status_code == HTTPStatus.NO_CONTENT
