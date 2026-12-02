from pathlib import Path

from fastapi.testclient import TestClient

from intracore.main import create_app
from intracore.site_management import SnapshotFile
from tests.test_layout import EXAMPLE, LAYOUT_ROUTE
from tests.test_simulation_clock import COMMAND, SITE_URL, VEHICLE
from tests.test_vehicle_kinematics import kinematics


def test_monitored_motion_keeps_a_blocked_pose_and_publishes_the_alert(
    tmp_path: Path,
) -> None:
    profiles = {
        identifier: kinematics().model_dump(mode="json")
        for identifier in (VEHICLE, "chariot-5-demo")
    }
    settings = {
        "step_ms": 250,
        "traffic_enabled": True,
        "profiles": profiles,
    }
    site_file = tmp_path / "state.json"
    with TestClient(create_app(repository=SnapshotFile(site_file, EXAMPLE))) as client:
        layout = {
            "schema_version": "1",
            "site_id": "site-demo",
            "elements": [
                {
                    "id": "barriere",
                    "kind": "obstacle",
                    "x_m": 9,
                    "y_m": 3.3,
                    "length_m": 1,
                    "width_m": 1.5,
                }
            ],
        }
        assert client.put(LAYOUT_ROUTE, json=layout).is_success
        assert client.get(f"{SITE_URL}/supervision").json()["frame"] is None
        missing = {**settings, "profiles": {VEHICLE: profiles[VEHICLE]}}
        assert client.post(SITE_URL, json=missing).status_code == 422
        opened = client.post(SITE_URL, json=settings)
        assert opened.status_code == 201
        request = {
            "session_id": opened.json()["session_id"],
            "expected_tick": 0,
            "commands": {VEHICLE: COMMAND.model_dump()},
        }
        assert client.post(f"{SITE_URL}/step", json=request).is_success
        allowed = client.get(f"{SITE_URL}/supervision").json()
        assert allowed["frame"]["snapshot"]["vehicles"][0]["pose"]["x_m"] == 5.5
        assert len(allowed["reservations"]) == 1
        assert allowed["paths"][0]["accepted"]

        assert client.post(
            f"{SITE_URL}/step", json={**request, "expected_tick": 1}
        ).is_success
        stopped = client.get(f"{SITE_URL}/supervision").json()
        assert stopped["frame"]["tick"] == 2
        assert stopped["frame"]["snapshot"]["vehicles"][0]["pose"]["x_m"] == 5.5
        assert not stopped["paths"][0]["accepted"]
        assert stopped["alerts"][0]["other_id"] == "zone:barriere"
        assert (
            client.get("/api/v1/sites/site-reserve/simulation/supervision").json()[
                "frame"
            ]
            is None
        )
        assert client.get(LAYOUT_ROUTE).json() == layout
    assert not site_file.exists()
