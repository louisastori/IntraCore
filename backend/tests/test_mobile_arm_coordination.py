import json
from http import HTTPStatus
from pathlib import Path

from fastapi.testclient import TestClient

from intracore.main import create_app
from intracore.site_management import SnapshotFile
from tests.test_aisle_configuration import AISLES, EMPTY
from tests.test_aisles import aisle
from tests.test_rack_storage import FORKLIFT, STOCK
from tests.test_robotic_arm import ARM
from tests.test_robotic_picking import PICK, prepare_pick
from tests.test_simulation_clock import SITE_URL
from tests.test_site_management import EXAMPLE
from tests.test_store_orders import ORDERS
from tests.test_vehicle_kinematics import kinematics

COORDINATED = f"{ORDERS}/commande-1/coordinated-picks"
VEHICLE = "chariot-1b-demo"
POSITIONED_ARM = {
    **ARM,
    "mount": {"x_m": 0.0, "y_m": 0.0, "z_m": 0.8},
    "upper_length_m": 1.15,
    "forearm_length_m": 1.0,
    "elbow_limit": {"min_rad": -2.7, "max_rad": 2.7},
}


def docked_repository(tmp_path: Path) -> SnapshotFile:
    demo = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    demo["vehicles"][0]["pose"] = {"x_m": 10.65, "y_m": 8.5, "heading_rad": 0.0}
    demo["vehicles"][1]["pose"] = {"x_m": 25.0, "y_m": 6.0, "heading_rad": 0.0}
    path = tmp_path / "demo.json"
    path.write_text(json.dumps(demo), encoding="utf-8")
    return SnapshotFile(tmp_path / "sites.json", path)


def test_coordinated_picking_uses_stationary_pose_and_checks_side(
    tmp_path: Path,
) -> None:
    with TestClient(create_app(repository=docked_repository(tmp_path))) as client:
        prepare_pick(client)
        corridor = aisle("interne", (5, 8), (20, 8), width=3).model_dump()
        assert client.put(AISLES, json={**EMPTY, "aisles": [corridor]}).is_success
        started = client.post(
            SITE_URL,
            json={
                "step_ms": 250,
                "traffic_enabled": True,
                "profiles": {
                    vehicle: kinematics().model_dump(mode="json")
                    for vehicle in (VEHICLE, FORKLIFT)
                },
            },
        )
        assert started.is_success
        request = {
            "session_id": started.json()["session_id"],
            "expected_tick": 0,
            "pick_id": PICK["pick_id"],
            "vehicle_id": VEHICLE,
            "model": POSITIONED_ARM,
            "bay_id": PICK["bay_id"],
            "side": "left",
            "destination": {"x_m": 1.6, "y_m": 0.0, "z_m": 0.85},
        }
        assert (
            client.post(COORDINATED, json={**request, "side": "right"}).status_code
            == HTTPStatus.CONFLICT
        )
        step = {
            "session_id": request["session_id"],
            "expected_tick": 0,
            "commands": {
                VEHICLE: {"speed_m_s": 0.2, "steering_rad": 0, "load": "unladen"}
            },
        }
        assert client.post(f"{SITE_URL}/step", json=step).is_success
        assert client.post(COORDINATED, json=request).status_code == HTTPStatus.CONFLICT
        assert (
            client.post(COORDINATED, json={**request, "expected_tick": 1}).status_code
            == HTTPStatus.CONFLICT
        )
        assert client.get(STOCK).json()[0]["quantity"] == 1
        assert client.post(
            f"{SITE_URL}/step", json={**step, "expected_tick": 1, "commands": {}}
        ).is_success
        response = client.post(COORDINATED, json={**request, "expected_tick": 2})
        assert response.status_code == HTTPStatus.CREATED, response.text
        assert client.get(STOCK).json()[0]["pallet_id"] is None
