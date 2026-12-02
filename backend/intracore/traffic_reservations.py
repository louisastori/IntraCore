"""Registre d’occupation en espace et temps simulés, propre à un site."""

from collections.abc import Sequence
from dataclasses import dataclass

from intracore.collision_detection import convex_contact
from intracore.swept_envelope import SweptSlice


@dataclass(frozen=True, slots=True)
class TimedOccupancy:
    start_ms: int
    end_ms: int
    shape: SweptSlice

    def __post_init__(self) -> None:
        if self.start_ms < 0 or self.end_ms <= self.start_ms:
            raise ValueError("Une réservation doit avoir une durée positive.")

    def conflicts_with(self, other: "TimedOccupancy") -> bool:
        return (
            self.start_ms < other.end_ms
            and other.start_ms < self.end_ms
            and convex_contact(self.shape, other.shape)
        )


class ReservationBook:
    def __init__(self) -> None:
        self._now_ms = 0
        self._by_vehicle: dict[str, tuple[TimedOccupancy, ...]] = {}

    def advance(self, now_ms: int) -> None:
        if now_ms < self._now_ms:
            raise ValueError("Le temps des réservations ne peut pas reculer.")
        self._now_ms = now_ms
        for vehicle, items in tuple(self._by_vehicle.items()):
            remaining = tuple(item for item in items if item.end_ms > now_ms)
            if remaining:
                self._by_vehicle[vehicle] = remaining
            else:
                self.release(vehicle)

    def blockers(
        self, vehicle_id: str, proposal: Sequence[TimedOccupancy]
    ) -> tuple[str, ...]:
        if any(item.start_ms < self._now_ms for item in proposal):
            raise ValueError("Une réservation ne peut pas commencer dans le passé.")
        return tuple(
            sorted(
                owner
                for owner, occupied in self._by_vehicle.items()
                if owner != vehicle_id
                and any(
                    request.conflicts_with(here)
                    for request in proposal
                    for here in occupied
                )
            )
        )

    def replace(
        self, vehicle_id: str, proposal: Sequence[TimedOccupancy]
    ) -> tuple[str, ...]:
        schedule = tuple(
            sorted(proposal, key=lambda item: (item.start_ms, item.end_ms))
        )
        blockers = self.blockers(vehicle_id, schedule)
        if not blockers:
            if schedule:
                self._by_vehicle[vehicle_id] = schedule
            else:
                self.release(vehicle_id)
        return blockers

    def release(self, vehicle_id: str) -> None:
        self._by_vehicle.pop(vehicle_id, None)

    def release_future(self, vehicle_id: str) -> int:
        schedule = self._by_vehicle.get(vehicle_id, ())
        active = tuple(item for item in schedule if item.start_ms <= self._now_ms)
        if active:
            self._by_vehicle[vehicle_id] = active
        else:
            self.release(vehicle_id)
        return len(schedule) - len(active)

    def reservations(self) -> tuple[tuple[str, TimedOccupancy], ...]:
        return tuple(
            (vehicle_id, item)
            for vehicle_id, items in sorted(self._by_vehicle.items())
            for item in items
        )
