from fastapi.testclient import TestClient

from intracore.main import create_app
from tests.test_product_catalog import ARTICLE

PACKING = "/api/v1/pallet-packing"
DECK = {"length_m": 1.0, "width_m": 0.5, "height_m": 1.0, "max_load_kg": 12.0}
CUBE = {**ARTICLE, "length_m": 0.5, "width_m": 0.5, "height_m": 0.5, "mass_kg": 2.0}


def test_packing_covers_two_base_positions_and_stacks_one() -> None:
    request = {
        "pallet": DECK,
        "items": [{"id": f"unit-{index}", "product": CUBE} for index in range(3)],
    }
    with TestClient(create_app()) as client:
        result = client.post(PACKING, json=request)
        assert result.is_success
        layout = result.json()
        assert [item["box"]["z_m"] for item in layout["placements"]] == [0, 0, 0.5]
        assert layout["placements"][1]["box"]["x_m"] == 0.5
        assert layout["unplaced"] == []
        assert layout["mass_kg"] == 6
        assert client.post(PACKING, json=request).json() == layout


def test_orientation_and_weight_limits_leave_explicit_unplaced_units() -> None:
    long = {**CUBE, "length_m": 0.5, "width_m": 0.5, "height_m": 0.9}
    request = {
        "pallet": {**DECK, "height_m": 0.5, "max_load_kg": 3},
        "items": [
            {"id": "upright", "product": long},
            {"id": "rotatable", "product": {**long, "orientation": "any"}},
            {"id": "excess", "product": CUBE},
        ],
    }
    with TestClient(create_app()) as client:
        response = client.post(PACKING, json=request)
        assert response.is_success
        result = response.json()
        assert result["unplaced"] == ["upright", "excess"]
        [chosen] = result["placements"]
        assert chosen["item"]["id"] == "rotatable"
        assert chosen["box"]["height_m"] == 0.5
