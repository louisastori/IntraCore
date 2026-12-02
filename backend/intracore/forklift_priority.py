"""Arbitrage stable des demandes d’occupation simulée."""

from collections.abc import Sequence
from dataclasses import dataclass

from intracore.collision_detection import CollisionEvent
from intracore.domain import VehicleCategory
from intracore.traffic_reservations import ReservationBook, TimedOccupancy


@dataclass(frozen=True, slots=True)
class MoveProposal:
    vehicle_id: str
    category: VehicleCategory
    schedule: tuple[TimedOccupancy, ...]
    collisions: tuple[CollisionEvent, ...] = ()


@dataclass(frozen=True, slots=True)
class TrafficDecision:
    vehicle_id: str
    blockers: tuple[str, ...]
    collisions: tuple[CollisionEvent, ...]

    @property
    def accepted(self) -> bool:
        return not self.blockers and not self.collisions


def arbitrate(
    reservations: ReservationBook, proposals: Sequence[MoveProposal]
) -> tuple[TrafficDecision, ...]:
    if len({request.vehicle_id for request in proposals}) != len(proposals):
        raise ValueError(
            "Chaque chariot peut proposer un seul mouvement par arbitrage."
        )
    for request in proposals:
        if not request.schedule:
            raise ValueError("Un mouvement doit déclarer une emprise à réserver.")
        reservations.blockers(request.vehicle_id, request.schedule)

    ordered = sorted(
        proposals,
        key=lambda request: (
            request.category != VehicleCategory.CATEGORY_5,
            request.vehicle_id,
        ),
    )
    decisions = []
    for request in ordered:
        blockers = (
            ()
            if request.collisions
            else reservations.replace(request.vehicle_id, request.schedule)
        )
        decisions.append(
            TrafficDecision(request.vehicle_id, blockers, request.collisions)
        )
    return tuple(decisions)
