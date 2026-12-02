"""Rapport géométrique en lecture seule pour un site enregistré."""

from collections.abc import Mapping
from itertools import combinations
from typing import Literal

from pydantic import BaseModel, ConfigDict

from intracore.aisles import (
    AisleNetwork,
    AislePlacementError,
    AislePlan,
    Bounds,
    build_network,
)
from intracore.domain import Identifier, SiteDefinition
from intracore.geometry import GeometryReference
from intracore.layout import LayoutKind, SiteLayout
from intracore.racks import (
    RackParameters,
    RackPattern,
    RackPlacementError,
    calculate_racks,
)

type Severity = Literal["error", "warning"]
type Code = Literal[
    "aisle_geometry",
    "disconnected_aisles",
    "missing_dispatch",
    "missing_main_aisle",
    "missing_racks",
    "missing_receiving",
    "overlapping_zones",
    "rack_geometry",
    "unlinked_zone",
    "zone_outside_site",
]


class Diagnostic(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    code: Code
    severity: Severity
    message: str
    references: tuple[GeometryReference, ...]


class ValidationReport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["1"]
    site_id: Identifier
    diagnostics: tuple[Diagnostic, ...]


def _issue(
    severity: Severity, code: Code, message: str, *references: GeometryReference
) -> Diagnostic:
    return Diagnostic(
        severity=severity,
        code=code,
        message=message,
        references=tuple(sorted(references, key=lambda ref: (ref.kind, ref.id))),
    )


def _wrapping_in_dispatch(
    first_kind: LayoutKind, first: Bounds, second_kind: LayoutKind, second: Bounds
) -> bool:
    return (
        first_kind == LayoutKind.WRAPPING
        and second_kind == LayoutKind.DISPATCH
        and second.contains(first)
    ) or (
        second_kind == LayoutKind.WRAPPING
        and first_kind == LayoutKind.DISPATCH
        and first.contains(second)
    )


def _components(network: AisleNetwork) -> list[list[str]]:
    adjacent: dict[str, set[str]] = {
        aisle.definition.id: set() for aisle in network.aisles
    }

    def connect(first: str, second: str) -> None:
        adjacent[first].add(second)
        adjacent[second].add(first)

    for junction in network.junctions:
        connect(*junction.aisle_ids)
    endpoints: dict[tuple[bool, float, float], str] = {}
    for aisle in network.aisles:
        definition = aisle.definition
        for point in (definition.start, definition.end):
            key = (definition.horizontal(), point.x_m, point.y_m)
            earlier = endpoints.setdefault(key, definition.id)
            if earlier != definition.id:
                connect(earlier, definition.id)

    seen: set[str] = set()
    components = []
    for first in adjacent:
        if first in seen:
            continue
        stack = [first]
        seen.add(first)
        component = []
        while stack:
            current = stack.pop()
            component.append(current)
            for other in adjacent[current] - seen:
                seen.add(other)
                stack.append(other)
        components.append(sorted(component))
    return components


def _shared_edge(first: Bounds, second: Bounds) -> bool:
    intersection = first.intersection(second)
    return intersection is not None and (
        (intersection.max_x_m > intersection.min_x_m)
        != (intersection.max_y_m > intersection.min_y_m)
    )


def _network_issues(
    network: AisleNetwork, layout: SiteLayout, bounds: dict[str, Bounds]
) -> list[Diagnostic]:
    problems = []
    components = _components(network)
    if len(components) > 1:
        for component in components:
            problems.append(
                _issue(
                    "warning",
                    "disconnected_aisles",
                    "Ce groupe d’allées est séparé du reste du réseau.",
                    *(
                        GeometryReference(kind="aisle", id=aisle_id)
                        for aisle_id in component
                    ),
                )
            )
    for zone in layout.elements:
        if zone.kind in (LayoutKind.RECEIVING, LayoutKind.DISPATCH) and not any(
            _shared_edge(bounds[zone.id], aisle.bounds) for aisle in network.aisles
        ):
            problems.append(
                _issue(
                    "warning",
                    "unlinked_zone",
                    f"La zone {zone.id} ne touche aucune allée par un bord.",
                    GeometryReference(kind="zone", id=zone.id),
                )
            )
    return problems


def validate_site(
    site: SiteDefinition,
    layout: SiteLayout,
    racks: Mapping[str, RackParameters],
    aisles: AislePlan,
) -> ValidationReport:
    problems: list[Diagnostic] = []
    zones = tuple(sorted(layout.elements, key=lambda zone: zone.id))
    layout = layout.model_copy(update={"elements": zones})
    bounds = {
        zone.id: Bounds.rectangle(zone.x_m, zone.y_m, zone.length_m, zone.width_m)
        for zone in layout.elements
    }
    for zone in layout.elements:
        if zone.outside_site(site):
            problems.append(
                _issue(
                    "error",
                    "zone_outside_site",
                    f"La zone {zone.id} dépasse le périmètre du site.",
                    GeometryReference(kind="zone", id=zone.id),
                )
            )
    for first, second in combinations(zones, 2):
        area, other = bounds[first.id], bounds[second.id]
        if area.overlaps(other) and not _wrapping_in_dispatch(
            first.kind, area, second.kind, other
        ):
            problems.append(
                _issue(
                    "error",
                    "overlapping_zones",
                    f"Les zones {first.id} et {second.id} se recouvrent.",
                    GeometryReference(kind="zone", id=first.id),
                    GeometryReference(kind="zone", id=second.id),
                )
            )

    kinds = {zone.kind for zone in layout.elements}
    if LayoutKind.RECEIVING not in kinds:
        problems.append(
            _issue(
                "warning",
                "missing_receiving",
                "Aucune zone de réception n’est configurée.",
            )
        )
    if LayoutKind.DISPATCH not in kinds:
        problems.append(
            _issue(
                "warning",
                "missing_dispatch",
                "Aucune zone d’expédition n’est configurée.",
            )
        )
    if not racks:
        problems.append(
            _issue(
                "warning", "missing_racks", "Aucune travée de rack n’est configurée."
            )
        )
    if not any(aisle.kind == "main" for aisle in aisles.aisles):
        problems.append(
            _issue(
                "warning", "missing_main_aisle", "Aucun axe principal n’est configuré."
            )
        )

    patterns: tuple[RackPattern, ...] = ()
    try:
        patterns = calculate_racks(site, layout, racks)
    except RackPlacementError as error:
        problems.append(_issue("error", "rack_geometry", str(error), *error.references))
    try:
        network = build_network(site, aisles, layout, patterns)
    except AislePlacementError as error:
        problems.append(
            _issue("error", "aisle_geometry", str(error), *error.references)
        )
    else:
        problems.extend(_network_issues(network, layout, bounds))

    return ValidationReport(
        schema_version="1",
        site_id=site.id,
        diagnostics=tuple(
            sorted(
                problems,
                key=lambda issue: (
                    issue.severity,
                    issue.code,
                    tuple((ref.kind, ref.id) for ref in issue.references),
                ),
            )
        ),
    )
