"""Sessions locales de simulation propres à chaque instance du backend."""

import asyncio
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from http import HTTPStatus
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from intracore.aisles import AisleNetwork, Bounds
from intracore.charging import DEFAULT_CHARGE_DURATION_MS, ChargingRun, Destination
from intracore.domain import (
    Identifier,
    SiteDefinition,
    VehicleCategory,
    VehiclePose,
    VehicleState,
    WarehouseSnapshot,
)
from intracore.fleet_supervision import TrafficController, TrafficTelemetry
from intracore.layout import SiteLayout
from intracore.serpentine_patrol import SerpentinePatrol
from intracore.simulation_clock import (
    SimulationClock,
    SimulationEngine,
    SimulationFrame,
    StepMilliseconds,
    TickNumber,
)
from intracore.simulation_defaults import default_fleet_profiles, patrol_commands
from intracore.site_management import require_site
from intracore.traffic_scenarios import (
    TrafficScenario,
    TrafficScenarioFiles,
    TrafficScenarioList,
)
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


class EndShift(StepAutopilot):
    charge_duration_ms: Annotated[int, Field(strict=True, gt=0, le=86_400_000)] = (
        DEFAULT_CHARGE_DURATION_MS
    )


class ReleaseCharging(StepAutopilot):
    vehicle_id: Identifier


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
    destinations: tuple[Destination, ...] = ()


class TrafficReplay(BaseModel):
    schema_version: Literal["1"] = "1"
    site_id: Identifier
    scenario: TrafficScenario
    step_ms: StepMilliseconds
    frames: tuple[FleetSupervision, ...]


@dataclass(slots=True)
class _Session:
    id: str
    engine: SimulationEngine
    frame: SimulationFrame
    traffic: TrafficController | None
    telemetry: TrafficTelemetry
    moving: set[str] = field(default_factory=set)
    directions: dict[str, float] = field(default_factory=dict)
    charging: ChargingRun | None = None
    patrol_1b: SerpentinePatrol | None = None
    autopilot: bool = False
    fixed_obstacles: Mapping[str, Bounds] = field(default_factory=dict)

    def status(self) -> SimulationStatus:
        return SimulationStatus(
            session_id=self.id, step_ms=self.engine.clock.step_ms, frame=self.frame
        )

    def supervision(self, site_id: str) -> FleetSupervision:
        telemetry = self.telemetry
        return FleetSupervision(
            site_id=site_id,
            session_id=self.id or None,
            frame=self.frame,
            traffic_enabled=self.traffic is not None,
            reservations=telemetry.reservations,
            paths=telemetry.paths,
            alerts=telemetry.alerts,
            radii_m=telemetry.radii_m,
            destinations=self.charging.destinations(self.frame.elapsed_ms)
            if self.charging
            else (),
        )

    def advance(self, commands: Mapping[str, MotionCommand]) -> None:
        try:
            if self.traffic is None:
                updated = self.engine.advance(self.frame, commands)
            else:
                updated, self.telemetry = self.traffic.advance(
                    self.engine, self.frame, commands
                )
        except ValueError as error:
            raise HTTPException(HTTPStatus.UNPROCESSABLE_ENTITY, str(error)) from error
        self.moving = {
            current.id
            for old, current in zip(
                self.frame.snapshot.vehicles, updated.snapshot.vehicles, strict=True
            )
            if old.pose != current.pose
        }
        self.frame = updated

    def patrol(self, site: SiteDefinition) -> None:
        if self.charging is not None:
            self.advance(self.charging.commands())
            self.charging.update(
                self.frame,
                {path.vehicle_id for path in self.telemetry.paths if path.accepted},
            )
            return
        blocked = {
            path.vehicle_id for path in self.telemetry.paths if not path.accepted
        }
        vehicles = self.frame.snapshot.vehicles
        if self.patrol_1b is None:
            self.advance(patrol_commands(site, vehicles, self.directions, blocked))
            return
        patrol_cmds = self.patrol_1b.commands(vehicles)
        free_vehicles = tuple(
            vehicle
            for vehicle in vehicles
            if vehicle.category != VehicleCategory.CATEGORY_1B
            and vehicle.id not in patrol_cmds
        )
        commands = patrol_commands(site, free_vehicles, self.directions, blocked)
        commands.update(patrol_cmds)
        self.advance(commands)
        self.patrol_1b.update(
            {path.vehicle_id for path in self.telemetry.paths if path.accepted}
        )


def _autopilot(
    session_id: str,
    site: SiteDefinition,
    vehicles: tuple[VehicleState, ...],
    obstacles: Mapping[str, Bounds],
    site_network: AisleNetwork,
    step_ms: int,
    site_layout: SiteLayout | None = None,
) -> _Session:
    if not vehicles:
        raise HTTPException(
            HTTPStatus.CONFLICT,
            "Aucun véhicule n’est présent sur ce site pour démarrer la simulation.",
        )
    profiles = default_fleet_profiles(vehicles)
    snapshot = WarehouseSnapshot(schema_version="1", sites=(site,), vehicles=vehicles)
    engine = SimulationEngine(SimulationClock(step_ms=step_ms), profiles)
    try:
        frame = engine.initial(snapshot)
        traffic = TrafficController(site, obstacles, profiles, network=site_network)
    except ValueError as error:
        raise HTTPException(HTTPStatus.UNPROCESSABLE_ENTITY, str(error)) from error
    return _Session(
        session_id,
        engine,
        frame,
        traffic,
        TrafficTelemetry(radii_m=traffic.radii_m),
        patrol_1b=SerpentinePatrol(
            site,
            site_network,
            obstacles,
            profiles,
            step_ms=step_ms,
            layout=site_layout,
        ),
        autopilot=True,
        fixed_obstacles=obstacles,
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
    scenario_files: TrafficScenarioFiles,
    layout: Callable[[SiteDefinition], SiteLayout],
    network: Callable[[SiteDefinition], AisleNetwork],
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

    @router.get("/scenarios")
    def scenarios(site_id: str) -> TrafficScenarioList:
        require_site(store, site_id)
        try:
            return scenario_files.read(site_id)
        except ValueError as error:
            raise HTTPException(
                HTTPStatus.UNPROCESSABLE_ENTITY,
                "La configuration des scénarios de trafic est invalide.",
            ) from error

    @router.post("/scenarios/{scenario_id}/replay")
    def replay(site_id: str, scenario_id: str) -> TrafficReplay:
        scenario = next(
            (
                entry
                for entry in scenarios(site_id).scenarios
                if entry.id == scenario_id
            ),
            None,
        )
        if scenario is None:
            raise HTTPException(HTTPStatus.NOT_FOUND, "Scénario de trafic introuvable.")
        snapshot = store.current()[1]
        site = next(entry for entry in snapshot.sites if entry.id == site_id)
        vehicles = tuple(
            vehicle for vehicle in snapshot.vehicles if vehicle.site_id == site_id
        )
        step_ms = 250
        session = _autopilot(
            "", site, vehicles, obstacles(site), network(site), step_ms, layout(site)
        )
        frames = [session.supervision(site.id)]
        for _ in range(scenario.max_ticks):
            session.patrol(site)
            frames.append(session.supervision(site.id))
            if scenario.stop_on_refusal and any(
                not path.accepted for path in session.telemetry.paths
            ):
                break
        return TrafficReplay(
            site_id=site_id, scenario=scenario, step_ms=step_ms, frames=tuple(frames)
        )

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
        step_ms = request.step_ms if request is not None else 250
        session = _autopilot(
            uuid4().hex,
            site,
            vehicles,
            obstacles(site),
            network(site),
            step_ms,
            layout(site),
        )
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
        session.patrol(site)
        return session.supervision(site.id)

    @router.post("/autopilot/end-shift")
    async def end_shift(site_id: str, request: EndShift) -> FleetSupervision:
        site = require_site(store, site_id)
        session = sessions.require(site.id)
        if request.session_id != session.id or not session.autopilot:
            raise HTTPException(
                HTTPStatus.CONFLICT, "La session pilotée a changé ou est inactive."
            )
        if session.charging is None:
            frame = session.frame

            def plan_shift() -> ChargingRun:
                vehicles = frame.snapshot.vehicles
                run = ChargingRun(
                    site,
                    layout(site),
                    network(site),
                    default_fleet_profiles(vehicles),
                    session.fixed_obstacles,
                    step_ms=session.engine.clock.step_ms,
                    charge_duration_ms=request.charge_duration_ms,
                )
                run.assign(vehicles)
                return run

            run = await asyncio.to_thread(plan_shift)
            if (
                sessions.active.get(site.id) is not session
                or session.frame is not frame
            ):
                raise HTTPException(
                    HTTPStatus.CONFLICT,
                    "La simulation a avancé pendant la préparation du retour.",
                )
            if session.charging is None:
                session.charging = run
        return session.supervision(site.id)

    @router.post("/autopilot/charging/release")
    async def release_charging(
        site_id: str, request: ReleaseCharging
    ) -> FleetSupervision:
        session = sessions.require(site_id)
        vehicle = next(
            (
                vehicle
                for vehicle in session.frame.snapshot.vehicles
                if vehicle.id == request.vehicle_id
            ),
            None,
        )
        if (
            request.session_id != session.id
            or session.charging is None
            or vehicle is None
            or not session.charging.release(vehicle, session.frame.elapsed_ms)
        ):
            raise HTTPException(
                HTTPStatus.CONFLICT, "Le chariot ne peut pas libérer sa place."
            )
        return session.supervision(site_id)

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
                traffic = TrafficController(
                    site, obstacles(site), request.profiles, network=network(site)
                )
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
            or session.charging is not None
        ):
            raise HTTPException(
                HTTPStatus.CONFLICT, "La session ou le numéro de pas a changé."
            )
        session.advance(request.commands)
        return session.status()

    @router.delete("", status_code=HTTPStatus.NO_CONTENT)
    async def close(site_id: str, session_id: str) -> Response:
        session = sessions.require(site_id)
        if session.id != session_id:
            raise HTTPException(HTTPStatus.CONFLICT, "La session a changé.")
        del sessions.active[site_id]
        return Response(status_code=HTTPStatus.NO_CONTENT)

    return router
