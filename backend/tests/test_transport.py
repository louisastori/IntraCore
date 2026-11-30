from http import HTTPStatus
from pathlib import Path

from fastapi.testclient import TestClient

from intracore.domain import WarehouseSnapshot
from intracore.main import create_app
from intracore.transport import SnapshotStore

EMPTY = {"schema_version": "1", "sites": [], "vehicles": []}
REST = "/api/v1/snapshot"
STREAM = "/api/v1/snapshot/stream"


def test_default_http_snapshot_is_empty() -> None:
    with TestClient(create_app()) as client:
        response = client.get(REST)
    assert response.status_code == HTTPStatus.OK
    assert response.json() == EMPTY


def test_websocket_subscribers_and_rest_see_new_snapshot() -> None:
    example = (
        Path(__file__).resolve().parents[2]
        / "contracts/examples/warehouse-snapshot-v1.json"
    )
    snapshot = WarehouseSnapshot.model_validate_json(
        example.read_text(encoding="utf-8")
    )
    store = SnapshotStore()

    with (
        TestClient(create_app(store)) as client,
        client.websocket_connect(STREAM) as first,
        client.websocket_connect(STREAM) as second,
    ):
        assert first.receive_json() == EMPTY
        assert second.receive_json() == EMPTY

        assert client.portal is not None
        client.portal.call(store.publish, snapshot)

        expected = snapshot.model_dump(mode="json")
        assert first.receive_json() == expected
        assert second.receive_json() == expected
        assert client.get(REST).json() == expected


def test_client_disconnects_without_waiting_for_a_publication() -> None:
    with TestClient(create_app()) as client:
        with client.websocket_connect(STREAM) as websocket:
            assert websocket.receive_json() == EMPTY
        assert client.get(REST).status_code == HTTPStatus.OK
