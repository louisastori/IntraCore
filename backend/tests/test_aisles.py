import pytest
from pydantic import ValidationError

from intracore.aisles import (
    AisleDefinition,
    AislePlacementError,
    AislePlan,
    Bounds,
    build_network,
)
from tests.test_racks import SITE


def aisle(
    identifier: str,
    start: tuple[float, float],
    end: tuple[float, float],
    width: float = 2,
    kind: str = "internal",
) -> AisleDefinition:
    return AisleDefinition.model_validate(
        {
            "id": identifier,
            "kind": kind,
            "start": {"x_m": start[0], "y_m": start[1]},
            "end": {"x_m": end[0], "y_m": end[1]},
            "width_m": width,
        }
    )


def definitions(*aisles: AisleDefinition) -> AislePlan:
    return AislePlan(schema_version="1", site_id=SITE.id, aisles=aisles)


def test_normalized_metric_footprints_and_lanes() -> None:
    horizontal = aisle("transversale", (5, 8), (12, 8))
    vertical = aisle("principal", (4, 2), (4, 16), kind="main")
    network = build_network(SITE, definitions(horizontal, vertical))
    reversed_input = aisle("transversale", (12, 8), (5, 8))
    assert network == build_network(SITE, definitions(vertical, reversed_input))
    first, second = network.aisles
    assert first.bounds == Bounds(min_x_m=3, max_x_m=5, min_y_m=2, max_y_m=16)
    assert second.bounds == Bounds(min_x_m=5, max_x_m=12, min_y_m=7, max_y_m=9)
    assert [lane.bounds.max_x_m - lane.bounds.min_x_m for lane in first.lanes] == [1, 1]
    assert [lane.bounds.max_y_m - lane.bounds.min_y_m for lane in second.lanes] == [
        1,
        1,
    ]
    assert len({lane.id for entry in network.aisles for lane in entry.lanes}) == 4


def test_crossing_contacts_and_gaps() -> None:
    west = aisle("ouest", (4, 2), (4, 16), kind="main")
    east = aisle("est", (13, 2), (13, 16), kind="main")
    middle = aisle("milieu", (5, 8), (12, 8))
    junctions = build_network(SITE, definitions(west, east, middle)).junctions
    assert [value.aisle_ids for value in junctions] == [
        ("est", "milieu"),
        ("milieu", "ouest"),
    ]
    assert [item.bounds.min_x_m for item in junctions] == [12, 5]
    assert all(item.bounds.min_x_m == item.bounds.max_x_m for item in junctions)

    crossing = aisle("milieu", (2, 8), (12, 8))
    overlap = build_network(SITE, definitions(west, crossing)).junctions
    assert overlap == build_network(SITE, definitions(crossing, west)).junctions
    assert overlap[0].bounds == Bounds(min_x_m=3, max_x_m=5, min_y_m=7, max_y_m=9)

    corner = aisle("coin", (5, 17), (12, 17))
    separate = aisle("ecart", (5.01, 8), (12, 8))
    assert build_network(SITE, definitions(west, corner, separate)).junctions == ()


@pytest.mark.parametrize(
    ("start", "end", "width"),
    [
        ((1, 2), (2, 3), 2),
        ((1, 2), (1, 2), 2),
        ((1, 2), (4, 2), 0),
        ((1, 2), (4, 2), float("inf")),
        ((1, 2), (float("nan"), 2), 1),
    ],
)
def test_rejects_bad_axis_or_dimensions(
    start: tuple[float, float], end: tuple[float, float], width: float
) -> None:
    with pytest.raises(ValidationError):
        aisle("axe", start, end, width)


def test_rejects_duplicate_out_of_site_and_parallel_overlap() -> None:
    path = aisle("axe", (1, 2), (4, 2))
    with pytest.raises(ValidationError, match="uniques"):
        definitions(path, path)
    outside = aisle("hors-site", (4, 0.5), (9, 0.5))
    with pytest.raises(AislePlacementError, match="hors-site"):
        build_network(SITE, definitions(outside))
    parallel = aisle("parallele", (3, 3), (6, 3))
    with pytest.raises(AislePlacementError, match="parallele"):
        build_network(SITE, definitions(path, parallel))
    touching = aisle("bord", (3, 4), (6, 4))
    assert build_network(SITE, definitions(path, touching)).junctions == ()
