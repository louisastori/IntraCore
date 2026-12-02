from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from intracore.domain import WarehouseSnapshot
from intracore.main import create_app
from intracore.simulation_clock import SimulationClock, SimulationEngine
from intracore.site_management import SnapshotFile
from intracore.vehicle_kinematics import MotionCommand
from tests.test_layout import EXAMPLE
from tests.test_vehicle_kinematics import kinematics

VEHICLE = "chariot-1b-demo"
SITE_URL = "/api/v1/sites/site-demo/simulation"
COMMAND = MotionCommand(speed_m_s=2, steering_rad=0, load="unladen")


def test_fixed_time_and_pose_are_reproducible() -> None:
    snapshot = WarehouseSnapshot.model_validate_json(
        EXAMPLE.read_text(encoding="utf-8")
    )
    engine = SimulationEngine(SimulationClock(step_ms=250), {VEHICLE: kinematics()})
    initial = engine.initial(snapshot)
    step = engine.advance(initial, {VEHICLE: COMMAND})
    result = engine.advance(step, {VEHICLE: COMMAND})
    assert result == engine.advance(
        engine.advance(initial, {VEHICLE: COMMAND}), {VEHICLE: COMMAND}
    )
    assert (result.tick, result.elapsed_ms) == (2, 500)
    assert result.snapshot.vehicles[0].pose.x_m == snapshot.vehicles[0].pose.x_m + 1
    assert result.snapshot.vehicles[1] == snapshot.vehicles[1]
    with pytest.raises(ValueError):
        engine.advance(initial, {"absent": COMMAND})
    assert initial.snapshot == snapshot


def test_local_session_rejects_replayed_steps_and_preserves_storage(
    tmp_path: Path,
) -> None:
    site_file = tmp_path / "state.json"
    settings = {
        "step_ms": 250,
        "profiles": {VEHICLE: kinematics().model_dump(mode="json")},
    }
    with TestClient(create_app(repository=SnapshotFile(site_file, EXAMPLE))) as client:
        original = client.get("/api/v1/snapshot").json()
        assert client.get(SITE_URL).status_code == 404
        assert (
            client.post(
                "/api/v1/sites/site-reserve/simulation", json=settings
            ).status_code
            == 422
        )
        opening = client.post(SITE_URL, json=settings)
        assert opening.status_code == 201
        session_id = opening.json()["session_id"]
        assert len(opening.json()["frame"]["snapshot"]["sites"]) == 1
        assert client.post(SITE_URL, json=settings).status_code == 409
        request = {
            "session_id": session_id,
            "expected_tick": 0,
            "commands": {VEHICLE: COMMAND.model_dump()},
        }
        moved = client.post(f"{SITE_URL}/step", json=request)
        assert moved.is_success
        assert moved.json()["frame"]["tick"] == 1
        assert moved.json()["frame"]["snapshot"]["vehicles"][0]["pose"]["x_m"] == 5.5
        assert client.post(f"{SITE_URL}/step", json=request).status_code == 409
        bad = {
            **request,
            "expected_tick": 1,
            "commands": {VEHICLE: {**COMMAND.model_dump(), "speed_m_s": 9}},
        }
        assert client.post(f"{SITE_URL}/step", json=bad).status_code == 422
        assert client.get(SITE_URL).json() == moved.json()
        assert (
            client.delete(SITE_URL, params={"session_id": "obsolete"}).status_code
            == 409
        )
        assert (
            client.delete(SITE_URL, params={"session_id": session_id}).status_code
            == 204
        )
        replacement = client.post(SITE_URL, json=settings)
        assert replacement.status_code == 201
        assert client.post(f"{SITE_URL}/step", json=request).status_code == 409
        assert client.get("/api/v1/snapshot").json() == original
    assert not site_file.exists()
