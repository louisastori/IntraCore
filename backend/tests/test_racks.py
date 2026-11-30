import pytest
from pydantic import ValidationError

from intracore.domain import SiteDefinition, SiteDimensions
from intracore.layout import LayoutElement, LayoutKind, SiteLayout
from intracore.racks import RackParameters, RackPlacementError, calculate_racks

SITE = SiteDefinition(
    id="site-test",
    name="Test",
    dimensions=SiteDimensions(length_m=40, width_m=40, height_m=4),
)
ZONE = LayoutElement(
    id="stock", kind=LayoutKind.RACK_AREA, x_m=10, y_m=20, length_m=8, width_m=8
)
PARAMETERS = {
    "orientation": "x",
    "rows": 2,
    "bays_per_row": 3,
    "bay_length_m": 2.0,
    "bay_depth_m": 1.0,
    "bay_gap_m": 0.5,
    "row_gap_m": 2.0,
    "offset_x_m": 1.0,
    "offset_y_m": 0.5,
    "level_heights_m": [0.0, 1.4, 2.8],
}


def plan(*zones: LayoutElement) -> SiteLayout:
    return SiteLayout(schema_version="1", site_id=SITE.id, elements=zones)


@pytest.mark.parametrize(
    ("orientation", "positions", "size"),
    [
        ("x", [(x, y) for y in (20.5, 23.5) for x in (11, 13.5, 16)], (2, 1)),
        ("y", [(x, y) for x in (11, 14) for y in (20.5, 23, 25.5)], (1, 2)),
    ],
)
def test_deterministic_coordinates_and_levels(
    orientation: str, positions: list[tuple[float, float]], size: tuple[int, int]
) -> None:
    settings = RackParameters.model_validate({**PARAMETERS, "orientation": orientation})
    patterns = calculate_racks(SITE, plan(ZONE), {ZONE.id: settings})
    assert patterns == calculate_racks(SITE, plan(ZONE), {ZONE.id: settings})
    bays = patterns[0].bays
    assert [(bay.x_m, bay.y_m) for bay in bays] == positions
    assert {(bay.length_m, bay.width_m) for bay in bays} == {size}
    assert [bay.id for bay in bays] == [
        f"stock-row-{row}-bay-{bay}" for row in (1, 2) for bay in (1, 2, 3)
    ]
    assert [(level.id, level.height_m, level.role) for level in bays[0].levels] == [
        ("N0", 0, "picking"),
        ("N1", 1.4, "reserve"),
        ("N2", 2.8, "reserve"),
    ]


@pytest.mark.parametrize(
    "change",
    [
        {"rows": 0},
        {"bays_per_row": 1.0},
        {"bay_length_m": 0.0},
        {"bay_depth_m": float("inf")},
        {"bay_gap_m": -1},
        {"offset_x_m": -1},
        {"level_heights_m": []},
        {"level_heights_m": [1.0]},
        {"level_heights_m": [0, 2, 2]},
        {"level_heights_m": [0, 2, 1]},
    ],
)
def test_requires_valid_explicit_parameters(change: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        RackParameters.model_validate({**PARAMETERS, **change})


@pytest.mark.parametrize(
    ("change", "error"),
    [
        ({"offset_x_m": 1.01}, "zone"),
        ({"level_heights_m": [0, 4.01]}, "hauteur"),
        ({"rows": 10_000}, "10 000"),
    ],
)
def test_geometric_limits(change: dict[str, object], error: str) -> None:
    with pytest.raises(RackPlacementError, match=error):
        calculate_racks(
            SITE,
            plan(ZONE),
            {ZONE.id: RackParameters.model_validate({**PARAMETERS, **change})},
        )


def test_contacts_and_gaps_are_allowed_but_overlap_is_rejected() -> None:
    parameters = RackParameters.model_validate(PARAMETERS)
    obstacle = LayoutElement(
        id="barriere",
        kind=LayoutKind.OBSTACLE,
        x_m=13,
        y_m=20.5,
        length_m=0.5,
        width_m=1,
    )
    calculate_racks(SITE, plan(ZONE, obstacle), {ZONE.id: parameters})
    with pytest.raises(RackPlacementError, match="barriere"):
        calculate_racks(
            SITE,
            plan(ZONE, obstacle.model_copy(update={"x_m": 12.99})),
            {ZONE.id: parameters},
        )


def test_conflicting_patterns_and_total_capacity() -> None:
    parameters = RackParameters.model_validate(PARAMETERS)
    other_zone = ZONE.model_copy(update={"id": "second"})
    with pytest.raises(RackPlacementError, match="second.*stock|stock.*second"):
        calculate_racks(
            SITE,
            plan(ZONE, other_zone),
            {ZONE.id: parameters, other_zone.id: parameters},
        )
    heights = [index / 1000 for index in range(1000)]
    large = RackParameters.model_validate({**PARAMETERS, "level_heights_m": heights})
    with pytest.raises(RackPlacementError, match="10 000"):
        calculate_racks(
            SITE, plan(ZONE, other_zone), {ZONE.id: large, other_zone.id: large}
        )
