from http import HTTPStatus
from pathlib import Path

from fastapi.testclient import TestClient

from intracore.layout import LayoutFiles, SiteLayout
from intracore.main import create_app
from intracore.site_management import SnapshotFile
from tests.test_layout import EXAMPLE, LAYOUT_ROUTE
from tests.test_racks import PARAMETERS

PATTERNS = "/api/v1/sites/site-demo/rack-patterns"
RACK = f"{PATTERNS}/stock"
ZONE = {
    "id": "stock",
    "kind": "rack_area",
    "x_m": 10.0,
    "y_m": 10.0,
    "length_m": 8.0,
    "width_m": 8.0,
}
LAYOUT = {"schema_version": "1", "site_id": "site-demo", "elements": [ZONE]}


def test_preview_persistence_and_removal(tmp_path: Path) -> None:
    repository = SnapshotFile(tmp_path / "state.json", EXAMPLE)
    with TestClient(create_app(repository=repository)) as client:
        assert client.get(PATTERNS).json() == {
            "schema_version": "1",
            "site_id": "site-demo",
            "patterns": [],
        }
        assert client.post(f"{RACK}/preview", json=PARAMETERS).status_code == 404
        assert client.put(LAYOUT_ROUTE, json=LAYOUT).status_code == HTTPStatus.OK
        preview = client.post(f"{RACK}/preview", json=PARAMETERS)
        assert preview.status_code == HTTPStatus.OK
        assert len(preview.json()["bays"]) == 6
        assert client.get(PATTERNS).json()["patterns"] == []
        assert client.put(RACK, json=PARAMETERS).json() == preview.json()
        assert (
            client.get("/api/v1/sites/site-reserve/rack-patterns").json()["patterns"]
            == []
        )

    with TestClient(create_app(repository=repository)) as client:
        assert client.get(PATTERNS).json()["patterns"] == [preview.json()]
        moved = {**LAYOUT, "elements": [{**ZONE, "x_m": 12.0}]}
        assert client.put(LAYOUT_ROUTE, json=moved).status_code == HTTPStatus.OK
        persisted = client.get(PATTERNS).json()["patterns"][0]
        previous_bay = preview.json()["bays"][0]
        assert persisted["bays"][0]["id"] == previous_bay["id"]
        assert persisted["bays"][0]["x_m"] == previous_bay["x_m"] + 2.0
        assert client.delete(RACK).status_code == HTTPStatus.NO_CONTENT
        assert client.delete(RACK).status_code == HTTPStatus.NO_CONTENT
        assert client.put(LAYOUT_ROUTE, json={**LAYOUT, "elements": []}).is_success
        assert client.get(PATTERNS).json()["patterns"] == []


def test_rejected_updates_preserve_the_plan_and_patterns(tmp_path: Path) -> None:
    repository = SnapshotFile(tmp_path / "state.json", EXAMPLE)
    with TestClient(create_app(repository=repository)) as client:
        obstacle = {
            "id": "barriere",
            "kind": "obstacle",
            "x_m": 10.0,
            "y_m": 10.0,
            "length_m": 1.0,
            "width_m": 1.0,
        }
        initial = {**LAYOUT, "elements": [ZONE, obstacle]}
        # Older plans could persist a rack area containing an obstacle.
        LayoutFiles(repository.path).save(SiteLayout.model_validate(initial))
        saved = client.put(RACK, json=PARAMETERS)
        assert saved.is_success
        blocked = {**PARAMETERS, "offset_x_m": 0.0, "offset_y_m": 0.0}
        assert client.post(f"{RACK}/preview", json=blocked).status_code == 409
        assert client.put(RACK, json=blocked).status_code == 409
        assert client.put(RACK, json={**PARAMETERS, "rows": False}).status_code == 422
        for elements in (
            [obstacle],
            [{**ZONE, "id": "renamed"}, obstacle],
            [{**ZONE, "kind": "receiving"}, obstacle],
            [{**ZONE, "length_m": 7.5}, obstacle],
            [ZONE, {**obstacle, "x_m": 11.0}],
        ):
            assert (
                client.put(
                    LAYOUT_ROUTE, json={**LAYOUT, "elements": elements}
                ).status_code
                == HTTPStatus.CONFLICT
            )
        site = client.get("/api/v1/sites").json()[0]
        low = {**site, "dimensions": {**site["dimensions"], "height_m": 2.7}}
        assert client.put("/api/v1/sites/site-demo", json=low).status_code == 409
        assert client.get("/api/v1/sites").json()[0] == site
        assert client.get(LAYOUT_ROUTE).json() == initial
        assert client.get(PATTERNS).json()["patterns"] == [saved.json()]


def test_unwritable_rack_file_keeps_storage_unchanged(tmp_path: Path) -> None:
    state = tmp_path / "state.json"
    repository = SnapshotFile(state, EXAMPLE)
    (tmp_path / "state-racks").write_text("fichier de tiers", encoding="utf-8")
    with TestClient(create_app(repository=repository)) as client:
        assert client.put(LAYOUT_ROUTE, json=LAYOUT).is_success
        assert client.post(f"{RACK}/preview", json=PARAMETERS).is_success
        assert client.put(RACK, json=PARAMETERS).status_code == 500
        assert client.get(PATTERNS).json()["patterns"] == []
    assert (tmp_path / "state-racks").read_text(encoding="utf-8") == "fichier de tiers"
