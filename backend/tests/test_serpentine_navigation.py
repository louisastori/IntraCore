import pytest

from intracore.aisles import AisleNetwork, build_network
from intracore.navigation_graph import NavigationGraph, build_navigation_graph
from intracore.serpentine_navigation import SerpentineConfig, SerpentineNavigation
from tests.test_aisles import aisle, definitions
from tests.test_racks import SITE

ROWS = ("allee-a", "allee-b", "allee-c")


def fixture(gap: bool = False) -> tuple[AisleNetwork, NavigationGraph]:
    network = build_network(
        SITE,
        definitions(
            aisle("axe-ouest", (4, 2), (4, 20), kind="main"),
            aisle("axe-est", (13, 2), (13, 20), kind="main"),
            aisle("allee-a", (5, 6), (11.9 if gap else 12, 6)),
            aisle("allee-b", (5, 10), (12, 10)),
            aisle("allee-c", (5, 14), (12, 14)),
        ),
    )
    return network, build_navigation_graph(network)


def test_directions_alternate_and_refuse_wrong_way_on_both_lanes() -> None:
    network, graph = fixture()
    policy = SerpentineNavigation(
        network, graph, SerpentineConfig(order=ROWS, first_forward=True)
    )
    assert policy.directions == {"allee-a": 1, "allee-b": -1, "allee-c": 1}
    nodes = {node.id: node for node in graph.nodes}
    tested = set()
    for edge in graph.edges:
        source, target = nodes[edge.source], nodes[edge.target]
        if edge.kind == "lane" and source.aisle_id in ROWS:
            forward = target.position[0] > source.position[0]
            assert policy.allows(edge) == (forward == (source.aisle_id != "allee-b"))
            tested.add(source.lane_id)
    assert tested == {f"{row}-{side}" for row in ROWS for side in ("low", "high")}


@pytest.mark.parametrize("first_forward", [True, False])
def test_complete_serpentine_route_uses_alternating_main_aisles(
    first_forward: bool,
) -> None:
    network, graph = fixture()
    policy = SerpentineNavigation(
        network, graph, SerpentineConfig(order=ROWS, first_forward=first_forward)
    )
    route = policy.patrol("low")
    assert route is not None
    assert all(policy.allows(edge) for edge in route)
    assert all(
        first.target == second.source
        for first, second in zip(route, route[1:], strict=False)
    )
    nodes = {node.id: node for node in graph.nodes}
    visits: list[str] = []
    for edge in route:
        aisle_id = nodes[edge.source].aisle_id
        if not visits or visits[-1] != aisle_id:
            visits.append(aisle_id)
    transitions = (
        ("axe-est", "axe-ouest") if first_forward else ("axe-ouest", "axe-est")
    )
    assert visits == ["allee-a", transitions[0], "allee-b", transitions[1], "allee-c"]


def test_disconnected_turn_returns_no_patrol() -> None:
    network, graph = fixture(gap=True)
    policy = SerpentineNavigation(
        network, graph, SerpentineConfig(order=ROWS, first_forward=True)
    )
    assert policy.patrol("low") is None


@pytest.mark.parametrize(
    "order",
    [
        ("allee-a", "allee-a", "allee-c"),
        ("allee-a",),
        ("allee-a", "allee-b", "absente"),
    ],
)
def test_order_requires_each_internal_aisle_exactly_once(
    order: tuple[str, ...],
) -> None:
    network, graph = fixture()
    with pytest.raises(ValueError):
        SerpentineNavigation(
            network, graph, SerpentineConfig(order=order, first_forward=True)
        )
