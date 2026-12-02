"""Sélection d’un accès de manutention pour les chariots 5 simulés."""

import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from intracore.navigation_graph import NavEdge, NavigationGraph


@dataclass(frozen=True, slots=True)
class HandlingRoute:
    origin: str
    destination: str
    edges: tuple[NavEdge, ...]

    @property
    def distance_m(self) -> float:
        return math.fsum(edge.length_m for edge in self.edges)


def route_for_category_five(
    graph: NavigationGraph,
    start: str,
    destinations: Iterable[str],
    *,
    closed_aisles: frozenset[str] = frozenset(),
    allow: Callable[[NavEdge], bool] | None = None,
) -> HandlingRoute | None:
    aisle_for = {node.id: node.aisle_id for node in graph.nodes}
    unknown = closed_aisles.difference(aisle_for.values())
    if unknown:
        raise ValueError(
            f"Allées inconnues dans la fermeture : {', '.join(sorted(unknown))}."
        )
    available = {
        node_id
        for node_id, aisle_id in aisle_for.items()
        if aisle_id not in closed_aisles
    }
    if start not in available:
        return None

    def allowed(edge: NavEdge) -> bool:
        return (
            edge.source in available
            and edge.target in available
            and (allow is None or allow(edge))
        )

    result = graph.shortest_route_to(
        start, available.intersection(destinations), allowed
    )
    if result is None:
        return None
    destination, edges = result
    return HandlingRoute(start, destination, edges)
