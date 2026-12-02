"""Composantes d’attente et libération d’engagements futurs."""

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass

from intracore.domain import VehicleCategory
from intracore.forklift_priority import TrafficDecision
from intracore.traffic_reservations import ReservationBook


@dataclass(frozen=True, slots=True)
class Deadlock:
    vehicles: tuple[str, ...]
    yielding: str | None
    released: int


def wait_cycles(waits: Mapping[str, Collection[str]]) -> tuple[tuple[str, ...], ...]:
    forward = {
        vehicle: sorted(set(blocked_by) & waits.keys())
        for vehicle, blocked_by in waits.items()
    }
    reverse: dict[str, list[str]] = {vehicle: [] for vehicle in forward}
    for vehicle, next_vehicles in forward.items():
        for other in next_vehicles:
            reverse[other].append(vehicle)

    seen: set[str] = set()
    finished: list[str] = []
    for root in sorted(forward):
        stack = [(root, False)]
        while stack:
            vehicle, leaving = stack.pop()
            if leaving:
                finished.append(vehicle)
            elif vehicle not in seen:
                seen.add(vehicle)
                stack.append((vehicle, True))
                stack.extend((other, False) for other in reversed(forward[vehicle]))

    seen.clear()
    cycles = []
    for root in reversed(finished):
        if root in seen:
            continue
        pending = [root]
        seen.add(root)
        component = []
        while pending:
            vehicle = pending.pop()
            component.append(vehicle)
            for other in reverse[vehicle]:
                if other not in seen:
                    seen.add(other)
                    pending.append(other)
        if len(component) > 1 or root in forward[root]:
            cycles.append(tuple(sorted(component)))
    return tuple(sorted(cycles))


def resolve_deadlocks(
    book: ReservationBook,
    decisions: Sequence[TrafficDecision],
    categories: Mapping[str, VehicleCategory],
) -> tuple[Deadlock, ...]:
    waits: dict[str, set[str]] = {}
    for decision in decisions:
        if decision.accepted:
            continue
        waiting = waits.setdefault(decision.vehicle_id, set())
        waiting.update(decision.blockers)
        for contact in decision.collisions:
            if contact.kind != "vehicle":
                continue
            if (
                contact.vehicle_id == decision.vehicle_id
                and contact.other_id is not None
            ):
                waiting.add(contact.other_id)
            elif contact.other_id == decision.vehicle_id:
                waiting.add(contact.vehicle_id)

    cycles = wait_cycles(waits)
    if any(vehicle not in categories for cycle in cycles for vehicle in cycle):
        raise ValueError("Une catégorie de véhicule du cycle est absente.")
    reports = []
    for cycle in cycles:
        offered = sorted(
            cycle,
            key=lambda vehicle: (
                categories[vehicle] == VehicleCategory.CATEGORY_5,
                vehicle,
            ),
        )
        for candidate in offered:
            released = book.release_future(candidate)
            if released:
                reports.append(Deadlock(cycle, candidate, released))
                break
        else:
            reports.append(Deadlock(cycle, None, 0))
    return tuple(reports)
