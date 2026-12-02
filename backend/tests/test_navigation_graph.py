import pytest

from intracore.aisles import AisleDefinition, build_network
from intracore.navigation_graph import NavigationGraph, NavNode, build_navigation_graph
from tests.test_aisles import aisle, definitions
from tests.test_racks import SITE


def graph(*aisles: AisleDefinition) -> NavigationGraph:
    return build_navigation_graph(build_network(SITE, definitions(*aisles)))


def node(g: NavigationGraph, lane_id: str, position: tuple[float, float]) -> NavNode:
    return next(
        node
        for node in g.nodes
        if node.lane_id == lane_id and node.position == position
    )


def test_straight_lanes_have_stable_metric_arcs() -> None:
    corridor = aisle("couloir", (5, 8), (12, 8))
    result = graph(corridor)
    assert result == graph(aisle("couloir", (12, 8), (5, 8)))
    assert len(result.nodes) == 4
    assert len(result.edges) == 4
    assert {edge.length_m for edge in result.edges} == {7}
    assert {edge.kind for edge in result.edges} == {"lane"}
    source = node(result, "couloir-low", (5, 7.5))
    target = node(result, "couloir-low", (12, 7.5))
    assert result.shortest_route(source.id, target.id) is not None
    assert (
        result.shortest_route(source.id, target.id, lambda e: e.source != source.id)
        is None
    )
    assert (
        result.shortest_route(target.id, source.id, lambda e: e.source != source.id)
        is not None
    )
    assert result.shortest_route(source.id, source.id) == ()


def test_t_junction_has_a_route_and_a_gap_stays_disconnected() -> None:
    west = aisle("ouest", (4, 2), (4, 16), kind="main")
    spur = aisle("interne", (5, 8), (12, 8))
    result = graph(west, spur)
    assert result == graph(spur, west)
    source = node(result, "interne-low", (12, 7.5))
    target = node(result, "ouest-high", (4.5, 16))
    route = result.shortest_route(source.id, target.id)
    assert route is not None
    assert any(edge.kind == "junction" for edge in route)
    assert sum(edge.length_m for edge in route) == pytest.approx(16)
    assert all(
        first.target == second.source
        for first, second in zip(route, route[1:], strict=False)
    )

    separate = graph(west, aisle("interne", (5.01, 8), (12, 8)))
    assert separate.shortest_route(source.id, target.id) is None


def test_partial_edge_contact_does_not_connect_a_lane_outside_the_union() -> None:
    main = aisle("principal", (4, 2), (4, 8), kind="main")
    spur = aisle("interne", (5, 8.5), (12, 8.5))
    result = graph(main, spur)
    outer = node(result, "interne-high", (12, 9.0))
    inner = node(result, "interne-low", (12, 8.0))
    target = node(result, "principal-high", (4.5, 2))
    assert result.shortest_route(outer.id, target.id) is None
    assert result.shortest_route(inner.id, target.id) is not None


def test_collinear_ends_keep_matching_lane_sides() -> None:
    first = aisle("premier", (2, 8), (5, 8))
    second = aisle("second", (5, 8), (12, 8), width=4)
    result = graph(first, second)
    source = node(result, "premier-high", (2, 8.5))
    target = node(result, "second-high", (12, 9.0))
    opposite = node(result, "second-low", (12, 7.0))
    route = result.shortest_route(source.id, target.id)
    assert route is not None
    assert sum(edge.length_m for edge in route) == pytest.approx(10.5)
    assert result.shortest_route(source.id, opposite.id) is None
