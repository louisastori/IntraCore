import json
import math
from pathlib import Path

import pytest
from pydantic import ValidationError

from intracore.domain import (
    SiteDefinition,
    SiteDimensions,
    VehicleCategory,
    VehiclePose,
    WarehouseSnapshot,
    warehouse_snapshot_json_schema,
)

CONTRACTS = Path(__file__).resolve().parents[2] / "contracts"


def example_snapshot() -> WarehouseSnapshot:
    example = CONTRACTS / "examples" / "warehouse-snapshot-v1.json"
    return WarehouseSnapshot.model_validate_json(example.read_text(encoding="utf-8"))


def test_shared_example_preserves_site_names_categories_and_poses() -> None:
    snapshot = example_snapshot()
    assert len(snapshot.sites) == 2
    assert snapshot.sites[0].name == "Entrepôt de démonstration"
    assert snapshot.sites[0].dimensions.length_m == 40.0
    assert snapshot.vehicles[0].category is VehicleCategory.CATEGORY_1B
    assert snapshot.vehicles[1].category is VehicleCategory.CATEGORY_5
    assert snapshot.vehicles[1].pose.heading_rad == 1.57


@pytest.mark.parametrize("length_m", [0.0, -1.0, math.inf, math.nan, "1", True])
def test_site_dimensions_reject_invalid_length(length_m: object) -> None:
    with pytest.raises(ValidationError, match="length_m"):
        SiteDimensions.model_validate(
            {"length_m": length_m, "width_m": 2.0, "height_m": 2.0}
        )


def test_site_rejects_non_slug_identifier() -> None:
    site = example_snapshot().sites[0]
    with pytest.raises(ValidationError, match="id"):
        SiteDefinition.model_validate({**site.model_dump(), "id": "Site Démo"})


def test_pose_rejects_non_finite_coordinate() -> None:
    with pytest.raises(ValidationError, match="x_m"):
        VehiclePose(x_m=math.inf, y_m=0, heading_rad=0)


def test_snapshot_rejects_unknown_category() -> None:
    snapshot = example_snapshot()
    vehicle = snapshot.vehicles[0].model_dump()
    vehicle["category"] = "2"
    with pytest.raises(ValidationError, match="category"):
        WarehouseSnapshot.model_validate(
            {**snapshot.model_dump(), "vehicles": [vehicle]}
        )


def test_snapshot_rejects_missing_site_reference() -> None:
    snapshot = example_snapshot()
    with pytest.raises(ValidationError, match="unknown site"):
        WarehouseSnapshot(schema_version="1", sites=(), vehicles=snapshot.vehicles)


@pytest.mark.parametrize("group", ["sites", "vehicles"])
def test_snapshot_rejects_duplicate_ids(group: str) -> None:
    snapshot = example_snapshot().model_dump()
    snapshot[group] = (*snapshot[group], snapshot[group][0])
    with pytest.raises(ValidationError, match="duplicate"):
        WarehouseSnapshot.model_validate(snapshot)


def test_empty_version_one_snapshot_round_trips() -> None:
    empty = WarehouseSnapshot(schema_version="1", sites=(), vehicles=())
    assert WarehouseSnapshot.model_validate_json(empty.model_dump_json()) == empty


@pytest.mark.parametrize(
    "version", [{}, {"schema_version": "2"}, {"schema_version": 1}]
)
def test_snapshot_rejects_missing_or_incompatible_version(
    version: dict[str, object],
) -> None:
    with pytest.raises(ValidationError, match="schema_version"):
        WarehouseSnapshot.model_validate({**version, "sites": [], "vehicles": []})


def test_tracked_schema_matches_validation_model() -> None:
    path = CONTRACTS / "schemas" / "warehouse-snapshot-v1.schema.json"
    assert (
        json.loads(path.read_text(encoding="utf-8")) == warehouse_snapshot_json_schema()
    )
