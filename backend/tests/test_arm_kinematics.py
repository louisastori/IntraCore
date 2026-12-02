from math import pi

import pytest
from fastapi.testclient import TestClient

from intracore.main import create_app
from tests.test_robotic_arm import ARM, ARM_ROOT


def test_forward_inverse_returns_both_elbow_branches() -> None:
    angles = {"yaw_rad": 0.4, "shoulder_rad": 0.4, "elbow_rad": -0.8}
    with TestClient(create_app()) as client:
        direct = client.post(
            f"{ARM_ROOT}/forward", json={"model": ARM, "angles": angles}
        )
        assert direct.is_success
        point = direct.json()["tip"]
        response = client.post(
            f"{ARM_ROOT}/inverse",
            json={"model": ARM, "target": point, "reference": angles},
        )
        assert response.is_success
        solutions = response.json()
        assert len(solutions) == 2
        assert solutions[0] == pytest.approx(angles)
        assert solutions[1]["elbow_rad"] == pytest.approx(0.8)
        for solution in solutions:
            rolled = client.post(
                f"{ARM_ROOT}/forward", json={"model": ARM, "angles": solution}
            )
            assert rolled.json()["tip"] == pytest.approx(point, abs=1e-8)


def test_arm_handles_vertical_extension_and_rejects_bad_requests() -> None:
    arm = {**ARM, "shoulder_limit": {"min_rad": -pi / 2, "max_rad": pi / 2}}
    with TestClient(create_app()) as client:
        point = {"x_m": 0.2, "y_m": 0.1, "z_m": 1.8}
        inverse = client.post(
            f"{ARM_ROOT}/inverse", json={"model": arm, "target": point}
        )
        assert inverse.json() == [
            {"yaw_rad": 0.0, "shoulder_rad": pi / 2, "elbow_rad": 0.0}
        ]
        unreachable = client.post(
            f"{ARM_ROOT}/inverse", json={"model": arm, "target": {**point, "z_m": 2.0}}
        )
        assert unreachable.json() == []
        outside = client.post(
            f"{ARM_ROOT}/forward",
            json={
                "model": arm,
                "angles": {"yaw_rad": 0, "shoulder_rad": 0, "elbow_rad": 1.3},
            },
        )
        assert outside.status_code == 422
