import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from intracore.main import create_app
from intracore.site_management import SnapshotFile
from intracore.vehicle_catalog import (
    CatalogError,
    CatalogFiles,
    VehicleCatalog,
    VehicleProfile,
)
from tests.test_layout import EXAMPLE

MODEL_ROUTE = "/api/v1/vehicle-models"
BASE_CATALOG = (
    Path(__file__).resolve().parents[2]
    / "configuration/vehicles/jungheinrich/models-v1.json"
)


def catalog_files(directory: Path) -> CatalogFiles:
    return CatalogFiles(BASE_CATALOG, directory / "vehicle-models-v1.json")


def test_reference_profiles_have_provenance_and_legacy_aliases(tmp_path: Path) -> None:
    catalog = catalog_files(tmp_path).load()
    assert [profile.designation for profile in catalog.profiles] == [
        "ECE 225",
        "ETV 216",
    ]
    ece = catalog.find("model-1b-demo")
    etv = catalog.find("model-5-demo")
    assert ece is not None and etv is not None
    assert ece.id == "jungheinrich-ece-225"
    assert etv.id == "jungheinrich-etv-216"
    assert ece.provisional and etv.provisional
    assert ece.nominal.wheelbase_m is not None and ece.nominal.wheelbase_m.value == 2.57
    assert ece.sources[0].revision == "05/2025"
    assert ece.nominal.front_overhang_m is None
    assert ece.laden.turning_radius_m is None
    assert (
        etv.unladen.speed_m_s is not None
        and etv.unladen.speed_m_s.value == pytest.approx(11 / 3.6)
    )


def test_extension_can_add_profiles_but_cannot_shadow_ids_or_aliases(
    tmp_path: Path,
) -> None:
    files = catalog_files(tmp_path)
    original = files.load().profiles[0]
    profile = original.model_copy(update={"id": "local-ece", "aliases": ()})
    files.extension.write_text(
        VehicleCatalog(schema_version="1", profiles=(profile,)).model_dump_json(),
        encoding="utf-8",
    )
    assert files.load().find("local-ece") == profile
    files.extension.write_text(
        VehicleCatalog(schema_version="1", profiles=(original,)).model_dump_json(),
        encoding="utf-8",
    )
    with pytest.raises(CatalogError, match="identifiants"):
        files.load()
    aliased = profile.model_copy(update={"aliases": ("model-1b-demo",)})
    files.extension.write_text(
        VehicleCatalog(schema_version="1", profiles=(aliased,)).model_dump_json(),
        encoding="utf-8",
    )
    with pytest.raises(CatalogError, match="identifiants"):
        files.load()


@pytest.mark.parametrize(
    "measurement",
    [
        {"value": -1, "source_id": "vdidata"},
        {"value": 0, "source_id": "vdidata"},
        {"value": float("inf"), "source_id": "vdidata"},
        {"value": 2.57},
        {"value": 2.57, "source_id": "absent"},
    ],
)
def test_rejects_bad_or_unsourced_measurements(
    tmp_path: Path, measurement: dict[str, object]
) -> None:
    model = catalog_files(tmp_path).load().profiles[0].model_dump(mode="json")
    model["nominal"] = {"wheelbase_m": measurement}
    with pytest.raises(ValueError):
        VehicleProfile.model_validate(model)


def test_catalog_list_lookup_and_errors_do_not_change_sites(tmp_path: Path) -> None:
    repository = SnapshotFile(tmp_path / "state.json", EXAMPLE)
    with TestClient(create_app(repository=repository)) as client:
        catalog = client.get(MODEL_ROUTE)
        assert catalog.status_code == 200
        assert catalog.json()["schema_version"] == "1"
        detail = client.get(f"{MODEL_ROUTE}/model-1b-demo")
        assert detail.status_code == 200
        assert detail.json()["id"] == "jungheinrich-ece-225"
        assert "front_overhang_m" not in detail.json()["nominal"]
        assert client.get(f"{MODEL_ROUTE}/obsolete").status_code == 404
        snapshot = client.get("/api/v1/snapshot").json()
        assert snapshot["vehicles"][0]["model_id"] == "model-1b-demo"
        invalid = tmp_path / "vehicle-models-v1.json"
        invalid.write_text(json.dumps({"schema_version": "inconnue"}), encoding="utf-8")
        assert client.get(MODEL_ROUTE).status_code == 500
        assert invalid.read_text(encoding="utf-8") == json.dumps(
            {"schema_version": "inconnue"}
        )
        assert client.get("/api/v1/snapshot").json() == snapshot
