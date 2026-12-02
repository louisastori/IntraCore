import pytest

from intracore.bidirectional_navigation import route_for_category_five
from tests.test_aisles import aisle
from tests.test_navigation_graph import graph, node


def test_five_can_reverse_on_the_same_lane() -> None:
    network = graph(aisle("couloir", (5, 8), (12, 8)))
    left = node(network, "couloir-low", (5, 7.5))
    right = node(network, "couloir-low", (12, 7.5))
    there = route_for_category_five(network, left.id, [right.id])
    back = route_for_category_five(network, right.id, [left.id])
    assert there is not None and back is not None
    assert there.distance_m == back.distance_m == 7
    assert there.edges[0].points == tuple(reversed(back.edges[0].points))


def test_selects_an_open_reachable_destination() -> None:
    network = graph(
        aisle("axe", (4, 2), (4, 20), kind="main"),
        aisle("couloir", (5, 6), (12, 6)),
    )
    start = node(network, "axe-high", (4.5, 2))
    near = node(network, "couloir-low", (5, 5.5))
    far = node(network, "axe-high", (4.5, 20))
    result = route_for_category_five(network, start.id, [far.id, near.id])
    assert result is not None and result.destination == near.id
    alternative = route_for_category_five(
        network, start.id, [near.id, far.id], closed_aisles=frozenset({"couloir"})
    )
    assert alternative is not None and alternative.destination == far.id
    assert alternative.distance_m == 18
    assert (
        route_for_category_five(
            network, start.id, [far.id], allow=lambda edge: edge.length_m == 0
        )
        is None
    )
    assert route_for_category_five(network, start.id, ["missing"]) is None
    assert (
        route_for_category_five(
            network, start.id, [start.id], closed_aisles=frozenset({"axe"})
        )
        is None
    )
    with pytest.raises(ValueError, match="fermeture"):
        route_for_category_five(
            network, start.id, [far.id], closed_aisles=frozenset({"inconnue"})
        )
