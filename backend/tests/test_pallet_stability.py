from fastapi.testclient import TestClient

from intracore.main import create_app
from tests.test_pallet_packing import CUBE, DECK, PACKING


def test_stability_reports_transmitted_mass_on_two_supports() -> None:
    top = {**CUBE, "length_m": 1.0, "mass_kg": 8.0}
    small = {**CUBE, "max_top_load_kg": 3.0}
    with TestClient(create_app()) as client:
        items = [
            {"id": name, "product": product}
            for name, product in (
                ("base-one", small),
                ("base-two", small),
                ("top", top),
            )
        ]
        packing = client.post(PACKING, json={"pallet": DECK, "items": items}).json()
        result = client.post(
            f"{PACKING}/stability",
            json={"pallet": DECK, "placements": packing["placements"]},
        )
        assert result.is_success
        report = result.json()
        assert report["top_loads_kg"] == {"base-one": 4.0, "base-two": 4.0, "top": 0.0}
        assert report["stable"] is False
        assert report["center_of_mass"]["x_m"] == 0.5
        assert [issue["code"] for issue in report["issues"]] == [
            "over_capacity",
            "over_capacity",
        ]


def test_stable_packing_does_not_stack_on_fragile_or_unknown_articles() -> None:
    with TestClient(create_app()) as client:
        for capacity in (0, None, 4):
            pallet = {**DECK, "length_m": 0.5}
            items = [
                {
                    "id": f"unit-{index}",
                    "product": {**CUBE, "max_top_load_kg": capacity},
                }
                for index in range(2)
            ]
            result = client.post(
                f"{PACKING}/stable", json={"pallet": pallet, "items": items}
            )
            assert result.is_success
            assert result.json()["unplaced"] == (["unit-1"] if not capacity else [])
