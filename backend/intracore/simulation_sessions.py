"""Sessions locales de simulation propres à chaque instance du backend."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from http import HTTPStatus
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict, StrictBool

from intracore.aisles import Bounds
from intracore.domain import (
    Identifier,
    SiteDefinition,
    VehicleCategory,
    VehiclePose,
    WarehouseSnapshot,
)
from intracore.fleet_supervision import TrafficController, TrafficTelemetry
from intracore.simulation_clock import (
    SimulationClock,
    SimulationEngine,
    SimulationFrame,
    StepMilliseconds,
    TickNumber,
)
from intracore.simulation_defaults import default_fleet_profiles, patrol_commands
from intracore.site_management import require_site
from intracore.transport import SnapshotStore
from intracore.vehicle_kinematics import MotionCommand, VehicleKinematics


class StartSimulation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    step_ms: StepMilliseconds
    profiles: dict[Identifier, VehicleKinematics]
    traffic_enabled: StrictBool = False


class SimulationStep(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: Identifier
    expected_tick: TickNumber
    commands: dict[Identifier, MotionCommand]


class StartAutopilot(BaseModel):
    model_config = ConfigDict(extra="forbid")

    step_ms: StepMilliseconds = 250


class StepAutopilot(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: Identifier


class SimulationStatus(BaseModel):
    session_id: Identifier
    step_ms: StepMilliseconds
    frame: SimulationFrame


class FleetSupervision(TrafficTelemetry):
    schema_version: Literal["1"] = "1"
    site_id: Identifier
    session_id: Identifier | None = None
    frame: SimulationFrame | None = None
    traffic_enabled: bool = False


@dataclass(slots=True)
class _Session:
    id: str
    engine: SimulationEngine
    frame: SimulationFrame
    traffic: TrafficController | None
    telemetry: TrafficTelemetry
    moving: set[str] = field(default_factory=set)
    directions: dict[str, float] = field(default_factory=dict)

    def status(self) -> SimulationStatus:
        return SimulationStatus(
            session_id=self.id, step_ms=self.engine.clock.step_ms, frame=self.frame
        )

    def supervision(self, site_id: str) -> FleetSupervision:
        telemetry = self.telemetry
        return FleetSupervision(
            site_id=site_id,
            session_id=self.id,
            frame=self.frame,
            traffic_enabled=self.traffic is not None,
            reservations=telemetry.reservations,
            paths=telemetry.paths,
            alerts=telemetry.alerts,
            radii_m=telemetry.radii_m,
        )


class SimulationSessions:
    def __init__(self) -> None:
        self.active: dict[str, _Session] = {}

    def require(self, site_id: str) -> _Session:
        session = self.active.get(site_id)
        if session is None:
            raise HTTPException(
                HTTPStatus.NOT_FOUND, "Aucune simulation ouverte pour ce site."
            )
        return session

    def parked_pose(
        self, site_id: str, vehicle_id: str, session_id: str, tick: int
    ) -> VehiclePose:
        session = self.active.get(site_id)
        if (
            session is None
            or session.id != session_id
            or session.frame.tick != tick
            or session.traffic is None
            or vehicle_id in session.moving
        ):
            raise HTTPException(
                HTTPStatus.CONFLICT, "Session contrôlée ou pose à l’arrêt indisponible."
            )
        vehicle = next(
            (
                entry
                for entry in session.frame.snapshot.vehicles
                if entry.id == vehicle_id
                and entry.category == VehicleCategory.CATEGORY_1B
            ),
            None,
        )
        if vehicle is None:
            raise HTTPException(
                HTTPStatus.CONFLICT, "Un chariot 1B de ce site est requis."
            )
        return vehicle.pose


def simulation_router(
    store: SnapshotStore,
    obstacles: Callable[[SiteDefinition], Mapping[str, Bounds]],
    sessions: SimulationSessions,
) -> APIRouter:
    router = APIRouter(prefix="/api/v1/sites/{site_id}/simulation")

    @router.get("")
    async def current(site_id: str) -> SimulationStatus:
        return sessions.require(site_id).status()

    @router.get("/supervision")
    async def supervision(site_id: str) -> FleetSupervision:
        site = require_site(store, site_id)
        session = sessions.active.get(site.id)
        if session is None:
            return FleetSupervision(site_id=site.id)
        return session.supervision(site.id)

    @router.post("/autopilot/start", status_code=HTTPStatus.CREATED)
    async def start_autopilot(
        site_id: str, request: StartAutopilot | None = None
    ) -> FleetSupervision:
        site = require_site(store, site_id)
        if site.id in sessions.active:
            raise HTTPException(
                HTTPStatus.CONFLICT, "Une simulation est déjà ouverte pour ce site."
            )
        vehicles = tuple(
            vehicle
            for vehicle in store.current()[1].vehicles
            if vehicle.site_id == site.id
        )
        if not vehicles:
            raise HTTPException(
                HTTPStatus.CONFLICT,
                "Aucun véhicule n’est présent sur ce site pour démarrer la simulation.",
            )
        step_ms = request.step_ms if request is not None else 250
        profiles = default_fleet_profiles(vehicles)
        snapshot = WarehouseSnapshot(
            schema_version="1", sites=(site,), vehicles=vehicles
        )
        engine = SimulationEngine(SimulationClock(step_ms=step_ms), profiles)
        try:
            frame = engine.initial(snapshot)
            traffic = TrafficController(site, obstacles(site), profiles)
        except ValueError as error:
            raise HTTPException(HTTPStatus.UNPROCESSABLE_ENTITY, str(error)) from error
        telemetry = TrafficTelemetry(radii_m=traffic.radii_m)
        session = _Session(uuid4().hex, engine, frame, traffic, telemetry)
        sessions.active[site.id] = session
        return session.supervision(site.id)

    @router.post("/autopilot/step")
    async def step_autopilot(site_id: str, request: StepAutopilot) -> FleetSupervision:
        site = require_site(store, site_id)
        session = sessions.require(site.id)
        if request.session_id != session.id or session.traffic is None:
            raise HTTPException(
                HTTPStatus.CONFLICT, "La session contrôlée a changé ou est inactive."
            )
        blocked_ids = {
            path.vehicle_id for path in session.telemetry.paths if not path.accepted
        }
        commands = patrol_commands(
            site,
            session.frame.snapshot.vehicles,
            session.directions,
            blocked_ids,
        )
        try:
            updated, session.telemetry = session.traffic.advance(
                session.engine, session.frame, commands
            )
        except ValueError as error:
            raise HTTPException(HTTPStatus.UNPROCESSABLE_ENTITY, str(error)) from error
        session.moving = {
            current.id
            for old, current in zip(
                session.frame.snapshot.vehicles, updated.snapshot.vehicles, strict=True
            )
            if old.pose != current.pose
        }
        session.frame = updated
        return session.supervision(site.id)

    @router.post("", status_code=HTTPStatus.CREATED)
    async def start(site_id: str, request: StartSimulation) -> SimulationStatus:
        site = require_site(store, site_id)
        if site.id in sessions.active:
            raise HTTPException(
                HTTPStatus.CONFLICT, "Une simulation est déjà ouverte pour ce site."
            )
        vehicles = tuple(
            vehicle
            for vehicle in store.current()[1].vehicles
            if vehicle.site_id == site.id
        )
        snapshot = WarehouseSnapshot(
            schema_version="1", sites=(site,), vehicles=vehicles
        )
        engine = SimulationEngine(
            SimulationClock(step_ms=request.step_ms), request.profiles
        )
        try:
            frame = engine.initial(snapshot)
            traffic = None
            if request.traffic_enabled:
                if request.profiles.keys() != {vehicle.id for vehicle in vehicles}:
                    raise ValueError(
                        "Le contrôle de trafic requiert un profil pour chaque chariot du site."
                    )
                traffic = TrafficController(site, obstacles(site), request.profiles)
        except ValueError as error:
            raise HTTPException(HTTPStatus.UNPROCESSABLE_ENTITY, str(error)) from error
        telemetry = TrafficTelemetry(
            radii_m=traffic.radii_m if traffic is not None else {}
        )
        session = _Session(uuid4().hex, engine, frame, traffic, telemetry)
        sessions.active[site.id] = session
        return session.status()

    @router.post("/step")
    async def step(site_id: str, request: SimulationStep) -> SimulationStatus:
        session = sessions.require(site_id)
        if (
            request.session_id != session.id
            or request.expected_tick != session.frame.tick
        ):
            raise HTTPException(
                HTTPStatus.CONFLICT, "La session ou le numéro de pas a changé."
            )
        try:
            if session.traffic is None:
                updated = session.engine.advance(session.frame, request.commands)
            else:
                updated, session.telemetry = session.traffic.advance(
                    session.engine, session.frame, request.commands
                )
        except ValueError as error:
            raise HTTPException(HTTPStatus.UNPROCESSABLE_ENTITY, str(error)) from error
        session.moving = {
            current.id
            for old, current in zip(
                session.frame.snapshot.vehicles, updated.snapshot.vehicles, strict=True
            )
            if old.pose != current.pose
        }
        session.frame = updated
        return session.status()

    @router.delete("", status_code=HTTPStatus.NO_CONTENT)
    async def close(site_id: str, session_id: str) -> Response:
        session = sessions.require(site_id)
        if session.id != session_id:
            raise HTTPException(HTTPStatus.CONFLICT, "La session a changé.")
        del sessions.active[site_id]
        return Response(status_code=HTTPStatus.NO_CONTENT)

    return router
