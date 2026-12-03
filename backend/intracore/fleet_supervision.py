"""Application des contrôles de trafic et télémétrie de la flotte simulée."""

import math
from collections.abc import Mapping

from pydantic import BaseModel, Field

from intracore.aisles import AisleNetwork, Bounds
from intracore.collision_detection import (
    CollisionEvent,
    convex_contact,
    detect_collisions,
)
from intracore.deadlock_management import resolve_deadlocks
from intracore.domain import SiteDefinition, VehicleCategory, VehiclePose
from intracore.forklift_priority import MoveProposal, arbitrate
from intracore.serpentine_patrol import violates_serpentine
from intracore.simulation_clock import SimulationEngine, SimulationFrame
from intracore.swept_envelope import swept_envelope
from intracore.traffic_reservations import ReservationBook, TimedOccupancy
from intracore.vehicle_kinematics import MotionCommand, Point, VehicleKinematics


class ReservedArea(BaseModel):
    vehicle_id: str
    bounds: Bounds


class PlannedPath(BaseModel):
    vehicle_id: str
    points: tuple[Point, ...]
    accepted: bool


class TrafficAlert(BaseModel):
    vehicle_id: str
    other_id: str | None = None
    message: str


class TrafficTelemetry(BaseModel):
    reservations: tuple[ReservedArea, ...] = ()
    paths: tuple[PlannedPath, ...] = ()
    alerts: tuple[TrafficAlert, ...] = ()
    radii_m: dict[str, float] = Field(default_factory=dict)


class TrafficController:
    def __init__(
        self,
        site: SiteDefinition,
        obstacles: Mapping[str, Bounds],
        profiles: Mapping[str, VehicleKinematics],
        *,
        network: AisleNetwork | None = None,
    ) -> None:
        self._building = Bounds.rectangle(
            0, 0, site.dimensions.length_m, site.dimensions.width_m
        )
        self._obstacles = dict(obstacles)
        self._profiles = dict(profiles)
        self._network = network
        self._book = ReservationBook()
        origin = VehiclePose(x_m=0, y_m=0, heading_rad=0)
        self.radii_m = {
            vehicle: max(
                math.hypot(*corner) for corner in profile.geometry.footprint(origin)
            )
            for vehicle, profile in self._profiles.items()
        }

    def advance(
        self,
        engine: SimulationEngine,
        frame: SimulationFrame,
        commands: Mapping[str, MotionCommand],
    ) -> tuple[SimulationFrame, TrafficTelemetry]:
        candidate = engine.advance(frame, commands)
        duration_s = engine.clock.step_ms / 1000
        moving = {
            vehicle_id: command
            for vehicle_id, command in commands.items()
            if command.speed_m_s
        }
        turning = {
            vehicle_id: abs(
                command.speed_m_s
                * duration_s
                * math.tan(command.steering_rad)
                / self._profiles[vehicle_id].geometry.wheelbase_m
            )
            for vehicle_id, command in moving.items()
        }
        rotation_substeps = max(turning.values(), default=0) / (math.pi / 4)
        if rotation_substeps > 4096:
            raise ValueError("Le pas de simulation est trop long pour ce braquage.")
        segments = max(1, math.ceil(rotation_substeps))
        vehicles = {vehicle.id: vehicle for vehicle in frame.snapshot.vehicles}
        stationary = {
            vehicle_id: swept_envelope(
                self._profiles[vehicle_id].geometry, (vehicle.pose,)
            )[0]
            for vehicle_id, vehicle in vehicles.items()
        }
        proposals, paths = [], {}
        serpentine_violations: list[str] = []
        for vehicle_id, command in sorted(moving.items()):
            vehicle = vehicles[vehicle_id]
            profile = self._profiles[vehicle_id]
            poses = tuple(
                profile.advance(vehicle.pose, command, duration_s * index / segments)
                for index in range(segments + 1)
            )
            if (
                vehicle.category == VehicleCategory.CATEGORY_1B
                and self._network is not None
                and violates_serpentine(poses, self._network)
            ):
                paths[vehicle_id] = tuple((pose.x_m, pose.y_m) for pose in poses)
                serpentine_violations.append(vehicle_id)
                continue
            # The reference axle follows an arc. Include its error relative to each chord.
            travel = abs(command.speed_m_s) * duration_s
            arc_error = (travel / segments) * (turning[vehicle_id] / segments) / 8
            trace = swept_envelope(profile.geometry, poses, clearance_m=arc_error)
            contacts = list(
                detect_collisions(self._building, self._obstacles, {vehicle_id: trace})
            )
            for other, shape in stationary.items():
                if other == vehicle_id:
                    continue
                first = next(
                    (
                        index
                        for index, value in enumerate(trace)
                        if convex_contact(value, shape)
                    ),
                    None,
                )
                if first is not None:
                    contacts.append(CollisionEvent("vehicle", vehicle_id, other, first))
            schedule = tuple(
                TimedOccupancy(frame.elapsed_ms, candidate.elapsed_ms, value)
                for value in trace
            )
            paths[vehicle_id] = tuple((pose.x_m, pose.y_m) for pose in poses)
            proposals.append(
                MoveProposal(vehicle_id, vehicle.category, schedule, tuple(contacts))
            )

        self._book.advance(frame.elapsed_ms)
        decisions = arbitrate(self._book, proposals)
        deadlocks = resolve_deadlocks(
            self._book,
            decisions,
            {vehicle.id: vehicle.category for vehicle in vehicles.values()},
        )
        accepted = {decision.vehicle_id for decision in decisions if decision.accepted}
        actual = tuple(
            vehicle if vehicle.id in accepted else vehicles[vehicle.id]
            for vehicle in candidate.snapshot.vehicles
        )
        snapshot = candidate.snapshot.model_copy(update={"vehicles": actual})
        updated = candidate.model_copy(update={"snapshot": snapshot})
        alerts: list[TrafficAlert] = [
            TrafficAlert(
                vehicle_id=vehicle_id,
                message=(
                    "Contre-sens interdit en allée interne pour un chariot 1B "
                    "(navigation en serpentin)."
                ),
            )
            for vehicle_id in serpentine_violations
        ]
        for decision in decisions:
            for kind, obstruction in dict.fromkeys(
                (item.kind, item.other_id) for item in decision.collisions
            ):
                message = (
                    "L’emprise sort du site."
                    if kind == "boundary"
                    else "Contact potentiel sur le trajet."
                )
                alerts.append(
                    TrafficAlert(
                        vehicle_id=decision.vehicle_id,
                        other_id=obstruction,
                        message=message,
                    )
                )
            for blocker in decision.blockers:
                alerts.append(
                    TrafficAlert(
                        vehicle_id=decision.vehicle_id,
                        other_id=blocker,
                        message="Une réservation bloque le trajet.",
                    )
                )
        for cycle in deadlocks:
            alerts.append(
                TrafficAlert(
                    vehicle_id=cycle.yielding or cycle.vehicles[0],
                    message=f"Attente circulaire : {', '.join(cycle.vehicles)}.",
                )
            )
        telemetry = TrafficTelemetry(
            reservations=tuple(
                ReservedArea(vehicle_id=vehicle_id, bounds=region.shape.bounds)
                for vehicle_id, region in self._book.reservations()
            ),
            paths=tuple(
                PlannedPath(
                    vehicle_id=vehicle_id,
                    points=points,
                    accepted=vehicle_id in accepted,
                )
                for vehicle_id, points in paths.items()
            ),
            alerts=tuple(alerts),
            radii_m=self.radii_m,
        )
        return updated, telemetry
