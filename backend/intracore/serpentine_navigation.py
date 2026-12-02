"""Sens de circulation et parcours de référence des chariots 1B."""

from types import MappingProxyType
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool

from intracore.aisles import AisleNetwork
from intracore.domain import Identifier
from intracore.navigation_graph import NavEdge, NavigationGraph, NavNode

type LaneSide = Literal["low", "high"]


class SerpentineConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    order: Annotated[tuple[Identifier, ...], Field(min_length=1)]
    first_forward: StrictBool


class SerpentineNavigation:
    def __init__(
        self, network: AisleNetwork, graph: NavigationGraph, config: SerpentineConfig
    ) -> None:
        rows = {
            aisle.definition.id: aisle.definition
            for aisle in network.aisles
            if aisle.definition.kind == "internal"
        }
        if len(config.order) != len(rows) or set(config.order) != rows.keys():
            raise ValueError(
                "Le parcours doit lister chaque allée interne une seule fois."
            )
        if graph.site_id != network.site_id:
            raise ValueError(
                "Le graphe et les allées doivent correspondre au même site."
            )
        horizontal = rows[config.order[0]].horizontal()
        if any(aisle.horizontal() != horizontal for aisle in rows.values()):
            raise ValueError("Les allées du parcours doivent être parallèles.")
        self._axis = 0 if horizontal else 1
        self._graph = graph
        self._nodes = {node.id: node for node in graph.nodes}
        self._main_nodes = {
            node.id for node in graph.nodes if node.aisle_id not in rows
        }
        self._portals = {
            edge.source
            for edge in graph.edges
            if edge.kind == "junction" and edge.target in self._main_nodes
        }
        self.directions = MappingProxyType(
            {
                aisle_id: 1 if config.first_forward == (index % 2 == 0) else -1
                for index, aisle_id in enumerate(config.order)
            }
        )

    def allows(self, edge: NavEdge) -> bool:
        source, target = self._nodes[edge.source], self._nodes[edge.target]
        direction = self.directions.get(source.aisle_id)
        if edge.kind != "lane" or direction is None:
            return True
        return (
            direction * (target.position[self._axis] - source.position[self._axis]) > 0
        )

    def patrol(self, side: LaneSide) -> tuple[NavEdge, ...] | None:
        route: list[NavEdge] = []
        previous: str | None = None
        for aisle_id, direction in self.directions.items():
            lane_id = f"{aisle_id}-{side}"
            nodes = sorted(
                (node for node in self._nodes.values() if node.lane_id == lane_id),
                key=lambda node: node.position[self._axis],
                reverse=direction < 0,
            )
            if len(nodes) < 2:
                return None
            portals = [node for node in nodes if node.id in self._portals]
            sequence = portals if len(portals) >= 2 else nodes
            entry, exit_node = sequence[0], sequence[-1]
            if previous is not None:
                transfer = self._transfer(previous, entry.id)
                if transfer is None:
                    return None
                route.extend(transfer)
            traversal = self._traverse(entry, exit_node)
            if traversal is None:
                return None
            route.extend(traversal)
            previous = exit_node.id
        return tuple(route)

    def _transfer(self, start: str, goal: str) -> tuple[NavEdge, ...] | None:
        return self._graph.shortest_route(
            start,
            goal,
            lambda edge: (
                (edge.source in self._main_nodes and edge.target == goal)
                or (
                    (edge.source == start or edge.source in self._main_nodes)
                    and edge.target in self._main_nodes
                )
            ),
        )

    def _traverse(
        self, entry: NavNode, exit_node: NavNode
    ) -> tuple[NavEdge, ...] | None:
        return self._graph.shortest_route(
            entry.id,
            exit_node.id,
            lambda edge: (
                edge.kind == "lane"
                and self._nodes[edge.source].lane_id == entry.lane_id
                and self.allows(edge)
            ),
        )
