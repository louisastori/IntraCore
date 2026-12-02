from pathlib import Path

from fastapi.testclient import TestClient

from intracore.main import create_app
from intracore.site_management import SnapshotFile
from tests.test_aisle_configuration import AISLES, LAYOUT, NETWORK, RACK, RACKS, SITE
from tests.test_layout import EXAMPLE, LAYOUT_ROUTE


def test_validation_reads_the_requested_site_without_writing(tmp_path: Path) -> None:
    repository = SnapshotFile(tmp_path / "state.json", EXAMPLE)
    with TestClient(create_app(repository=repository)) as client:
        assert client.put(LAYOUT_ROUTE, json=LAYOUT).is_success
        assert client.put(RACK, json=RACKS).is_success
        assert client.put(AISLES, json=NETWORK).is_success
        before = {path: path.read_bytes() for path in tmp_path.rglob("*.json")}

        report = client.get(f"{SITE}/validation")
        assert report.status_code == 200
        assert report.json() == {
            "schema_version": "1",
            "site_id": "site-demo",
            "diagnostics": [],
        }

        empty = client.get("/api/v1/sites/site-reserve/validation").json()
        assert empty["site_id"] == "site-reserve"
        assert len(empty["diagnostics"]) == 4
        assert client.get("/api/v1/sites/site-absent/validation").status_code == 404
        assert {path: path.read_bytes() for path in tmp_path.rglob("*.json")} == before


def test_unreadable_plan_returns_an_error_without_touching_the_file(
    tmp_path: Path,
) -> None:
    repository = SnapshotFile(tmp_path / "state.json", EXAMPLE)
    path = tmp_path / "state-layouts" / "site-demo.json"
    path.parent.mkdir()
    path.write_text("invalid", encoding="utf-8")
    with TestClient(create_app(repository=repository)) as client:
        response = client.get(f"{SITE}/validation")
        assert response.status_code == 500
        assert "configuration" in response.json()["detail"]
    assert path.read_text(encoding="utf-8") == "invalid"
