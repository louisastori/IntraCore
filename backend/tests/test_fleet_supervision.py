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


def test_autopilot_drives_fleet_motion_and_respects_guards(tmp_path: Path) -> None:
    site_file = tmp_path / "state.json"
    with TestClient(create_app(repository=SnapshotFile(site_file, EXAMPLE))) as client:
        # Site sans véhicule -> 409
        empty = client.post(
            "/api/v1/sites/site-reserve/simulation/autopilot/start",
            json={"step_ms": 250},
        )
        assert empty.status_code == 409

        # Ouverture sur site-demo (1B + 5)
        started = client.post(
            f"{SITE_URL}/autopilot/start",
            json={"step_ms": 250},
        )
        assert started.status_code == 201, started.text
        body = started.json()
        session_id = body["session_id"]
        assert session_id
        assert body["traffic_enabled"] is True
        assert body["frame"]["tick"] == 0
        initial_poses = {
            v["id"]: (v["pose"]["x_m"], v["pose"]["y_m"])
            for v in body["frame"]["snapshot"]["vehicles"]
        }

        # Double ouverture refusée sans interrompre la session en cours
        duplicate = client.post(f"{SITE_URL}/autopilot/start", json={})
        assert duplicate.status_code == 409

        # Avancement sur plusieurs pas
        last = body
        for expected_tick in range(1, 5):
            stepped = client.post(
                f"{SITE_URL}/autopilot/step",
                json={"session_id": session_id},
            )
            assert stepped.status_code == 200, stepped.text
            last = stepped.json()
            assert last["frame"]["tick"] == expected_tick
            assert last["reservations"]

        final_poses = {
            v["id"]: (v["pose"]["x_m"], v["pose"]["y_m"])
            for v in last["frame"]["snapshot"]["vehicles"]
        }
        assert final_poses != initial_poses

        # Mauvais identifiant de session -> 409
        wrong = client.post(
            f"{SITE_URL}/autopilot/step",
            json={"session_id": "mauvaise-session"},
        )
        assert wrong.status_code == 409

        # Fermeture propre via DELETE /simulation
        closed = client.delete(SITE_URL, params={"session_id": session_id})
        assert closed.status_code == 204
        assert client.get(f"{SITE_URL}/supervision").json()["frame"] is None

        # Obstacle placé sur la trajectoire du 1B : le contrôleur de trafic bloque sans planter
        layout = {
            "schema_version": "1",
            "site_id": "site-demo",
            "elements": [
                {
                    "id": "barriere",
                    "kind": "obstacle",
                    "x_m": 6.2,
                    "y_m": 3.0,
                    "length_m": 1.0,
                    "width_m": 2.0,
                }
            ],
        }
        assert client.put(LAYOUT_ROUTE, json=layout).is_success
        restarted = client.post(f"{SITE_URL}/autopilot/start", json={"step_ms": 250})
        assert restarted.status_code == 201
        obs_session = restarted.json()["session_id"]
        alerts_seen = False
        for _ in range(6):
            step_res = client.post(
                f"{SITE_URL}/autopilot/step",
                json={"session_id": obs_session},
            )
            assert step_res.status_code == 200
            if step_res.json()["alerts"]:
                alerts_seen = True
                break
        assert alerts_seen
    assert not site_file.exists()
