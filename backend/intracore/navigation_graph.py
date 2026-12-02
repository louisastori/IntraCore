"""Graphe métrique des voies centrales et des jonctions de simulation."""

import math
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass
from heapq import heappop, heappush
from typing import Literal

from intracore.aisles import Aisle, AisleNetwork, Bounds, Lane
from intracore.layout import BOUNDARY_TOLERANCE_M

type Point = tuple[float, float]
type EdgeKind = Literal["lane", "junction"]


@dataclass(frozen=True, slots=True)
class NavNode:
    id: str
    aisle_id: str
    lane_id: str
    position: Point


@dataclass(frozen=True, slots=True)
class NavEdge:
    source: str
    target: str
    kind: EdgeKind
    points: tuple[Point, ...]
    length_m: float


@dataclass(frozen=True, slots=True)
class NavigationGraph:
    site_id: str
    nodes: tuple[NavNode, ...]
    edges: tuple[NavEdge, ...]

    def shortest_route(
        self, start: str, goal: str, allow: Callable[[NavEdge], bool] | None = None
    ) -> tuple[NavEdge, ...] | None:
        found = self.shortest_route_to(start, {goal}, allow)
        return found[1] if found is not None else None

    def shortest_route_to(
        self,
        start: str,
        goals: Collection[str],
        allow: Callable[[NavEdge], bool] | None = None,
    ) -> tuple[str, tuple[NavEdge, ...]] | None:
        outgoing: dict[str, list[NavEdge]] = {node.id: [] for node in self.nodes}
        destinations = outgoing.keys() & goals
        if start not in outgoing or not destinations:
            return None
        for edge in self.edges:
            if allow is None or allow(edge):
                outgoing[edge.source].append(edge)
        queue = [(0.0, start)]
        distances = {start: 0.0}
        previous: dict[str, NavEdge] = {}
        while queue:
            distance, node_id = heappop(queue)
            if distance != distances[node_id]:
                continue
            if node_id in destinations:
                route = []
                reached = node_id
                while node_id != start:
                    edge = previous[node_id]
                    route.append(edge)
                    node_id = edge.source
                return reached, tuple(reversed(route))
            for edge in outgoing[node_id]:
                candidate = distance + edge.length_m
                if candidate < distances.get(edge.target, math.inf):
                    distances[edge.target] = candidate
                    previous[edge.target] = edge
                    heappush(queue, (candidate, edge.target))
        return None


@dataclass(frozen=True, slots=True)
class _Axis:
    id: str
    aisle_id: str
    horizontal: bool
    start: float
    end: float
    cross: float

    @classmethod
    def from_lane(cls, aisle: Aisle, lane: Lane) -> "_Axis":
        bounds = lane.bounds
        if aisle.definition.horizontal():
            return cls(
                lane.id,
                aisle.definition.id,
                True,
                bounds.min_x_m,
                bounds.max_x_m,
                bounds.min_y_m + (bounds.max_y_m - bounds.min_y_m) / 2,
            )
        return cls(
            lane.id,
            aisle.definition.id,
            False,
            bounds.min_y_m,
            bounds.max_y_m,
            bounds.min_x_m + (bounds.max_x_m - bounds.min_x_m) / 2,
        )

    def clamp(self, longitudinal: float) -> float:
        return min(self.end, max(self.start, longitudinal))

    def node(self, longitudinal: float) -> NavNode:
        position = (
            (longitudinal, self.cross)
            if self.horizontal
            else (self.cross, longitudinal)
        )
        stable = 0.0 if longitudinal == 0 else longitudinal
        return NavNode(f"{self.id}:{stable.hex()}", self.aisle_id, self.id, position)


def _covered_segment(start: Point, end: Point, areas: tuple[Bounds, Bounds]) -> bool:
    horizontal = start[1] == end[1]
    fixed = start[1] if horizontal else start[0]
    left, right = sorted((start[0], end[0]) if horizontal else (start[1], end[1]))
    tolerance = BOUNDARY_TOLERANCE_M
    intervals = []
    for area in areas:
        if horizontal and area.min_y_m - tolerance <= fixed <= area.max_y_m + tolerance:
            intervals.append((area.min_x_m, area.max_x_m))
        elif (
            not horizontal
            and area.min_x_m - tolerance <= fixed <= area.max_x_m + tolerance
        ):
            intervals.append((area.min_y_m, area.max_y_m))
    for begin, finish in sorted(intervals):
        if begin - left > tolerance:
            break
        left = max(left, finish)
        if right - left <= tolerance:
            return True
    return False


def _add_pair(
    edges: list[NavEdge],
    source: NavNode,
    target: NavNode,
    kind: EdgeKind,
    points: tuple[Point, ...],
) -> None:
    simplified = tuple(
        point
        for index, point in enumerate(points)
        if index == 0 or point != points[index - 1]
    )
    length = sum(
        math.dist(a, b) for a, b in zip(simplified, simplified[1:], strict=False)
    )
    edges.append(NavEdge(source.id, target.id, kind, simplified, length))
    edges.append(
        NavEdge(target.id, source.id, kind, tuple(reversed(simplified)), length)
    )


def build_navigation_graph(
    network: AisleNetwork, waypoints: Mapping[str, Collection[float]] | None = None
) -> NavigationGraph:
    aisles = {aisle.definition.id: aisle for aisle in network.aisles}
    axes = {
        aisle_id: tuple(_Axis.from_lane(aisle, lane) for lane in aisle.lanes)
        for aisle_id, aisle in aisles.items()
    }
    positions = {
        axis.id: {axis.start, axis.end} for pair in axes.values() for axis in pair
    }
    if waypoints is not None:
        for pair in axes.values():
            for axis in pair:
                positions[axis.id].update(
                    axis.clamp(float(position))
                    for position in waypoints.get(axis.id, ())
                )
    edges: list[NavEdge] = []

    def link(
        first: _Axis, x: float, second: _Axis, y: float, joint: Point | None = None
    ) -> None:
        source, target = first.node(x), second.node(y)
        points = (
            (source.position, joint, target.position)
            if joint is not None
            else (source.position, target.position)
        )
        areas = aisles[first.aisle_id].bounds, aisles[second.aisle_id].bounds
        if all(
            _covered_segment(a, b, areas)
            for a, b in zip(points, points[1:], strict=False)
        ):
            positions[first.id].add(x)
            positions[second.id].add(y)
            _add_pair(edges, source, target, "junction", points)

    for junction in network.junctions:
        first_id, second_id = junction.aisle_ids
        horizontal, vertical = (
            (first_id, second_id)
            if aisles[first_id].definition.horizontal()
            else (second_id, first_id)
        )
        for row in axes[horizontal]:
            for column in axes[vertical]:
                link(
                    row,
                    row.clamp(column.cross),
                    column,
                    column.clamp(row.cross),
                    (column.cross, row.cross),
                )

    ends: dict[tuple[bool, float, float], list[str]] = {}
    for aisle_id, aisle in aisles.items():
        definition = aisle.definition
        is_horizontal = definition.horizontal()
        for endpoint in (definition.start, definition.end):
            connection = ends.setdefault(
                (is_horizontal, endpoint.x_m, endpoint.y_m), []
            )
            along = endpoint.x_m if is_horizontal else endpoint.y_m
            for other in connection:
                for first, second in zip(axes[other], axes[aisle_id], strict=True):
                    link(first, along, second, along)
            connection.append(aisle_id)

    nodes = []
    for axes_pair in axes.values():
        for axis in axes_pair:
            lane_nodes = [axis.node(value) for value in sorted(positions[axis.id])]
            for source, target in zip(lane_nodes, lane_nodes[1:], strict=False):
                _add_pair(
                    edges, source, target, "lane", (source.position, target.position)
                )
            nodes.extend(lane_nodes)
    return NavigationGraph(
        site_id=network.site_id,
        nodes=tuple(sorted(nodes, key=lambda node: node.id)),
        edges=tuple(
            sorted(edges, key=lambda edge: (edge.source, edge.target, edge.kind))
        ),
    )
