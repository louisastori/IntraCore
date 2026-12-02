from pathlib import Path

from fastapi.testclient import TestClient

from intracore.main import create_app
from intracore.site_management import SnapshotFile
from tests.test_aisles import aisle
from tests.test_layout import EXAMPLE, LAYOUT_ROUTE
from tests.test_racks import PARAMETERS

SITE = "/api/v1/sites/site-demo"
AISLES = f"{SITE}/aisles"
RACK = f"{SITE}/rack-patterns/stock"
RACKS = {
    **PARAMETERS,
    "bays_per_row": 2,
    "row_gap_m": 3,
    "offset_x_m": 0,
    "offset_y_m": 1,
}
EMPTY = {"schema_version": "1", "site_id": "site-demo", "aisles": []}
NETWORK = {
    **EMPTY,
    "aisles": [
        aisle("axe-ouest", (4, 2), (4, 20), kind="main").model_dump(),
        aisle("axe-est", (13, 2), (13, 20), kind="main").model_dump(),
        aisle("interne", (5, 7.5), (12, 7.5), width=3).model_dump(),
    ],
}


def area(
    identifier: str, kind: str, x: float, y: float, length: float, width: float
) -> dict[str, object]:
    return {
        "id": identifier,
        "kind": kind,
        "x_m": x,
        "y_m": y,
        "length_m": length,
        "width_m": width,
    }


ZONES = [
    area("reception", "receiving", 0, 2, 3, 14),
    area("stock", "rack_area", 5, 4, 7, 11),
    area("expedition", "dispatch", 14, 2, 6, 14),
    area("filmage", "wrapping", 16, 7, 1, 1),
]
LAYOUT = {"schema_version": "1", "site_id": "site-demo", "elements": ZONES}


def test_preview_store_restart_remove_and_isolation(tmp_path: Path) -> None:
    repository = SnapshotFile(tmp_path / "state.json", EXAMPLE)
    with TestClient(create_app(repository=repository)) as client:
        assert client.get(AISLES).json() == {**EMPTY, "junctions": []}
        assert client.put(LAYOUT_ROUTE, json=LAYOUT).is_success
        assert client.put(RACK, json=RACKS).is_success
        preview = client.post(f"{AISLES}/preview", json=NETWORK)
        assert preview.is_success
        assert len(preview.json()["aisles"]) == 3
        assert len(preview.json()["junctions"]) == 2
        assert client.get(AISLES).json() == {**EMPTY, "junctions": []}
        assert client.put(AISLES, json=NETWORK).json() == preview.json()
        assert client.get("/api/v1/sites/site-reserve/aisles").json()["aisles"] == []

    with TestClient(create_app(repository=repository)) as client:
        assert client.get(LAYOUT_ROUTE).json() == LAYOUT
        assert client.get(AISLES).json() == preview.json()
        assert client.put(AISLES, json=EMPTY).json() == {**EMPTY, "junctions": []}


def test_conflicting_changes_preserve_all_saved_data(tmp_path: Path) -> None:
    repository = SnapshotFile(tmp_path / "state.json", EXAMPLE)
    with TestClient(create_app(repository=repository)) as client:
        assert client.put(LAYOUT_ROUTE, json=LAYOUT).is_success
        racks = client.put(RACK, json=RACKS)
        aisles = client.put(AISLES, json=NETWORK)
        assert racks.is_success and aisles.is_success
        wider = {
            **EMPTY,
            "aisles": [aisle("interne", (5, 7.5), (12, 7.5), width=4).model_dump()],
        }
        assert client.post(f"{AISLES}/preview", json=wider).status_code == 409
        assert client.put(AISLES, json=wider).status_code == 409
        assert (
            client.put(AISLES, json={**EMPTY, "site_id": "site-reserve"}).status_code
            == 409
        )
        site = client.get("/api/v1/sites").json()[0]
        shrunk = {**site, "dimensions": {**site["dimensions"], "width_m": 19}}
        assert client.put(SITE, json=shrunk).status_code == 409
        obstacle = area("barriere", "obstacle", 4, 5, 1, 1)
        assert (
            client.put(
                LAYOUT_ROUTE, json={**LAYOUT, "elements": [*ZONES, obstacle]}
            ).status_code
            == 409
        )
        assert client.put(RACK, json={**RACKS, "offset_y_m": 2}).status_code == 409
        assert client.get("/api/v1/sites").json()[0] == site
        assert client.get(LAYOUT_ROUTE).json() == LAYOUT
        assert client.get(f"{SITE}/rack-patterns").json()["patterns"] == [racks.json()]
        assert client.get(AISLES).json() == aisles.json()


def test_failed_aisle_write_keeps_previous_storage(tmp_path: Path) -> None:
    repository = SnapshotFile(tmp_path / "state.json", EXAMPLE)
    blocked = tmp_path / "state-aisles"
    blocked.write_text("fichier de tiers", encoding="utf-8")
    with TestClient(create_app(repository=repository)) as client:
        assert client.post(f"{AISLES}/preview", json=NETWORK).is_success
        assert client.put(AISLES, json=NETWORK).status_code == 500
        assert client.get(AISLES).json() == {**EMPTY, "junctions": []}
    assert blocked.read_text(encoding="utf-8") == "fichier de tiers"
