from http import HTTPStatus
from pathlib import Path

from fastapi.testclient import TestClient

from intracore.main import create_app
from intracore.site_management import SnapshotFile
from tests.test_pallet_inventory import PALLET, PALLETS
from tests.test_rack_storage import BAY, STOCK, move
from tests.test_replenishment import REPLENISHMENT, prepare
from tests.test_robotic_arm import ARM
from tests.test_site_management import EXAMPLE
from tests.test_store_orders import ORDER, ORDERS

PICKS = f"{ORDERS}/commande-1/picks"
PICK = {
    "pick_id": "unite-1",
    "vehicle_id": "chariot-1b-demo",
    "bay_id": BAY,
    "model": ARM,
    "source": {"x_m": 1.1, "y_m": 0.1, "z_m": 0.8},
    "destination": {"x_m": 1.05, "y_m": 0.4, "z_m": 0.85},
}


def prepare_pick(client: TestClient, available: int = 1) -> None:
    prepare(client)
    assert client.post(PALLETS, json={**PALLET, "quantity": available}).is_success
    assert move(client, "pallet-1", BAY, "N0") == HTTPStatus.OK
    order = {**ORDER, "lines": [{"sku": "A-001", "quantity": 1}]}
    assert client.post(ORDERS, json=order).is_success


def test_last_pick_frees_the_slot_and_replays_after_restart(tmp_path: Path) -> None:
    repository = SnapshotFile(tmp_path / "sites.json", EXAMPLE)
    with TestClient(create_app(repository=repository)) as client:
        prepare_pick(client)
        first = client.post(PICKS, json=PICK)
        assert first.status_code == HTTPStatus.CREATED
        assert first.json()["remaining_on_pallet"] == 0
        assert client.get(STOCK).json()[0]["pallet_id"] is None
        assert client.get(REPLENISHMENT).json()[0]["status"] == "shortage"

    with TestClient(create_app(repository=repository)) as client:
        assert client.post(PICKS, json=PICK).json() == first.json()
        assert client.get(PICKS).json() == [first.json()]
        assert move(client, "pallet-1", BAY, "N0") == HTTPStatus.CONFLICT
        other = {**PICK, "vehicle_id": "chariot-5-demo"}
        assert client.post(PICKS, json=other).status_code == HTTPStatus.CONFLICT


def test_out_of_reach_and_overpick_cannot_decrement_stock(tmp_path: Path) -> None:
    repository = SnapshotFile(tmp_path / "sites.json", EXAMPLE)
    with TestClient(create_app(repository=repository)) as client:
        prepare_pick(client, 2)
        unreachable = {**PICK, "destination": {"x_m": 8, "y_m": 0, "z_m": 0}}
        assert client.post(PICKS, json=unreachable).status_code == HTTPStatus.CONFLICT
        too_heavy = {**PICK, "model": {**ARM, "payload_kg": 0.4}}
        assert client.post(PICKS, json=too_heavy).status_code == HTTPStatus.CONFLICT
        assert client.get(PICKS).json() == []
        assert client.get(STOCK).json()[0]["quantity"] == 2
        assert client.post(PICKS, json=PICK).is_success
        assert (
            client.post(PICKS, json={**PICK, "pick_id": "unite-2"}).status_code
            == HTTPStatus.CONFLICT
        )
        assert client.get(STOCK).json()[0]["quantity"] == 1
