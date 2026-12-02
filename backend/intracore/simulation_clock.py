"""Horloge logique et calcul pur d’un pas de flotte."""

from collections.abc import Mapping
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from intracore.domain import WarehouseSnapshot
from intracore.vehicle_kinematics import MotionCommand, VehicleKinematics

StepMilliseconds = Annotated[int, Field(strict=True, gt=0, le=2_147_483_647)]
TickNumber = Annotated[int, Field(strict=True, ge=0)]


class SimulationClock(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    step_ms: StepMilliseconds


class SimulationFrame(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    tick: TickNumber
    elapsed_ms: TickNumber
    snapshot: WarehouseSnapshot


class SimulationEngine:
    def __init__(
        self, clock: SimulationClock, profiles: Mapping[str, VehicleKinematics]
    ) -> None:
        self.clock = clock
        self._profiles = dict(profiles)

    def initial(self, snapshot: WarehouseSnapshot) -> SimulationFrame:
        available = {vehicle.id for vehicle in snapshot.vehicles}
        unknown = self._profiles.keys() - available
        if unknown:
            raise ValueError(
                f"Véhicules absents de la flotte : {', '.join(sorted(unknown))}."
            )
        return SimulationFrame(tick=0, elapsed_ms=0, snapshot=snapshot)

    def advance(
        self, frame: SimulationFrame, commands: Mapping[str, MotionCommand]
    ) -> SimulationFrame:
        if frame.elapsed_ms != frame.tick * self.clock.step_ms:
            raise ValueError(
                "Le temps du dernier état ne correspond pas au pas configuré."
            )
        available = {vehicle.id for vehicle in frame.snapshot.vehicles}
        unknown = commands.keys() - (self._profiles.keys() & available)
        if unknown:
            raise ValueError(
                f"Chariots sans profil dans cette session : {', '.join(sorted(unknown))}."
            )
        duration_s = self.clock.step_ms / 1000
        next_states = []
        for vehicle in frame.snapshot.vehicles:
            if vehicle.id in commands:
                try:
                    pose = self._profiles[vehicle.id].advance(
                        vehicle.pose, commands[vehicle.id], duration_s
                    )
                except ValueError as error:
                    raise ValueError(f"{vehicle.id} · {error}") from error
                vehicle = vehicle.model_copy(update={"pose": pose})
            next_states.append(vehicle)
        snapshot = frame.snapshot.model_copy(update={"vehicles": tuple(next_states)})
        tick = frame.tick + 1
        return SimulationFrame(
            tick=tick, elapsed_ms=tick * self.clock.step_ms, snapshot=snapshot
        )
