from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

from intracore.main import create_app
from intracore.robotic_arm import ArmModel, JointAngles

ARM = {
    "mount": {"x_m": 0.2, "y_m": 0.1, "z_m": 0.8},
    "upper_length_m": 0.6,
    "forearm_length_m": 0.4,
    "upper_radius_m": 0.04,
    "forearm_radius_m": 0.03,
    "payload_kg": 5.0,
    "yaw_limit": {"min_rad": -3.141592653589793, "max_rad": 3.141592653589793},
    "shoulder_limit": {"min_rad": -1.5, "max_rad": 1.5},
    "elbow_limit": {"min_rad": -1.0, "max_rad": 1.0},
}
ARM_ROOT = "/api/v1/robotic-arm"


def test_reference_geometry_respects_mount_and_dimensions() -> None:
    with TestClient(create_app()) as client:
        response = client.post(f"{ARM_ROOT}/reference", json=ARM)
        assert response.is_success
        upper, forearm = response.json()
        assert upper["start"] == ARM["mount"]
        assert upper["end"] == forearm["start"]
        assert forearm["end"] == pytest.approx({"x_m": 1.2, "y_m": 0.1, "z_m": 0.8})
        assert upper["radius_m"] == 0.04


def test_invalid_dimensions_and_joint_limits_are_rejected() -> None:
    with TestClient(create_app()) as client:
        for invalid in (
            {"forearm_length_m": 0},
            {"payload_kg": -1},
            {"upper_radius_m": 0},
            {"elbow_limit": {"min_rad": 1, "max_rad": -1}},
        ):
            model = {**deepcopy(ARM), **invalid}
            assert client.post(f"{ARM_ROOT}/reference", json=model).status_code == 422


def test_joint_limits_include_endpoints() -> None:
    model = ArmModel.model_validate(ARM)
    assert model.accepts(JointAngles(yaw_rad=0, shoulder_rad=0, elbow_rad=1))
    assert not model.accepts(JointAngles(yaw_rad=0, shoulder_rad=0, elbow_rad=1.2))
