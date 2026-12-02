from intracore.aisles import AislePlan
from intracore.domain import SiteDefinition
from intracore.layout import LayoutElement, LayoutKind, SiteLayout
from intracore.racks import RackParameters
from intracore.site_validation import validate_site
from tests.test_aisle_configuration import LAYOUT, NETWORK, RACKS, area
from tests.test_aisles import aisle, definitions
from tests.test_racks import SITE


def plan(*zones: LayoutElement) -> SiteLayout:
    return SiteLayout(schema_version="1", site_id=SITE.id, elements=zones)


def zone(
    identifier: str, kind: str, x: float, y: float, w: float, h: float
) -> LayoutElement:
    return LayoutElement.model_validate(area(identifier, kind, x, y, w, h))


def test_empty_site_reports_four_missing_elements() -> None:
    report = validate_site(SITE, plan(), {}, definitions())
    assert [item.code for item in report.diagnostics] == [
        "missing_dispatch",
        "missing_main_aisle",
        "missing_racks",
        "missing_receiving",
    ]
    assert {item.severity for item in report.diagnostics} == {"warning"}


def test_overlaps_are_sorted_and_wrapping_inside_dispatch_is_allowed() -> None:
    receiving = zone("reception", "receiving", 1, 1, 4, 4)
    obstacle = zone("obstacle", "obstacle", 4, 1, 2, 1)
    touching = zone("bord", "obstacle", 1, 5, 2, 1)
    dispatch = zone("expedition", "dispatch", 10, 10, 5, 4)
    wrapping = zone("filmage", "wrapping", 11, 11, 1, 1)
    zones = (receiving, wrapping, obstacle, dispatch, touching)
    report = validate_site(SITE, plan(*zones), {}, definitions())
    assert report == validate_site(SITE, plan(*reversed(zones)), {}, definitions())
    conflicts = [item for item in report.diagnostics if item.severity == "error"]
    assert [item.code for item in conflicts] == ["overlapping_zones"]
    assert [(ref.kind, ref.id) for ref in conflicts[0].references] == [
        ("zone", "obstacle"),
        ("zone", "reception"),
    ]

    protruding = zone("filmage", "wrapping", 14, 11, 2, 1)
    issues = validate_site(
        SITE, plan(dispatch, protruding), {}, definitions()
    ).diagnostics
    assert issues[0].code == "overlapping_zones"


def test_components_include_collinear_connections_and_ignore_corner_contact() -> None:
    west = aisle("ouest", (4, 2), (4, 9), kind="main")
    extension = aisle("suite", (4, 9), (4, 16), kind="main")
    bridge = aisle("jonction", (5, 8), (12, 8))
    isolated = aisle("isolee", (14, 17), (19, 17))
    receiving = zone("coin", "receiving", 1, 0, 2, 2)
    dispatch = zone("quai", "dispatch", 1, 9, 2, 4)
    report = validate_site(
        SITE,
        plan(receiving, dispatch),
        {},
        definitions(isolated, west, bridge, extension),
    )
    groups = [
        tuple(ref.id for ref in item.references)
        for item in report.diagnostics
        if item.code == "disconnected_aisles"
    ]
    assert groups == [("isolee",), ("jonction", "ouest", "suite")]
    unlinked = [
        item.references[0].id
        for item in report.diagnostics
        if item.code == "unlinked_zone"
    ]
    assert unlinked == ["coin"]


def test_reports_out_of_bounds_zones_and_engine_conflicts() -> None:
    first = zone("hors-est", "obstacle", 39, 3, 2, 2)
    second = zone("hors-nord", "obstacle", 3, 39, 2, 2)
    storage = zone("stock", "rack_area", 10, 10, 8, 8)
    rack = RackParameters.model_validate({**RACKS, "level_heights_m": [0, 5]})
    outside = aisle("hors-limite", (3, 0.1), (12, 0.1))
    report = validate_site(
        SITE, plan(second, storage, first), {"stock": rack}, definitions(outside)
    )
    assert [
        (item.code, [(ref.kind, ref.id) for ref in item.references])
        for item in report.diagnostics
        if item.severity == "error"
    ] == [
        ("aisle_geometry", [("aisle", "hors-limite")]),
        ("rack_geometry", [("zone", "stock")]),
        ("zone_outside_site", [("zone", "hors-est")]),
        ("zone_outside_site", [("zone", "hors-nord")]),
    ]


def test_plan_based_on_reference_has_no_diagnostics() -> None:
    site = SiteDefinition.model_validate({**SITE.model_dump(), "id": "site-demo"})
    layout = SiteLayout.model_validate(LAYOUT)
    assert {item.kind for item in layout.elements} >= {LayoutKind.WRAPPING}
    report = validate_site(
        site,
        layout,
        {"stock": RackParameters.model_validate(RACKS)},
        AislePlan.model_validate(NETWORK),
    )
    assert report.diagnostics == ()
